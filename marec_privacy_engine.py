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


def _is_missing(value: object) -> bool:
    if value is None:
        return True
    try:
        if pd.isna(value):
            return True
    except (TypeError, ValueError):
        pass
    return str(value).strip() in {"", "None", "nan", "<NA>", "NaT"}


def _clean_text(value: object) -> object:
    return np.nan if _is_missing(value) else str(value).strip()


def _mask_sensitive(value: object, col: str, salt: str, mode: str = "mask") -> object:
    if _is_missing(value):
        return np.nan
    raw = str(value).strip()
    if mode == "suppress":
        return "SUPPRESSED"
    if mode == "redact":
        return "REDACTED"
    return f"MASK_{_hmac_code(raw, f'PII:{col}', salt, length=12)}"


def _entity_token(value: object, prefix: str, salt: str) -> object:
    if _is_missing(value):
        return np.nan
    return f"{prefix}_{_hmac_code(str(value).strip(), f'REL:{prefix}', salt, length=10)}"


def build_relational_masked_pair(
    df: pd.DataFrame,
    salt: str | None = None,
    id_cols: List[str] | None = None,
    sensitive_cols: List[str] | None = None,
    mask_mode: str = "mask",
    id_flow_mode: str = "same",
    id_suffix: str = "Mask",
) -> Dict[str, object]:
    effective_salt = resolve_salt(salt)
    raw = df.reset_index(drop=True).copy()

    if "Record_UID" not in raw.columns:
        raw.insert(0, "Record_UID", [f"REC_{i + 1:05d}" for i in range(len(raw))])

    for col in raw.columns:
        if raw[col].dtype == object or str(raw[col].dtype) == "string":
            raw[col] = raw[col].apply(_clean_text)

    target_ids = [c for c in (id_cols or DEFAULT_ID_COLS) if c in raw.columns]
    target_sensitive = [
        c for c in (sensitive_cols or DEFAULT_SENSITIVE_COLS)
        if c in raw.columns and c not in target_ids
    ]

    has_emp = "Employee_ID" in raw.columns
    has_sup = "Supervisor_ID" in raw.columns

    token_codes: List[str] = []
    entity_tokens: List[object] = []
    supervisor_tokens: List[object] = []

    for i in range(len(raw)):
        parts = [str(i)]
        for c in target_ids:
            v = raw.iat[i, raw.columns.get_loc(c)]
            parts.append("" if _is_missing(v) else str(v))
        token_codes.append(f"TK_{i + 1:06d}_{_hmac_code('|'.join(parts), 'ROW_TOKEN', effective_salt, length=10)}")

        if has_emp:
            ev = raw.iat[i, raw.columns.get_loc("Employee_ID")]
            entity_tokens.append(_entity_token(ev, "EMP", effective_salt))
        if has_sup:
            sv = raw.iat[i, raw.columns.get_loc("Supervisor_ID")]
            supervisor_tokens.append(_entity_token(sv, "SUP", effective_salt))

    cleaned_raw = raw.copy()
    cleaned_raw.insert(1, "Token_Code", token_codes)
    if has_emp:
        cleaned_raw.insert(2, "Entity_Token", entity_tokens)
    if has_sup:
        insert_at = 3 if has_emp else 2
        cleaned_raw.insert(insert_at, "Supervisor_Token", supervisor_tokens)

    masked = cleaned_raw.copy()
    clean_suffix = (id_suffix or "Mask").strip()

    if id_flow_mode == "suffix" and has_emp:
        def _apply_suffix(val: object) -> object:
            if _is_missing(val):
                return np.nan
            s = str(val).strip()
            base = s[: -len(clean_suffix)] if clean_suffix and s.lower().endswith(clean_suffix.lower()) else s
            return f"{base}{clean_suffix}"
        masked["Employee_ID"] = masked["Employee_ID"].apply(_apply_suffix)

    for col in target_sensitive:
        masked[col] = masked[col].apply(lambda v: _mask_sensitive(v, col, effective_salt, mode=mask_mode))

    raw_ui = cleaned_raw.copy()
    for col in target_sensitive:
        raw_ui[col] = np.where(raw_ui[col].isna(), np.nan, "[PROTECTED]")

    bridge = pd.DataFrame({
        "Token_Code": token_codes,
        "Record_UID": raw["Record_UID"],
        "Entity_Token": entity_tokens if has_emp else np.nan,
        "Supervisor_Token": supervisor_tokens if has_sup else np.nan,
        "Raw_Employee_ID": raw["Employee_ID"] if has_emp else np.nan,
        "Masked_Employee_ID": masked["Employee_ID"] if has_emp else np.nan,
    })

    relationships = pd.DataFrame([
        {
            "Fact_Or_View": "Cleaned_Raw <-> Masked_Data",
            "Join_Key": "Token_Code",
            "Cardinality": "1 : 1",
            "Cross_Filter": "Single (Audit Parity)",
            "Purpose": "Row-level reconciliation across sorting and filtering",
        },
        {
            "Fact_Or_View": "Masked_Data <-> Dim_Employee_Bridge",
            "Join_Key": "Entity_Token",
            "Cardinality": "Many : 1",
            "Cross_Filter": "Single",
            "Purpose": "Relate HRIS, payroll, attendance, and scheduling tables",
        },
        {
            "Fact_Or_View": "Masked_Data <-> Self_Hierarchy",
            "Join_Key": "Supervisor_Token -> Entity_Token",
            "Cardinality": "Many : 1",
            "Cross_Filter": "Single",
            "Purpose": "Org-chart and span-of-control rollups without exposing PII",
        },
    ])

    proof_rows = []
    for col in cleaned_raw.columns:
        r_s = cleaned_raw[col]
        m_s = masked[col]
        exact_pct = round(
            float((r_s.astype("string").fillna("<NA>") == m_s.astype("string").fillna("<NA>")).mean() * 100),
            1,
        )
        null_parity = bool((r_s.isna() == m_s.isna()).all())
        if col in {"Token_Code", "Entity_Token", "Supervisor_Token"}:
            status = "RELATIONAL_TOKEN_KEY"
        elif col in target_ids:
            status = "SAME_ID_PARITY" if id_flow_mode == "same" else f"FLOW_ID_{clean_suffix}"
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
        "bridge": bridge,
        "relationships": relationships,
        "proof": pd.DataFrame(proof_rows),
        "id_cols": target_ids,
        "sensitive_cols": target_sensitive,
    }
