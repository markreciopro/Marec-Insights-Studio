from __future__ import annotations

import hashlib
import hmac
import os
from typing import Dict, List
import numpy as np
import pandas as pd

DEFAULT_SALT_ENV = "MAREC_HMAC_SALT"
DEFAULT_ID_COLS = ["Record_UID", "Employee_ID", "Supervisor_ID"]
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


def _mask_sensitive(value: object, col: str, salt: str, mode: str = "mask") -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    if mode == "suppress":
        return "SUPPRESSED"
    if mode == "redact":
        return "REDACTED"
    return f"MASK_{_hmac_code(raw, f'PII:{col}', salt, length=12)}"


def build_same_id_masked_pair(
    df: pd.DataFrame,
    salt: str | None = None,
    id_cols: List[str] | None = None,
    sensitive_cols: List[str] | None = None,
    mask_mode: str = "mask",
) -> Dict[str, object]:
    effective_salt = resolve_salt(salt)
    raw = df.reset_index(drop=True).copy()

    if "Record_UID" not in raw.columns:
        raw.insert(0, "Record_UID", [f"REC_{i + 1:05d}" for i in range(len(raw))])

    target_ids = [c for c in (id_cols or DEFAULT_ID_COLS) if c in raw.columns]
    target_sensitive = [
        c for c in (sensitive_cols or DEFAULT_SENSITIVE_COLS)
        if c in raw.columns and c not in target_ids
    ]

    key_seed = [
        "|".join(
            [str(i)] + [("" if pd.isna(raw.at[i, c]) else str(raw.at[i, c]).strip()) for c in target_ids]
        )
        for i in range(len(raw))
    ]
    token_codes = [
        f"TK_{i + 1:06d}_{_hmac_code(key_seed[i], 'ROW_TOKEN', effective_salt, length=10)}"
        for i in range(len(raw))
    ]

    cleaned_raw = raw.copy()
    cleaned_raw.insert(1, "Token_Code", token_codes)

    # Keep all ID columns identical between Cleaned Raw and Masked; mask all sensitive columns
    masked = cleaned_raw.copy()
    for col in target_sensitive:
        masked[col] = masked[col].apply(lambda v: _mask_sensitive(v, col, effective_salt, mode=mask_mode))

    raw_ui = cleaned_raw.copy()
    for col in target_sensitive:
        raw_ui[col] = np.where(raw_ui[col].isna(), np.nan, "[PROTECTED]")

    crosswalk = pd.DataFrame({"Token_Code": token_codes})
    for col in target_ids:
        crosswalk[col] = raw[col]

    proof_rows = []
    for col in cleaned_raw.columns:
        r_s = cleaned_raw[col]
        m_s = masked[col]
        exact_pct = round(
            float((r_s.astype("string").fillna("<NA>") == m_s.astype("string").fillna("<NA>")).mean() * 100),
            1,
        )
        null_parity = bool((r_s.isna() == m_s.isna()).all())
        if col == "Token_Code":
            status = "SHARED_TOKEN_CODE"
        elif col in target_ids:
            status = "IDENTICAL_ID"
        elif col in target_sensitive:
            status = f"MASKED_{mask_mode.upper()}"
        else:
            status = "IDENTICAL_PARITY"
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
        "id_cols": target_ids,
        "sensitive_cols": target_sensitive,
    }
