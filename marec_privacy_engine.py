from __future__ import annotations

import hashlib
import hmac
import os
import re
from typing import Dict, List
import numpy as np
import pandas as pd

DEFAULT_SALT_ENV = "MAREC_HMAC_SALT"
DEFAULT_PII_COLS = ["First_Name", "Last_Name", "SSN_Last4", "DOB", "Email", "Phone"]
PUBLIC_DROP_COLS = {"First_Name", "Last_Name", "SSN_Last4", "DOB", "Email", "Phone", "Pay_Rate", "Hire_Date"}


def resolve_salt(explicit_salt: str | None = None) -> str:
    if explicit_salt and explicit_salt.strip():
        return explicit_salt.strip()
    return os.environ.get(DEFAULT_SALT_ENV, "CHANGE-ME-LOCAL-ENGAGEMENT-SALT")


def _hmac_hex(value: str, scope: str, salt: str, length: int = 12) -> str:
    return hmac.new(
        salt.encode("utf-8"),
        f"{scope}:{value}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest().upper()[:length]


def _similar_employee_id(value: object, salt: str, suffix_len: int = 4) -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    tag = _hmac_hex(raw, "EMP_SIM", salt, length=suffix_len)
    return raw if raw.endswith(f"_{tag}") else f"{raw}_{tag}"


def _opaque_token(value: object, prefix: str, salt: str) -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    if raw.startswith(("PK_", "TID_", "SUP_", "MASK_")):
        return raw
    return f"{prefix}_{_hmac_hex(raw, prefix, salt, length=12)}"


def build_token_matched_dataset(
    df: pd.DataFrame,
    salt: str | None = None,
    id_mode: str = "Similar ID (E1196_9A4F)",
    suffix_len: int = 4,
    pii_cols: List[str] | None = None,
    public_safe: bool = False,
) -> Dict[str, object]:
    effective_salt = resolve_salt(salt)
    raw = df.reset_index(drop=True).copy()
    if "Record_UID" not in raw.columns:
        raw.insert(0, "Record_UID", [f"REC_{i + 1:05d}" for i in range(len(raw))])

    emp_raw = raw["Employee_ID"].astype(str) if "Employee_ID" in raw.columns else pd.Series([""] * len(raw))
    token_ids = [
        f"TID_{_hmac_hex(f'{i}|{emp_raw.iat[i]}', 'ROW_TID', effective_salt, length=12)}"
        for i in range(len(raw))
    ]

    cleaned_raw = raw.copy()
    cleaned_raw.insert(1, "Token_ID", token_ids)

    masked = cleaned_raw.copy()
    target_pii = [c for c in (pii_cols or DEFAULT_PII_COLS) if c in raw.columns]

    if "Employee_ID" in masked.columns:
        if id_mode.startswith("Similar"):
            masked["Employee_ID"] = masked["Employee_ID"].apply(
                lambda v: _similar_employee_id(v, effective_salt, suffix_len=suffix_len)
            )
        else:
            masked["Employee_ID"] = masked["Employee_ID"].apply(
                lambda v: _opaque_token(v, "PK", effective_salt)
            )

    if "Supervisor_ID" in masked.columns and public_safe:
        masked["Supervisor_ID"] = masked["Supervisor_ID"].apply(
            lambda v: _opaque_token(v, "SUP", effective_salt)
        )

    for col in target_pii:
        if public_safe:
            masked[col] = np.where(masked[col].isna(), np.nan, "SUPPRESSED")
        else:
            prefix = re.sub(r"[^A-Za-z0-9]", "", col)[:4].upper() or "MASK"
            masked[col] = masked[col].apply(lambda v: _opaque_token(v, prefix, effective_salt))

    if public_safe:
        drops = [c for c in PUBLIC_DROP_COLS if c in masked.columns]
        masked = masked.drop(columns=drops)

    raw_ui = cleaned_raw.copy()
    for col in set(target_pii) | (PUBLIC_DROP_COLS if public_safe else set()):
        if col in raw_ui.columns:
            raw_ui[col] = np.where(raw_ui[col].isna(), np.nan, "[PROTECTED]")

    vault = pd.DataFrame({
        "Token_ID": token_ids,
        "Record_UID": raw["Record_UID"],
        "Masked_Employee_ID": masked["Employee_ID"] if "Employee_ID" in masked.columns else np.nan,
        "Raw_Employee_ID_LOCAL_ONLY": raw["Employee_ID"] if "Employee_ID" in raw.columns else np.nan,
    })

    proof_rows = []
    for col in cleaned_raw.columns:
        in_masked = col in masked.columns
        r_s = cleaned_raw[col]
        m_s = masked[col] if in_masked else pd.Series([np.nan] * len(cleaned_raw))
        exact_pct = round(
            float((r_s.astype("string").fillna("<NA>") == m_s.astype("string").fillna("<NA>")).mean() * 100),
            1,
        ) if in_masked else 0.0
        null_parity = bool((r_s.isna() == m_s.isna()).all()) if in_masked else False

        if col == "Token_ID":
            status = "SHARED_TOKEN_ID"
        elif col == "Employee_ID":
            status = "SIMILAR_ID_SUFFIX" if id_mode.startswith("Similar") else "OPAQUE_PK_TOKEN"
        elif col in target_pii and in_masked:
            status = "SUPPRESSED" if public_safe else "HMAC_MASKED"
        elif in_masked:
            status = "EXACT_MATCH" if exact_pct == 100.0 else "TOKEN_OR_PARTIAL"
        else:
            status = "DROPPED_FOR_PUBLIC"

        proof_rows.append({
            "Column": col,
            "Status": status,
            "Exact_Match_Pct": exact_pct,
            "Null_Parity": null_parity,
        })

    return {
        "raw_ui": raw_ui,
        "masked": masked,
        "proof": pd.DataFrame(proof_rows),
        "vault": vault,
    }
