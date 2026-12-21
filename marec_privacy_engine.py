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


def _hmac_hex(value: object, prefix: str, salt: str, length: int = 12) -> str:
    raw = str(value).strip()
    return hmac.new(
        salt.encode("utf-8"),
        f"{prefix}:{raw}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:length].upper()


def _token(value: object, prefix: str, salt: str) -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    if raw.startswith("MASK_"):
        return raw
    return f"MASK_{_hmac_hex(raw, prefix, salt, length=12)}"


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


def _is_missing(val: object) -> bool:
    if val is None or pd.isna(val):
        return True
    return str(val).strip() in {"", "None", "nan", "<NA>"}


def build_match_summary(
    clean_raw: pd.DataFrame,
    masked_df: pd.DataFrame,
    pii_cols: List[str],
) -> Tuple[List[str], pd.DataFrame]:
    shared_cols = [c for c in clean_raw.columns if c in masked_df.columns]
    exact_cols, token_cols, null_cols = [], [], []
    rows = []

    for col in shared_cols:
        c_s = clean_raw[col].reset_index(drop=True)
        m_s = masked_df[col].reset_index(drop=True)
        c_na = c_s.map(_is_missing)
        m_na = m_s.map(_is_missing)
        null_ok = bool((c_na == m_na).all())
        if null_ok:
            null_cols.append(col)

        c_cmp = c_s.astype("string").fillna("<NA>")
        m_cmp = m_s.astype("string").fillna("<NA>")
        exact_pct = round(float((c_cmp == m_cmp).mean() * 100), 1)

        m_non_null = m_s[~m_na].astype(str)
        tok_pct = round(float(m_non_null.str.startswith("MASK_").mean() * 100), 1) if len(m_non_null) else 0.0
        r_uniq = int(c_s[~c_na].astype(str).nunique())
        m_uniq = int(m_non_null.nunique())
        repeats = int((m_non_null.value_counts() > 1).sum()) if len(m_non_null) else 0

        if col in {"Record_UID", "Record_Hash"} and exact_pct == 100.0:
            match_type = "AUDIT_KEY_EXACT"
            exact_cols.append(col)
        elif col in pii_cols and len(m_non_null) > 0 and tok_pct == 100.0:
            match_type = "HMAC_COHORT_MATCH"
            token_cols.append(col)
        elif col in HIGH_RISK_SUPPRESS_COLS and len(m_non_null) > 0 and (m_non_null == "SUPPRESSED").all():
            match_type = "SUPPRESSED_PROTECTED"
        elif exact_pct == 100.0:
            match_type = "EXACT_VALUE_MATCH"
            exact_cols.append(col)
        elif null_ok:
            match_type = "NULL_AND_SCHEMA_MATCH"
        else:
            match_type = "PARTIAL_DIFF"

        rows.append({
            "Column": col,
            "Match_Type": match_type,
            "Exact_Match_Pct": exact_pct,
            "MASK_Token_Pct": tok_pct,
            "Null_Parity": null_ok,
            "Raw_Unique": r_uniq,
            "Masked_Unique": m_uniq,
            "Repeat_Cohorts": repeats,
        })

    bullets = [
        f"Audit key lock: `Record_UID` and `Record_Hash` match 100% across {len(masked_df)} rows.",
        f"Exact value matches ({len(exact_cols)}): {', '.join(exact_cols) if exact_cols else 'None'}.",
        f"HMAC token-mapped columns ({len(token_cols)}): {', '.join(token_cols) if token_cols else 'None'}.",
        f"Null-position parity: {len(null_cols)}/{len(shared_cols)} shared columns align row-for-row.",
    ]
    return bullets, pd.DataFrame(rows)


def prepare_audit_views(
    df: pd.DataFrame,
    salt: str,
    pii_cols: List[str] | None = None,
    add_tenure_band: bool = True,
    public_safe: bool = True,
) -> Dict[str, object]:
    raw_df = df.reset_index(drop=True).copy()
    clean_raw = raw_df.copy()
    masked_df = raw_df.copy()
    pii_target = [c for c in (pii_cols or DEFAULT_PII_COLS) if c in raw_df.columns]

    emp_series = raw_df["Employee_ID"].astype(str) if "Employee_ID" in raw_df.columns else pd.Series([""] * len(raw_df))
    record_uids = [f"REC_{i + 1:05d}" for i in range(len(raw_df))]
    record_hashes = [
        f"AUD_{_hmac_hex(f'{i}|{emp_series.iat[i]}', 'AUDIT', salt, length=10)}"
        for i in range(len(raw_df))
    ]
    for target in (clean_raw, masked_df):
        target.insert(0, "Record_Hash", record_hashes)
        target.insert(0, "Record_UID", record_uids)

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

    # Align column order across both tables so scrolling/comparison stays relevant
    ordered_cols = ["Record_UID", "Record_Hash"]
    for c in ["Department", "Property_Clean", "FTE_Status", "Union_Member", "Tenure_Band", "Pay_Band"]:
        if c in clean_raw.columns and c in masked_df.columns and c not in ordered_cols:
            ordered_cols.append(c)
    for c in clean_raw.columns:
        if c in masked_df.columns and c not in ordered_cols:
            ordered_cols.append(c)

    clean_raw = clean_raw[ordered_cols]
    masked_df = masked_df[ordered_cols]

    # Add a unified Match_Relevance badge on every row
    emp_tok_col = "Employee_ID" if "Employee_ID" in masked_df.columns else None
    relevance_tags = []
    for i in range(len(masked_df)):
        if emp_tok_col and str(masked_df.at[i, emp_tok_col]).startswith("MASK_"):
            cnt = int((masked_df[emp_tok_col] == masked_df.at[i, emp_tok_col]).sum())
            tag = f"COHORT_JOIN ({cnt}x)" if cnt > 1 else "1:1_EXACT_LINK"
        else:
            tag = "DIM_PARITY_ONLY"
        relevance_tags.append(tag)
    clean_raw.insert(2, "Match_Relevance", relevance_tags)
    masked_df.insert(2, "Match_Relevance", relevance_tags)

    crosswalk_cols = {"Record_UID": record_uids, "Record_Hash": record_hashes, "Match_Relevance": relevance_tags}
    for key_col in ["Employee_ID", "Supervisor_ID", "First_Name", "Last_Name"]:
        if key_col in clean_raw.columns and key_col in masked_df.columns:
            crosswalk_cols[f"Masked_{key_col}"] = masked_df[key_col]
            crosswalk_cols[f"Raw_{key_col}_LOCAL_ONLY"] = (
                "[LOCKED_IN_PUBLIC_MODE]" if public_safe else clean_raw[key_col]
            )
    crosswalk_df = pd.DataFrame(crosswalk_cols)

    cohort_rows = []
    for col in [c for c in ["Employee_ID", "Supervisor_ID", "First_Name", "Last_Name"] if c in masked_df.columns]:
        vc = masked_df[col].dropna().value_counts()
        for tok, cnt in vc[vc > 1].head(10).items():
            uids = masked_df.loc[masked_df[col] == tok, "Record_UID"].tolist()
            cohort_rows.append({
                "Column": col,
                "Masked_Token": tok,
                "Rows_Matched": int(cnt),
                "Record_UIDs": ", ".join(uids[:6]),
            })
    cohort_df = pd.DataFrame(cohort_rows)

    bullets, match_summary_df = build_match_summary(clean_raw, masked_df, pii_target)

    return {
        "clean_raw": clean_raw,
        "masked_df": masked_df,
        "crosswalk_df": crosswalk_df,
        "cohort_df": cohort_df,
        "match_summary_df": match_summary_df,
        "bullets": bullets,
    }
