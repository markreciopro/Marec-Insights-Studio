from __future__ import annotations

import hashlib
import hmac
from typing import Dict, List
import numpy as np
import pandas as pd

DEFAULT_ID_TOKEN = "markec"
DEFAULT_SENSITIVE_COLS = ["First_Name", "Last_Name", "Email", "Phone", "SSN_Last4", "DOB"]


def _tag(value: str, salt: str, digits: int = 4) -> str:
    digest = hmac.new(
        salt.encode("utf-8"),
        value.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    num = int(digest[:12], 16) % (10 ** digits)
    return f"{num:0{digits}d}"


def _append_id_token(value: object, token: str) -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    clean_token = (token or DEFAULT_ID_TOKEN).strip()
    return raw if raw.endswith(clean_token) else f"{raw}{clean_token}"


def _mask_sensitive(value: object, col: str, salt: str, mode: str = "alias") -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    code = _tag(f"{col}:{raw}", salt, digits=4)

    if mode == "redact":
        return "PROTECTED"
    if col == "First_Name":
        return f"Member_{code}"
    if col == "Last_Name":
        return f"Family_{code}"
    if col == "Email":
        return f"user_{code}@protected.local"
    if col == "Phone":
        return f"(702) 555-{code}"
    if col == "SSN_Last4":
        return f"***-{code}"
    if col == "DOB":
        return f"XXXX-XX-{code[:2]}"
    return f"PROT_{code}"


def build_token_matched_pair(
    df: pd.DataFrame,
    id_token: str = DEFAULT_ID_TOKEN,
    salt: str = "MAREC-TOKEN-2026",
    sensitive_cols: List[str] | None = None,
    sensitive_mode: str = "alias",
) -> Dict[str, pd.DataFrame]:
    raw = df.reset_index(drop=True).copy()
    if "Record_UID" not in raw.columns:
        raw.insert(0, "Record_UID", [f"REC_{i + 1:05d}" for i in range(len(raw))])

    target_sens = [c for c in (sensitive_cols or DEFAULT_SENSITIVE_COLS) if c in raw.columns]

    masked = raw.copy()
    if "Employee_ID" in masked.columns:
        masked["Employee_ID"] = masked["Employee_ID"].apply(lambda v: _append_id_token(v, id_token))

    for col in target_sens:
        masked[col] = masked[col].apply(lambda v: _mask_sensitive(v, col, salt, mode=sensitive_mode))

    raw_ui = raw.copy()
    for col in target_sens:
        raw_ui[col] = np.where(raw_ui[col].isna(), np.nan, "[PROTECTED]")

    proof_rows = []
    for col in raw.columns:
        r_s, m_s = raw[col], masked[col]
        exact_pct = round(
            float((r_s.astype("string").fillna("<NA>") == m_s.astype("string").fillna("<NA>")).mean() * 100),
            1,
        )
        null_parity = bool((r_s.isna() == m_s.isna()).all())
        if col == "Employee_ID":
            status = f"ID_PLUS_TOKEN({id_token})"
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
        "Record_UID": raw["Record_UID"],
        "Masked_Employee_ID": masked["Employee_ID"] if "Employee_ID" in masked.columns else np.nan,
        "Raw_Employee_ID": raw["Employee_ID"] if "Employee_ID" in raw.columns else np.nan,
        "ID_Token": id_token,
    })

    return {
        "raw_ui": raw_ui,
        "masked": masked,
        "proof": pd.DataFrame(proof_rows),
        "crosswalk": crosswalk,
    }
