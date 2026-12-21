from __future__ import annotations

import hashlib
import hmac
from typing import Dict, List
import numpy as np
import pandas as pd

DEFAULT_PROTECTED_COLS = [
    "First_Name",
    "Last_Name",
    "Email",
    "Phone",
    "SSN_Last4",
    "DOB",
]


def _tag(value: str, salt: str, digits: int = 4) -> str:
    digest = hmac.new(
        salt.encode("utf-8"),
        value.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    num = int(digest[:12], 16) % (10 ** digits)
    return f"{num:0{digits}d}"


def _mask_sensitive(value: object, col: str, salt: str, mode: str = "alias") -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    tag = _tag(f"{col}:{raw}", salt, digits=4)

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


def build_near_identical_masked_pair(
    df: pd.DataFrame,
    salt: str = "MAREC-PARITY-2026",
    protected_cols: List[str] | None = None,
    mask_mode: str = "alias",
) -> Dict[str, pd.DataFrame]:
    raw = df.reset_index(drop=True).copy()
    if "Record_UID" not in raw.columns:
        raw.insert(0, "Record_UID", [f"REC_{i + 1:05d}" for i in range(len(raw))])

    target_cols = [c for c in (protected_cols or DEFAULT_PROTECTED_COLS) if c in raw.columns]

    # Keep schema, row order, IDs, numbers, and dimensions identical; protect target PII in masked
    masked = raw.copy()
    for col in target_cols:
        masked[col] = masked[col].apply(lambda v: _mask_sensitive(v, col, salt, mode=mask_mode))

    raw_ui = raw.copy()
    for col in target_cols:
        raw_ui[col] = np.where(raw_ui[col].isna(), np.nan, "[PROTECTED]")

    proof_rows = []
    for col in raw.columns:
        r_s, m_s = raw[col], masked[col]
        exact_pct = round(
            float((r_s.astype("string").fillna("<NA>") == m_s.astype("string").fillna("<NA>")).mean() * 100),
            1,
        )
        null_parity = bool((r_s.isna() == m_s.isna()).all())
        proof_rows.append({
            "Column": col,
            "State": "PROTECTED_IN_MASK" if col in target_cols else "IDENTICAL_PARITY",
            "Exact_Match_Pct": exact_pct,
            "Null_Parity": null_parity,
        })

    proof_df = pd.DataFrame(proof_rows)
    return {
        "raw_ui": raw_ui,
        "masked": masked,
        "proof": proof_df,
    }
