from __future__ import annotations

import hashlib
import hmac
from typing import Dict, List
import numpy as np
import pandas as pd

DEFAULT_ID_COLS = ["Employee_ID", "Supervisor_ID"]
DEFAULT_ID_SUFFIX = "_mask"
DEFAULT_SENSITIVE_COLS = ["First_Name", "Last_Name", "Email", "Phone", "SSN_Last4", "DOB"]


def _code(value: str, salt: str, digits: int = 4) -> str:
    digest = hmac.new(
        salt.encode("utf-8"),
        value.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    num = int(digest[:12], 16) % (10 ** digits)
    return f"{num:0{digits}d}"


def _add_mask_suffix(value: object, suffix: str = DEFAULT_ID_SUFFIX) -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    clean_suffix = (suffix or DEFAULT_ID_SUFFIX).strip()
    return raw if raw.endswith(clean_suffix) else f"{raw}{clean_suffix}"


def _mask_sensitive(value: object, col: str, salt: str, mode: str = "alias") -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    tag = _code(f"{col}:{raw}", salt, digits=4)

    if mode == "redact":
        return "PROTECTED"
    if col == "First_Name":
        return f"Member_{tag}"
    if col == "Last_Name":
        return f"Family_{tag}"
    if col == "Email":
        return f"user_{tag}@protected.local"
    if col == "Phone":
        return f"(702) 555-{tag}"
    if col == "SSN_Last4":
        return f"***-{tag}"
    if col == "DOB":
        return f"XXXX-XX-{tag[:2]}"
    return f"PROT_{tag}"


def build_id_plus_mask_pair(
    df: pd.DataFrame,
    id_cols: List[str] | None = None,
    id_suffix: str = DEFAULT_ID_SUFFIX,
    sensitive_cols: List[str] | None = None,
    salt: str = "MAREC-ID-MASK-2026",
    sensitive_mode: str = "alias",
) -> Dict[str, pd.DataFrame]:
    raw = df.reset_index(drop=True).copy()
    if "Record_UID" not in raw.columns:
        raw.insert(0, "Record_UID", [f"REC_{i + 1:05d}" for i in range(len(raw))])

    target_ids = [c for c in (id_cols or DEFAULT_ID_COLS) if c in raw.columns]
    target_sens = [c for c in (sensitive_cols or DEFAULT_SENSITIVE_COLS) if c in raw.columns]

    masked = raw.copy()
    for col in target_ids:
        masked[col] = masked[col].apply(lambda v: _add_mask_suffix(v, id_suffix))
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
        if col in target_ids:
            status = f"SAME_ID_PLUS({id_suffix})"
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

    return {
        "raw_ui": raw_ui,
        "masked": masked,
        "proof": pd.DataFrame(proof_rows),
    }
