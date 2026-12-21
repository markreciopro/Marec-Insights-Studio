from __future__ import annotations

import hashlib
import hmac
import re
from typing import Dict, List
import numpy as np
import pandas as pd

DEFAULT_LIGHT_MASK_COLS = [
    "First_Name",
    "Last_Name",
    "Email",
    "Phone",
    "SSN_Last4",
    "DOB",
]

KEEP_SIMILAR_COLS = [
    "Record_UID",
    "Employee_ID",
    "Supervisor_ID",
    "Property",
    "Department",
    "Employment_Status",
    "Pay_Type",
    "FTE_Status",
    "Pay_Rate",
    "Hire_Date",
    "Union_Member",
]


def _short_tag(value: str, salt: str) -> str:
    digest = hmac.new(
        salt.encode("utf-8"),
        value.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:4].upper()
    return digest


def _preserve_id(value: object, salt: str, include_tag: bool = False) -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    digits = "".join(re.findall(r"\d+", raw))
    base = f"ID_{digits}" if digits else f"ID_{_short_tag(raw, salt)}"
    return f"{base}_{_short_tag(raw, salt)}" if include_tag else base


def _mask_name_or_pii(value: object, col: str, salt: str, style: str = "alias") -> object:
    if pd.isna(value) or str(value).strip() in {"", "None", "nan", "<NA>"}:
        return np.nan
    raw = str(value).strip()
    tag = _short_tag(f"{col}:{raw}", salt)

    if style == "redact":
        return "REDACTED"
    if col == "SSN_Last4":
        digits = "".join(re.findall(r"\d+", raw))[-4:]
        return f"***-{digits}" if digits else "***-XXXX"
    if col == "DOB":
        year = raw[:4] if len(raw) >= 4 and raw[:4].isdigit() else "XXXX"
        return f"{year}-XX-XX"
    if col == "Email":
        return f"user_{tag.lower()}@example.invalid"
    if col == "Phone":
        return f"(702) 555-{tag}"
    if col == "First_Name":
        return f"First_{tag}"
    if col == "Last_Name":
        return f"Last_{tag}"
    return f"MASK_{tag}"


def light_mask_dataset(
    df: pd.DataFrame,
    salt: str = "MAREC-LIGHT-2026",
    mask_cols: List[str] | None = None,
    keep_id_digits: bool = True,
    add_salt_suffix: bool = False,
    pii_style: str = "alias",
) -> Dict[str, pd.DataFrame]:
    raw = df.reset_index(drop=True).copy()
    if "Record_UID" not in raw.columns:
        raw.insert(0, "Record_UID", [f"REC_{i + 1:05d}" for i in range(len(raw))])

    target_cols = [c for c in (mask_cols or DEFAULT_LIGHT_MASK_COLS) if c in raw.columns]
    masked = raw.copy()

    if "Employee_ID" in masked.columns and "Employee_ID" not in target_cols:
        if keep_id_digits:
            masked["Employee_ID"] = masked["Employee_ID"].apply(
                lambda v: _preserve_id(v, salt, include_tag=add_salt_suffix)
            )

    for col in target_cols:
        masked[col] = masked[col].apply(lambda v: _mask_name_or_pii(v, col, salt, style=pii_style))

    raw_ui = raw.copy()
    for col in target_cols:
        raw_ui[col] = np.where(raw_ui[col].isna(), np.nan, "[MASKED]")

    proof_rows = []
    for col in raw.columns:
        r_s, m_s = raw[col], masked[col]
        exact_pct = round(float((r_s.astype("string").fillna("<NA>") == m_s.astype("string").fillna("<NA>")).mean() * 100), 1)
        null_parity = bool((r_s.isna() == m_s.isna()).all())
        role = "MASKED_PII" if col in target_cols else ("LIGHT_ID" if col == "Employee_ID" and keep_id_digits else "KEPT_SIMILAR")
        proof_rows.append({
            "Column": col,
            "Role": role,
            "Exact_Match_Pct": exact_pct,
            "Null_Parity": null_parity,
        })

    return {
        "raw_ui": raw_ui,
        "masked": masked,
        "proof": pd.DataFrame(proof_rows),
    }
