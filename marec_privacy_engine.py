from __future__ import annotations

import hashlib
import hmac
import re
from typing import Dict, List, Tuple
import numpy as np
import pandas as pd

PROP_MAP = {
    "grand palms resort": "Grand Palms Resort",
    "grand palms rsrt": "Grand Palms Resort",
    "desert crest hotel": "Desert Crest Hotel",
    "desert crest htl": "Desert Crest Hotel",
    "sapphire bay casino resort": "Sapphire Bay Casino Resort",
    "sapphire bay casino rsrt": "Sapphire Bay Casino Resort",
}

DEPT_MAP = {
    "security": "Security",
    "guest services": "Guest Services",
    "concierge/guest svcs": "Guest Services",
    "food & beverage": "Food & Beverage",
    "food and beverage": "Food & Beverage",
    "f&b": "Food & Beverage",
    "fnb": "Food & Beverage",
    "casino operations": "Casino Operations",
    "casinoops": "Casino Operations",
    "casino ops": "Casino Operations",
    "housekeeping": "Housekeeping",
    "house keeping": "Housekeeping",
    "hskp": "Housekeeping",
    "front desk": "Front Desk",
    "frontdesk": "Front Desk",
    "fd": "Front Desk",
    "engineering": "Engineering",
    "maintenance eng.": "Engineering",
    "banquet": "Banquets & Events",
    "banquets": "Banquets & Events",
    "events/banquets": "Banquets & Events",
}

FTE_MAP = {
    "full time": "Full-Time",
    "full-time": "Full-Time",
    "ft": "Full-Time",
    "part time": "Part-Time",
    "part-time": "Part-Time",
    "pt": "Part-Time",
}

UNION_MAP = {
    "y": "Yes",
    "yes": "Yes",
    "n": "No",
    "no": "No",
    "none": "Unknown",
    "": "Unknown",
}

DEFAULT_PII_COLS = [
    "Employee_ID",
    "First_Name",
    "Last_Name",
    "SSN_Last4",
    "DOB",
    "Email",
    "Phone",
    "Pay_Rate",
]

HIGH_RISK_SUPPRESS_COLS = {"SSN_Last4", "DOB", "Email", "Phone", "Pay_Rate"}


