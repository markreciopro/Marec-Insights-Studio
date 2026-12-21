from __future__ import annotations

import hashlib
import hmac
import re
from typing import Dict, List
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
PUBLIC_DROP_COLS = {
    "First_Name",
    "Last_Name",
    "SSN_Last4",
    "DOB",
    "Email",
    "Phone",
    "Pay_Rate",
    "Job_Title",
    "Hire_Date",
}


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
    if raw.startswith(("PK_", "MASK_", "SUP_")):
        return raw
    return f"{prefix}_{_hmac_hex(raw, prefix, salt, length=12)}"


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


def transform_hr_dataset(
    df: pd.DataFrame,
    salt: str,
    pk_cols: List[str] | None = None,
    pii_cols: List[str] | None = None,
    public_safe: bool = True,
) -> Dict[str, pd.DataFrame]:
    raw = df.reset_index(drop=True).copy()
    pk_target = [c for c in (pk_cols or DEFAULT_PK_COLS) if c in raw.columns]
    pii_target = [c for c in (pii_cols or DEFAULT_PII_COLS) if c in raw.columns]

    # 1. Canonicalize once
    cleaned = raw.copy()
    if "Property" in cleaned.columns:
        cleaned["Property_Clean"] = _norm_lookup(cleaned["Property"], PROP_MAP, "Unknown")
    if "Department" in cleaned.columns:
        cleaned["Department"] = _norm_lookup(cleaned["Department"], DEPT_MAP, "Unassigned")
    if "FTE_Status" in cleaned.columns:
        cleaned["FTE_Status"] = _norm_lookup(cleaned["FTE_Status"], FTE_MAP, "Unknown")
    if "Union_Member" in cleaned.columns:
        cleaned["Union_Member"] = _norm_lookup(cleaned["Union_Member"], UNION_MAP, "Unknown")
    if "Pay_Rate" in cleaned.columns and "Pay_Band" not in cleaned.columns:
        cleaned["Pay_Band"] = _pay_band(cleaned["Pay_Rate"])
    if "Hire_Date" in cleaned.columns and "Tenure_Band" not in cleaned.columns:
        cleaned["Tenure_Band"] = _tenure_band(cleaned["Hire_Date"])

    emp_col = raw["Employee_ID"].astype(str) if "Employee_ID" in raw.columns else pd.Series([""] * len(raw))
    uids = [f"REC_{i + 1:05d}" for i in range(len(raw))]
    hashes = [f"AUD_{_hmac_hex(f'{i}|{emp_col.iat[i]}', 'AUDIT', salt, 10)}" for i in range(len(raw))]

    cleaned.insert(0, "Record_Hash", hashes)
    cleaned.insert(0, "Record_UID", uids)

    # 2. Tokenize primary keys & PII into Public Masked copy
    masked = cleaned.copy()
    for col in pk_target:
        masked[col] = masked[col].apply(lambda v: _token(v, "PK", salt))
    for col in pii_target:
        if col in pk_target:
            continue
        prefix = re.sub(r"[^A-Za-z0-9]", "", col)[:4].upper() or "MASK"
        masked[col] = masked[col].apply(lambda v: _token(v, prefix, salt))
    if "Supervisor_ID" in masked.columns:
        masked["Supervisor_ID"] = masked["Supervisor_ID"].apply(lambda v: _token(v, "SUP", salt))

    if public_safe:
        drop_cols = [c for c in PUBLIC_DROP_COLS if c in masked.columns and c not in pk_target]
        masked = masked.drop(columns=drop_cols)

    # 3. Protected UI view for Cleaned Raw
    raw_ui = cleaned.copy()
    if public_safe:
        for c in set(pii_target) | PUBLIC_DROP_COLS:
            if c in raw_ui.columns:
                raw_ui[c] = np.where(raw_ui[c].isna(), np.nan, "[PROTECTED]")

    # 4. Offline Local Crosswalk Vault
    vault_data = {"Record_UID": uids, "Record_Hash": hashes}
    for col in pk_target:
        vault_data[f"Public_PK_{col}"] = masked[col] if col in masked.columns else cleaned[col].apply(lambda v: _token(v, "PK", salt))
        vault_data[f"Raw_{col}_LOCAL_ONLY"] = "[LOCKED_IN_PUBLIC_MODE]" if public_safe else cleaned[col]
    vault = pd.DataFrame(vault_data)

    # 5. Single Match Proof table
    proof_rows = []
    for col in cleaned.columns:
        in_masked = col in masked.columns
        r_s = cleaned[col]
        m_s = masked[col] if in_masked else pd.Series([np.nan] * len(cleaned))
        null_parity = bool((r_s.isna() == m_s.isna()).all())
        if col in {"Record_UID", "Record_Hash"}:
            mode = "EXACT_AUDIT_KEY"
        elif col in pk_target and in_masked:
            mode = "PK_TOKEN_JOIN"
        elif in_masked and str(m_s.dropna().iloc[0] if not m_s.dropna().empty else "").startswith(("PK_", "MASK_", "SUP_")):
            mode = "HMAC_TOKEN"
        elif in_masked:
            mode = "EXACT_DIM_MATCH"
        else:
            mode = "DROPPED_FOR_PUBLIC"
        proof_rows.append({
            "Column": col,
            "Mode": mode,
            "Null_Parity": null_parity,
            "Raw_Unique": int(r_s.dropna().nunique()),
            "Masked_Unique": int(m_s.dropna().nunique()) if in_masked else 0,
        })

    return {
        "raw_ui": raw_ui,
        "masked": masked,
        "vault": vault,
        "proof": pd.DataFrame(proof_rows),
    }
