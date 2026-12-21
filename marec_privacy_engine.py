from __future__ import annotations

import hashlib
import hmac
import os
import re
from typing import Dict, List
import numpy as np
import pandas as pd

DEFAULT_SALT_ENV = "MAREC_HMAC_SALT"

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

DEFAULT_KEY_COLS = ["Employee_ID", "Supervisor_ID"]
DEFAULT_PII_COLS = ["First_Name", "Last_Name", "SSN_Last4", "DOB", "Email", "Phone"]
PUBLIC_DROP_COLS = {"First_Name", "Last_Name", "SSN_Last4", "DOB", "Email", "Phone", "Pay_Rate", "Hire_Date"}


def resolve_salt(explicit_salt: str | None = None) -> str:
    if explicit_salt and explicit_salt.strip():
        return explicit_salt.strip()
    return os.environ.get(DEFAULT_SALT_ENV, "CHANGE-ME-LOCAL-ENGAGEMENT-SALT")


def _hmac_hex(value: str, prefix: str, salt: str, length: int = 12) -> str:
    digest = hmac.new(
        salt.encode("utf-8"),
        f"{prefix}:{value}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest().upper()
    return digest[:length]


def _token(value: object, prefix: str, salt: str) -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    if raw.startswith(("PK_", "MASK_", "SUP_", "AUD_")):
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


def run_tiered_pipeline(
    df: pd.DataFrame,
    tier: str = "Public / AI-Chat Safe",
    salt: str | None = None,
    key_cols: List[str] | None = None,
    pii_cols: List[str] | None = None,
    min_cohort_k: int = 3,
) -> Dict[str, object]:
    effective_salt = resolve_salt(salt)
    raw = df.reset_index(drop=True).copy()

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

    emp_raw = raw["Employee_ID"].astype(str) if "Employee_ID" in raw.columns else pd.Series([""] * len(raw))
    uids = [f"REC_{i + 1:05d}" for i in range(len(raw))]
    hashes = [f"AUD_{_hmac_hex(f'{i}|{emp_raw.iat[i]}', 'AUDIT', effective_salt, 10)}" for i in range(len(raw))]

    cleaned.insert(0, "Record_Hash", hashes)
    cleaned.insert(0, "Record_UID", uids)

    target_keys = [c for c in (key_cols or DEFAULT_KEY_COLS) if c in raw.columns]
    target_pii = [c for c in (pii_cols or DEFAULT_PII_COLS) if c in raw.columns]

    masked = cleaned.copy()
    is_public = tier.startswith("Public")
    is_vault = tier.startswith("Restricted")

    for col in target_keys:
        prefix = "SUP" if col == "Supervisor_ID" else "PK"
        masked[col] = masked[col].apply(lambda v: _token(v, prefix, effective_salt))

    for col in target_pii:
        if is_public:
            masked[col] = np.where(masked[col].isna(), np.nan, "SUPPRESSED")
        else:
            prefix = re.sub(r"[^A-Za-z0-9]", "", col)[:4].upper() or "MASK"
            masked[col] = masked[col].apply(lambda v: _token(v, prefix, effective_salt))

    if is_public:
        drops = [c for c in PUBLIC_DROP_COLS if c in masked.columns]
        masked = masked.drop(columns=drops)

    # Protected UI view for Cleaned Raw
    raw_ui = cleaned.copy()
    for col in set(target_pii) | PUBLIC_DROP_COLS:
        if col in raw_ui.columns:
            raw_ui[col] = np.where(raw_ui[col].isna(), np.nan, "[PROTECTED]")

    # Offline vault (only populated in Restricted Vault tier)
    vault_payload = {"Record_UID": uids, "Record_Hash": hashes}
    for col in target_keys:
        vault_payload[f"Token_{col}"] = masked[col] if col in masked.columns else cleaned[col].apply(
            lambda v: _token(v, "SUP" if col == "Supervisor_ID" else "PK", effective_salt)
        )
        vault_payload[f"Raw_{col}_OFFLINE_ONLY"] = raw[col] if is_vault else "[LOCKED_OUTSIDE_VAULT]"
    vault_df = pd.DataFrame(vault_payload)

    # Cohort k-anonymity check on canonical dimensions
    cohort_dims = [c for c in ["Department", "FTE_Status", "Tenure_Band", "Pay_Band"] if c in masked.columns]
    small_cohorts = pd.DataFrame()
    if cohort_dims:
        grp = masked.groupby(cohort_dims, dropna=False).size().reset_index(name="Headcount")
        small_cohorts = grp[grp["Headcount"] < min_cohort_k].sort_values("Headcount")

    # Proof & gate checks
    proof_rows = []
    pii_leaks = 0
    for col in cleaned.columns:
        in_masked = col in masked.columns
        r_s = cleaned[col]
        m_s = masked[col] if in_masked else pd.Series([np.nan] * len(cleaned))
        null_parity = bool((r_s.isna() == m_s.isna()).all())

        if col in {"Record_UID", "Record_Hash"}:
            status = "EXACT_AUDIT_KEY"
        elif col in target_keys and in_masked:
            status = "HMAC_KEY_TOKEN"
        elif col in target_pii and is_public:
            status = "SUPPRESSED"
        elif col in target_pii and in_masked:
            status = "HMAC_PII_TOKEN"
        elif in_masked:
            status = "CANONICAL_MATCH"
        else:
            status = "DROPPED_FOR_PUBLIC"

        if is_public and col in {"Email", "Phone", "SSN_Last4", "DOB", "Pay_Rate", "Hire_Date"} and in_masked:
            pii_leaks += 1

        proof_rows.append({
            "Column": col,
            "Status": status,
            "Null_Parity": null_parity,
            "Raw_Unique": int(r_s.dropna().nunique()),
            "Masked_Unique": int(m_s.dropna().nunique()) if in_masked else 0,
        })

    gate_passed = (pii_leaks == 0) and (not is_public or "Pay_Rate" not in masked.columns)

    return {
        "raw_ui": raw_ui,
        "masked": masked,
        "vault": vault_df,
        "proof": pd.DataFrame(proof_rows),
        "small_cohorts": small_cohorts,
        "gate_passed": gate_passed,
        "small_cohort_count": int(len(small_cohorts)),
    }
