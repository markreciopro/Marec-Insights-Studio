from __future__ import annotations

import hashlib
import hmac
from typing import Dict, List
import numpy as np
import pandas as pd

DEFAULT_ID_COLS = ["Employee_ID", "Supervisor_ID"]
DEFAULT_SENSITIVE_COLS = ["First_Name", "Last_Name", "Email", "Phone", "SSN_Last4", "DOB"]


def _hmac_code(value: str, salt: str, length: int = 4) -> str:
    digest = hmac.new(
        salt.encode("utf-8"),
        value.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest().upper()
    return digest[:length]


def _slightly_changed_id(value: object, col: str, salt: str, suffix_len: int = 4) -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    tag = _hmac_code(f"ID:{col}:{raw}", salt, length=suffix_len)
    return f"{raw}-{tag}"


def _mask_sensitive(value: object, col: str, salt: str, mode: str = "alias") -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    tag = _hmac_code(f"PII:{col}:{raw}", salt, length=4)

    if mode == "redact":
        return "PROTECTED"
    if col == "First_Name":
        return f"Member_{tag}"
    if col == "Last_Name":
        return f"Family_{tag}"
    if col == "Email":
        return f"user_{tag.lower()}@protected.local"
    if col == "Phone":
        return f"(702) 555-{tag}"
    if col == "SSN_Last4":
        return f"***-{tag}"
    if col == "DOB":
        return f"XXXX-XX-{tag[:2]}"
    return f"PROT_{tag}"


def build_tracked_masked_pair(
    df: pd.DataFrame,
    salt: str = "MAREC-TRACK-2026",
    id_cols: List[str] | None = None,
    sensitive_cols: List[str] | None = None,
    id_suffix_len: int = 4,
    sensitive_mode: str = "alias",
) -> Dict[str, pd.DataFrame]:
    raw = df.reset_index(drop=True).copy()
    if "Record_UID" not in raw.columns:
        raw.insert(0, "Record_UID", [f"REC_{i + 1:05d}" for i in range(len(raw))])

    emp_col = raw["Employee_ID"].astype(str) if "Employee_ID" in raw.columns else pd.Series([""] * len(raw))
    track_tokens = [
        f"TK_{_hmac_code(f'TRACK:{i}|{emp_col.iat[i]}', salt, length=12)}"
        for i in range(len(raw))
    ]

    target_ids = [c for c in (id_cols or DEFAULT_ID_COLS) if c in raw.columns]
    target_sens = [c for c in (sensitive_cols or DEFAULT_SENSITIVE_COLS) if c in raw.columns]

    cleaned_raw = raw.copy()
    cleaned_raw.insert(1, "Row_Track_Token", track_tokens)

    masked = raw.copy()
    masked.insert(1, "Row_Track_Token", track_tokens)
    for col in target_ids:
        masked[col] = masked[col].apply(lambda v: _slightly_changed_id(v, col, salt, suffix_len=id_suffix_len))
    for col in target_sens:
        masked[col] = masked[col].apply(lambda v: _mask_sensitive(v, col, salt, mode=sensitive_mode))

    raw_ui = cleaned_raw.copy()
    for col in target_sens:
        raw_ui[col] = np.where(raw_ui[col].isna(), np.nan, "[PROTECTED]")

    proof_rows = []
    for col in cleaned_raw.columns:
        r_s, m_s = cleaned_raw[col], masked[col]
        exact_pct = round(
            float((r_s.astype("string").fillna("<NA>") == m_s.astype("string").fillna("<NA>")).mean() * 100),
            1,
        )
        null_parity = bool((r_s.isna() == m_s.isna()).all())
        if col == "Row_Track_Token":
            status = "SHARED_TRACK_TOKEN"
        elif col in target_ids:
            status = f"ID_SLIGHT_CHANGE(+{id_suffix_len})"
        elif col in target_sens:
            status = f"MASKED_{sensitive_mode.upper()}"
        else:
            status = "IDENTICAL_PARITY"
        proof_rows.append({
            "Column": col,
            "Status": status,
            "Exact_Match_Pct": exact_pct,
            "Null_Parity": null_parity,
        })

    crosswalk = pd.DataFrame({
        "Row_Track_Token": track_tokens,
        "Record_UID": raw["Record_UID"],
        "Masked_Employee_ID": masked["Employee_ID"] if "Employee_ID" in masked.columns else np.nan,
        "Raw_Employee_ID_LOCAL_ONLY": raw["Employee_ID"] if "Employee_ID" in raw.columns else np.nan,
    })

    return {
        "raw_ui": raw_ui,
        "masked": masked,
        "proof": pd.DataFrame(proof_rows),
        "crosswalk": crosswalk,
    }
