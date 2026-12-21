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


def _organize_columns(
    df: pd.DataFrame,
    id_cols: List[str],
    sensitive_cols: List[str],
    sort_operational: bool = True,
) -> pd.DataFrame:
    key_order = [c for c in ["Record_UID", "Token_Code", "Entity_Token", "Supervisor_Token"] if c in df.columns]
    ids_ordered = [c for c in id_cols if c in df.columns and c not in key_order]
    sens_ordered = [c for c in sensitive_cols if c in df.columns and c not in key_order and c not in ids_ordered]
    used = set(key_order) | set(ids_ordered) | set(sens_ordered)
    operational = [c for c in df.columns if c not in used]
    if sort_operational:
        operational = sorted(operational, key=str.lower)
    return df[key_order + ids_ordered + operational + sens_ordered].copy()


def build_organized_token_pair(
    df: pd.DataFrame,
    salt: str | None = None,
    id_cols: List[str] | None = None,
    sensitive_cols: List[str] | None = None,
    mask_mode: str = "mask",
    organize_columns: bool = True,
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
            entity_tokens.append(_entity_token(raw.iat[i, raw.columns.get_loc("Employee_ID")], "EMP", effective_salt))
        if has_sup:
            supervisor_tokens.append(_entity_token(raw.iat[i, raw.columns.get_loc("Supervisor_ID")], "SUP", effective_salt))

    cleaned_raw = raw.copy()
    cleaned_raw.insert(1, "Token_Code", token_codes)
    if has_emp:
        cleaned_raw.insert(2, "Entity_Token", entity_tokens)
    if has_sup:
        insert_at = 3 if has_emp else 2
        cleaned_raw.insert(insert_at, "Supervisor_Token", supervisor_tokens)

    # Identical IDs + shared Token_Code across both sheets; mask all sensitive fields
    cleaned_masked = cleaned_raw.copy()
    for col in target_sensitive:
        cleaned_masked[col] = cleaned_masked[col].apply(
            lambda v: _mask_sensitive(v, col, effective_salt, mode=mask_mode)
        )

    raw_ui = cleaned_raw.copy()
    for col in target_sensitive:
        col_obj = raw_ui[col].astype(object)
        raw_ui[col] = col_obj.where(raw_ui[col].isna(), "[PROTECTED]")

    if organize_columns:
        cleaned_raw = _organize_columns(cleaned_raw, target_ids, target_sensitive, sort_operational=True)
        raw_ui = _organize_columns(raw_ui, target_ids, target_sensitive, sort_operational=True)
        cleaned_masked = _organize_columns(cleaned_masked, target_ids, target_sensitive, sort_operational=True)

    bridge = pd.DataFrame({
        "Token_Code": token_codes,
        "Record_UID": raw["Record_UID"],
        "Entity_Token": entity_tokens if has_emp else np.nan,
        "Supervisor_Token": supervisor_tokens if has_sup else np.nan,
        "Employee_ID": raw["Employee_ID"] if has_emp else np.nan,
    })

    relationships = pd.DataFrame([
        {
            "Fact_Or_View": "Cleaned_Raw <-> Cleaned_Masked",
            "Join_Key": "Token_Code",
            "Cardinality": "1 : 1",
            "Cross_Filter": "Single (Audit Parity)",
            "Purpose": "Exact row matching across any sort or filter",
        },
        {
            "Fact_Or_View": "Cleaned_Masked <-> Dim_Employee_Bridge",
            "Join_Key": "Entity_Token",
            "Cardinality": "Many : 1",
            "Cross_Filter": "Single",
            "Purpose": "Relate HRIS, payroll, attendance, and scheduling tables",
        },
        {
            "Fact_Or_View": "Cleaned_Masked <-> Self_Hierarchy",
            "Join_Key": "Supervisor_Token -> Entity_Token",
            "Cardinality": "Many : 1",
            "Cross_Filter": "Single",
            "Purpose": "Org-hierarchy rollups without exposing PII",
        },
    ])

    proof_rows = []
    for col in cleaned_raw.columns:
        r_s = cleaned_raw[col]
        m_s = cleaned_masked[col]
        exact_pct = round(
            float((r_s.astype("string").fillna("<NA>") == m_s.astype("string").fillna("<NA>")).mean() * 100),
            1,
        )
        null_parity = bool((r_s.isna() == m_s.isna()).all())
        if col == "Token_Code":
            status = "SHARED_TOKEN_CODE"
        elif col in {"Entity_Token", "Supervisor_Token"}:
            status = "RELATIONAL_TOKEN_KEY"
        elif col in target_ids:
            status = "SAME_ID_PARITY"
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
        "cleaned_masked": cleaned_masked,
        "bridge": bridge,
        "relationships": relationships,
        "proof": pd.DataFrame(proof_rows),
        "id_cols": target_ids,
        "sensitive_cols": target_sensitive,
    }