def _token(value: object, prefix: str, salt: str) -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    if raw.startswith("MASK_"):
        return raw
    digest = hmac.new(
        salt.encode("utf-8"),
        f"{prefix}:{raw}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:12].upper()
    return f"MASK_{digest}"


def _norm_lookup(series: pd.Series, mapping: Dict[str, str], fallback: str = "Unknown") -> pd.Series:
    cleaned = (
        series.astype("string")
        .str.strip()
        .str.lower()
        .str.replace(r"\s+", " ", regex=True)
    )
    mapped = cleaned.map(mapping)
    return mapped.fillna(series.astype("string").str.strip().str.title()).fillna(fallback)


def _pay_band(series: pd.Series) -> pd.Series:
    nums = pd.to_numeric(
        series.astype("string").str.replace(r"[$,]", "", regex=True),
        errors="coerce",
    )
    return pd.cut(
        nums,
        bins=[-np.inf, 20, 30, 40, 60, np.inf],
        labels=["<$20/hr", "$20-$29.99/hr", "$30-$39.99/hr", "$40-$59.99/hr", "$60+/hr"],
    ).astype("string").fillna("Unknown")


def build_policy_matrix(
    clean_df: pd.DataFrame,
    masked_df: pd.DataFrame,
    pii_cols: List[str],
    public_safe: bool,
) -> pd.DataFrame:
    rows = []
    for col in clean_df.columns:
        in_masked = col in masked_df.columns
        if col in HIGH_RISK_SUPPRESS_COLS:
            tier = "Tier 3: High-Risk PII"
            policy = "REDACT_IN_PUBLIC_BAND_EXPORT" if public_safe else "TOKENIZE_RESTRICTED"
            match_mode = "Band/Null Parity Only"
        elif col in pii_cols or col == "Supervisor_ID":
            tier = "Tier 2: Cohort ID"
            policy = "HMAC_TOKEN_JOIN_KEY"
            match_mode = "Deterministic Repeat Cohort"
        else:
            tier = "Tier 1: Analytics Dim"
            policy = "CANONICAL_EXACT_MATCH" if in_masked else "CLEAN_ONLY"
            match_mode = "1:1 Value Parity" if in_masked else "Source Only"

        rows.append({
            "Column": col,
            "Protection_Tier": tier,
            "Effective_Policy": policy,
            "Matching_Guarantee": match_mode,
            "In_Masked_Export": in_masked,
        })
    return pd.DataFrame(rows)


def prepare_clean_and_masked_views(
    df: pd.DataFrame,
    salt: str,
    pii_cols: List[str] | None = None,
    add_tenure_band: bool = True,
    k_threshold: int = 5,
    public_safe: bool = True,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, List[str], pd.DataFrame]:
    raw_df = df.copy()
    clean_raw = df.copy()
    masked_df = df.copy()
    pii_target = [c for c in (pii_cols or DEFAULT_PII_COLS) if c in raw_df.columns]

    for target in (clean_raw, masked_df):
        if "Property" in target.columns:
            target["Property_Clean"] = _norm_lookup(target["Property"], PROP_MAP, "Unknown")
        if "Department" in target.columns:
            target["Department"] = _norm_lookup(target["Department"], DEPT_MAP, "Unassigned")
        if "FTE_Status" in target.columns:
            target["FTE_Status"] = _norm_lookup(target["FTE_Status"], FTE_MAP, "Unknown")
        if "Union_Member" in target.columns:
            target["Union_Member"] = _norm_lookup(target["Union_Member"], UNION_MAP, "Unknown")
        if "Pay_Rate" in target.columns and "Pay_Band" not in target.columns:
            target["Pay_Band"] = _pay_band(target["Pay_Rate"])
        if add_tenure_band and "Hire_Date" in target.columns:
            hire_dt = pd.to_datetime(target["Hire_Date"], errors="coerce")
            yrs = (pd.Timestamp.today().normalize() - hire_dt).dt.days / 365.25
            target["Tenure_Band"] = pd.cut(
                yrs,
                bins=[-np.inf, 1, 3, 5, 10, np.inf],
                labels=["<1 yr", "1-3 yrs", "3-5 yrs", "5-10 yrs", "10+ yrs"],
            ).astype("string").fillna("Unknown")

    for col in pii_target:
        prefix = re.sub(r"[^A-Za-z0-9]", "", col)[:4].upper() or "TOK"
        if public_safe and col in HIGH_RISK_SUPPRESS_COLS:
            masked_df[col] = np.where(clean_raw[col].isna(), np.nan, "SUPPRESSED")
        else:
            masked_df[col] = masked_df[col].apply(lambda v: _token(v, prefix, salt))

    if "Supervisor_ID" in masked_df.columns:
        masked_df["Supervisor_ID"] = masked_df["Supervisor_ID"].apply(lambda v: _token(v, "SUP", salt))

    policy_df = build_policy_matrix(clean_raw, masked_df, pii_target, public_safe=public_safe)

    ledger_rows = []
    for col in clean_raw.columns:
        m_s = masked_df[col] if col in masked_df.columns else pd.Series([np.nan] * len(clean_raw))
        c_s = clean_raw[col]
        m_non_null = m_s.dropna().astype(str).str.strip()
        tok_pct = round(float(m_non_null.str.startswith("MASK_").mean() * 100), 1) if len(m_non_null) else 0.0
        exact_pct = round(float((c_s.astype("string").fillna("<NA>") == m_s.astype("string").fillna("<NA>")).mean() * 100), 1)
        ledger_rows.append({
            "Column": col,
            "Exact_Match_Pct": exact_pct,
            "MASK_Token_Pct": tok_pct,
            "Null_Parity_OK": bool(int(c_s.isna().sum()) == int(m_s.isna().sum())),
            "Masked_Unique": int(m_non_null.nunique()),
        })

    cohort_rows = []
    for col in [c for c in ["Employee_ID", "Supervisor_ID", "First_Name", "Last_Name"] if c in masked_df.columns]:
        vc = masked_df[col].dropna().value_counts()
        for tok, cnt in vc[vc > 1].head(10).items():
            idxs = masked_df.index[masked_df[col] == tok].tolist()
            cohort_rows.append({
                "Column": col,
                "Masked_Token": tok,
                "Rows_Matched": int(cnt),
                "Row_Indices": ", ".join(str(i) for i in idxs[:6]),
            })

    bullets = [
        f"Mode: {'Public / AI-Chat Safe (high-risk PII suppressed/banded)' if public_safe else 'Local Restricted (HMAC tokens active)'}.",
        f"Tier 1 analytics dimensions keep exact/canonical parity for joins and KPI rollups.",
        f"Tier 2 cohort keys preserve repeat-group joins via HMAC-SHA256 without exposing names.",
        f"Tier 3 direct identifiers stay protected from public/AI-chat leakage.",
    ]

    return (
        clean_raw,
        masked_df,
        pd.DataFrame(ledger_rows),
        pd.DataFrame(),
        pd.DataFrame(),
        pd.DataFrame(cohort_rows),
        pd.DataFrame(),
        bullets,
        policy_df,
    )
