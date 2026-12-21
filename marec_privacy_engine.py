from __future__ import annotations

import hashlib
import hmac
import os
from typing import Dict, List
import numpy as np
import pandas as pd

DEFAULT_SALT_ENV = "MAREC_HMAC_SALT"
DEFAULT_ID_SUFFIX = "Mask"
DEFAULT_SENSITIVE_COLS = ["First_Name", "Last_Name", "SSN_Last4", "DOB", "Email", "Phone"]


def resolve_salt(explicit_salt: str | None = None) -> str:
    if explicit_salt and explicit_salt.strip():
        return explicit_salt.strip()
    return os.environ.get(DEFAULT_SALT_ENV, "MAREC-LOCAL-SALT-2026")


def _hmac_code(value: str, scope: str, salt: str, length: int = 12) -> str:
    return hmac.new(
        salt.encode("utf-8"),
        f"{scope}:{value}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest().upper()[:length]


def _normalize_raw_id(value: object) -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    return str(value).strip()


def _same_number_masked_id(value: object, suffix: str = DEFAULT_ID_SUFFIX) -> object:
    raw = _normalize_raw_id(value)
    if pd.isna(raw):
        return np.nan
    text = str(raw)
    clean_suffix = (suffix or DEFAULT_ID_SUFFIX).strip()
    # Strip any prior trailing suffix so re-runs never double-stack "MaskMask"
    if clean_suffix and text.lower().endswith(clean_suffix.lower()):
        base = text[: -len(clean_suffix)]
    else:
        base = text
    return f"{base}{clean_suffix}"


def _mask_sensitive(value: object, col: str, salt: str, mode: str = "token") -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    if mode == "suppress":
        return "SUPPRESSED"
    if mode == "redact":
        return "REDACTED"
    return f"MASK_{_hmac_code(raw, f'PII:{col}', salt, length=12)}"


def build_full_sheet_masked_pair(
    df: pd.DataFrame,
    salt: str | None = None,
    id_suffix: str = DEFAULT_ID_SUFFIX,
    sensitive_cols: List[str] | None = None,
    sensitive_mode: str = "token",
    mask_supervisor_id: bool = False,
) -> Dict[str, object]:
    effective_salt = resolve_salt(salt)
    raw = df.reset_index(drop=True).copy()

    if "Record_UID" not in raw.columns:
        raw.insert(0, "Record_UID", [f"REC_{i + 1:05d}" for i in range(len(raw))])

    if "Employee_ID" in raw.columns:
        raw["Employee_ID"] = raw["Employee_ID"].apply(_normalize_raw_id)

    emp_series = raw["Employee_ID"].astype(str) if "Employee_ID" in raw.columns else pd.Series([""] * len(raw))
    token_numbers = [i + 1 for i in range(len(raw))]
    match_tokens = [
        f"TK_{token_numbers[i]:06d}_{_hmac_code(f'{i}|{emp_series.iat[i]}', 'ROW_MATCH', effective_salt, length=8)}"
        for i in range(len(raw))
    ]

    cleaned_raw = raw.copy()
    cleaned_raw.insert(1, "Token_Number", token_numbers)
    cleaned_raw.insert(2, "Match_Token", match_tokens)

    # Same number flow: raw stays E1196, masked becomes E1196Mask
    masked = cleaned_raw.copy()
    if "Employee_ID" in masked.columns:
        masked["Employee_ID"] = masked["Employee_ID"].apply(lambda v: _same_number_masked_id(v, id_suffix))
    if mask_supervisor_id and "Supervisor_ID" in masked.columns:
        masked["Supervisor_ID"] = masked["Supervisor_ID"].apply(lambda v: _same_number_masked_id(v, id_suffix))

    target_sensitive = [c for c in (sensitive_cols or DEFAULT_SENSITIVE_COLS) if c in raw.columns and c != "Employee_ID"]
    for col in target_sensitive:
        masked[col] = masked[col].apply(lambda v: _mask_sensitive(v, col, effective_salt, mode=sensitive_mode))

    raw_ui = cleaned_raw.copy()
    for col in target_sensitive:
        raw_ui[col] = np.where(raw_ui[col].isna(), np.nan, "[PROTECTED]")

    crosswalk = pd.DataFrame({
        "Token_Number": token_numbers,
        "Match_Token": match_tokens,
        "Record_UID": raw["Record_UID"],
        "Raw_Employee_ID": raw["Employee_ID"] if "Employee_ID" in raw.columns else np.nan,
        "Masked_Employee_ID": masked["Employee_ID"] if "Employee_ID" in masked.columns else np.nan,
    })

    proof_rows = []
    for col in cleaned_raw.columns:
        r_s = cleaned_raw[col]
        m_s = masked[col]
        exact_pct = round(
            float((r_s.astype("string").fillna("<NA>") == m_s.astype("string").fillna("<NA>")).mean() * 100),
            1,
        )
        null_parity = bool((r_s.isna() == m_s.isna()).all())
        if col in {"Token_Number", "Match_Token"}:
            status = "SHARED_MATCH_KEY"
        elif col == "Employee_ID":
            status = f"SAME_NUM_PLUS_{id_suffix}"
        elif col == "Supervisor_ID" and mask_supervisor_id:
            status = f"SUP_SAME_NUM_PLUS_{id_suffix}"
        elif col in target_sensitive:
            status = f"MASKED_{sensitive_mode.upper()}"
        else:
            status = "EXACT_PARITY"
        proof_rows.append({
            "Column": col,
            "Status": status,
            "Exact_Match_Pct": exact_pct,
            "Null_Parity": null_parity,
        })

    return {
        "cleaned_raw": cleaned_raw,
        "raw_ui": raw_ui,
        "masked": masked,
        "crosswalk": crosswalk,
        "proof": pd.DataFrame(proof_rows),
    }
