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
    "banquets": "Banquets & Events",
    "banquet": "Banquets & Events",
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

DEFAULT_PK_COLS = ["Employee_ID"]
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
PUBLIC_DROP_COLS = {"First_Name", "Last_Name", "SSN_Last4", "DOB", "Email", "Phone", "Pay_Rate", "Job_Title", "Hire_Date"}


def _hmac_token(value: object, prefix: str, salt: str, length: int = 12) -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    if raw.startswith(("PK_", "MASK_")):
        return raw
    digest = hmac.new(
        salt.encode("utf-8"),
        f"{prefix}:{raw}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:length].upper()
    return f"{prefix}_{digest}"


def _norm_lookup(series: pd.Series, mapping: Dict[str, str], fallback: str = "Unknown") -> pd.Series:
    cleaned = (
        series.astype("string")
        .str.strip()
        .str.lower()
        .str.replace(r"\s+", " ", regex=True)
    )
    return cleaned.map(mapping).fillna(series.astype("string").str.strip().str.title()).fillna(fallback)


def _pay_band(series: pd.Series) -> pd.Series:
    nums = pd.to_numeric(series.astype("string").str.replace(r"[$,]", "", regex=True), errors="coerce")
    return pd.cut(
        nums,
        bins=[-np.inf, 20, 30, 40, 60, np.inf],
        labels=["<$20/hr", "$20-$29.99/hr", "$30-$39.99/hr", "$40-$59.99/hr", "$60+/hr"],
    ).astype("string").fillna("Unknown")


def _tenure_band(series: pd.Series) -> pd.Series:
    dt = pd.to_datetime(series, errors="coerce")
    yrs = (pd.Timestamp.today().normalize() - dt).dt.days / 365.25
    return pd.cut(
        yrs,
        bins=[-np.inf, 1, 3, 5, 10, np.inf],
        labels=["<1 yr", "1-3 yrs", "3-5 yrs", "5-10 yrs", "10+ yrs"],
    ).astype("string").fillna("Unknown")


def build_public_masked_package(
    df: pd.DataFrame,
    salt: str,
    pk_cols: List[str] | None = None,
    pii_cols: List[str] | None = None,
    public_chat_safe: bool = True,
) -> Dict[str, object]:
    raw = df.reset_index(drop=True).copy()
    cleaned_raw = raw.copy()

    pk_target = [c for c in (pk_cols or DEFAULT_PK_COLS) if c in raw.columns]
    pii_target = [c for c in (pii_cols or DEFAULT_PII_COLS) if c in raw.columns]

    # 1. Canonicalize Cleaned Raw
    if "Property" in cleaned_raw.columns:
        cleaned_raw["Property_Clean"] = _norm_lookup(cleaned_raw["Property"], PROP_MAP, "Unknown")
    if "Department" in cleaned_raw.columns:
        cleaned_raw["Department"] = _norm_lookup(cleaned_raw["Department"], DEPT_MAP, "Unassigned")
    if "FTE_Status" in cleaned_raw.columns:
        cleaned_raw["FTE_Status"] = _norm_lookup(cleaned_raw["FTE_Status"], FTE_MAP, "Unknown")
    if "Union_Member" in cleaned_raw.columns:
        cleaned_raw["Union_Member"] = _norm_lookup(cleaned_raw["Union_Member"], UNION_MAP, "Unknown")
    if "Pay_Rate" in cleaned_raw.columns and "Pay_Band" not in cleaned_raw.columns:
        cleaned_raw["Pay_Band"] = _pay_band(cleaned_raw["Pay_Rate"])
    if "Hire_Date" in cleaned_raw.columns and "Tenure_Band" not in cleaned_raw.columns:
        cleaned_raw["Tenure_Band"] = _tenure_band(cleaned_raw["Hire_Date"])

    record_uids = [f"REC_{i + 1:05d}" for i in range(len(cleaned_raw))]
    cleaned_raw.insert(0, "Record_UID", record_uids)

    # 2. Build Public / AI-Chat Safe Masked Copy
    masked = cleaned_raw.copy()
    for col in pk_target:
        masked[col] = masked[col].apply(lambda v: _hmac_token(v, "PK", salt))
    for col in pii_target:
        if col in pk_target:
            continue
        prefix = re.sub(r"[^A-Za-z0-9]", "", col)[:4].upper() or "MASK"
        masked[col] = masked[col].apply(lambda v: _hmac_token(v, prefix, salt))

    if "Supervisor_ID" in masked.columns:
        masked["Supervisor_ID"] = masked["Supervisor_ID"].apply(lambda v: _hmac_token(v, "SUP", salt))

    if public_chat_safe:
        drop_these = [c for c in PUBLIC_DROP_COLS if c in masked.columns and c not in pk_target]
        masked = masked.drop(columns=drop_these)

    # 3. Protected Raw view for UI display (never leaks raw PII in public mode)
    protected_raw_view = cleaned_raw.copy()
    if public_chat_safe:
        for c in set(pii_target) | PUBLIC_DROP_COLS:
            if c in protected_raw_view.columns:
                protected_raw_view[c] = np.where(protected_raw_view[c].isna(), np.nan, "[PROTECTED]")

    # 4. Local Crosswalk Vault (offline client re-identification only)
    vault_rows = {"Record_UID": record_uids}
    for col in pk_target:
        vault_rows[f"Public_PK_{col}"] = masked[col] if col in masked.columns else [
            _hmac_token(v, "PK", salt) for v in cleaned_raw[col]
        ]
        vault_rows[f"Raw_{col}_LOCAL_ONLY"] = cleaned_raw[col]
    vault_df = pd.DataFrame(vault_rows)

    # 5. Match & Parity Proof Table
    proof_rows = []
    for col in cleaned_raw.columns:
        r_s = cleaned_raw[col]
        in_masked = col in masked.columns
        m_s = masked[col] if in_masked else pd.Series([np.nan] * len(cleaned_raw))
        r_na = r_s.isna()
        m_na = m_s.isna()
        null_parity = bool((r_na == m_na).all())

        if col == "Record_UID":
            status, note = "EXACT_AUDIT_KEY", "100% row-order parity"
        elif col in pk_target and in_masked:
            status, note = "TOKENIZED_PK", "Deterministic PK_* join key for public/AI use"
        elif in_masked and str(m_s.dropna().iloc[0] if not m_s.dropna().empty else "").startswith(("PK_", "MASK_", "SUP_")):
            status, note = "TOKENIZED_ATTR", "HMAC-masked cohort attribute"
        elif in_masked:
            exact_pct = round(float((r_s.astype("string").fillna("<NA>") == m_s.astype("string").fillna("<NA>")).mean() * 100), 1)
            status, note = "EXACT_DIM_MATCH", f"{exact_pct}% identical canonical values"
        else:
            status, note = "DROPPED_FOR_PUBLIC", "Removed from public/AI export"

        proof_rows.append({
            "Column": col,
            "Status": status,
            "Null_Parity": null_parity,
            "Raw_Unique": int(r_s.dropna().nunique()),
            "Masked_Unique": int(m_s.dropna().nunique()) if in_masked else 0,
            "Notes": note,
        })

    return {
        "cleaned_raw": cleaned_raw,
        "protected_raw_view": protected_raw_view,
        "masked_public": masked,
        "vault_df": vault_df,
        "proof_df": pd.DataFrame(proof_rows),
    }
