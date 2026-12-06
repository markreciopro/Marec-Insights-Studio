from __future__ import annotations

import hashlib
import hmac
import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd


PII_PATTERNS: Dict[str, re.Pattern[str]] = {
    "email": re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"),
    "phone": re.compile(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
}

PII_HEADER_HINTS: Dict[str, Tuple[str, ...]] = {
    "name": ("name", "full_name", "first_name", "last_name", "employee_name", "guest_name"),
    "email": ("email", "e_mail", "mail"),
    "phone": ("phone", "mobile", "cell", "telephone", "contact_number"),
    "ssn": ("ssn", "social_security", "tin", "ein"),
    "address": ("address", "street", "zip", "postal", "city"),
    "id": ("employee_id", "emp_id", "user_id", "customer_id", "guest_id", "mrn"),
}


@dataclass
class MaskingReport:
    rows_in: int
    rows_out: int
    duplicates_removed: int
    pii_columns_processed: List[str] = field(default_factory=list)
    numeric_noisy_columns: List[str] = field(default_factory=list)


def detect_candidate_pii_columns(df: pd.DataFrame) -> List[str]:
    """Heuristically flag columns likely to contain PII or direct identifiers."""
    candidates: List[str] = []
    for col in df.columns:
        col_lower = str(col).strip().lower()
        if any(hint in col_lower for hints in PII_HEADER_HINTS.values() for hint in hints):
            candidates.append(col)
            continue

        series = df[col].dropna().astype(str).head(100)
        if series.empty:
            continue

        match_rate = 0.0
        for pattern in PII_PATTERNS.values():
            rate = series.str.contains(pattern, regex=True).mean()
            if rate > match_rate:
                match_rate = float(rate)

        if match_rate >= 0.25:
            candidates.append(col)

    return candidates


def clean_dataframe(
    df: pd.DataFrame,
    trim_strings: bool = True,
    standardize_nulls: bool = True,
    drop_exact_duplicates: bool = True,
) -> Tuple[pd.DataFrame, int]:
    """Clean whitespace, normalize missing tokens, and optionally deduplicate rows."""
    cleaned = df.copy()
    cleaned.columns = [str(c).strip() for c in cleaned.columns]
    initial_rows = len(cleaned)

    if standardize_nulls:
        null_tokens = ["", "NA", "N/A", "na", "n/a", "NULL", "null", "None", "none", "-"]
        cleaned = cleaned.replace(null_tokens, np.nan)

    if trim_strings:
        obj_cols = cleaned.select_dtypes(include=["object", "string"]).columns
        for col in obj_cols:
            cleaned[col] = cleaned[col].apply(
                lambda v: re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else v
            )

    if drop_exact_duplicates:
        cleaned = cleaned.drop_duplicates().reset_index(drop=True)

    duplicates_removed = max(0, initial_rows - len(cleaned))
    return cleaned, duplicates_removed


def _pseudonym_token(value: str, salt: str, prefix: str = "ID") -> str:
    digest = hmac.new(salt.encode("utf-8"), value.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{prefix}_{digest[:12].upper()}"


def _mask_value(value: str, mode: str, salt: str, prefix: str) -> str:
    if mode == "Pseudonymize (HMAC Token)":
        return _pseudonym_token(value, salt=salt, prefix=prefix)
    if mode == "Partial Mask":
        if "@" in value:
            local, _, domain = value.partition("@")
            masked_local = f"{local[:1]}***" if local else "***"
            return f"{masked_local}@{domain}"
        if len(value) <= 4:
            return "*" * len(value)
        return f"{value[:2]}{'*' * (len(value) - 4)}{value[-2:]}"
    return "[REDACTED]"


def pseudonymize_dataframe(
    df: pd.DataFrame,
    pii_columns: Iterable[str],
    mode: str = "Pseudonymize (HMAC Token)",
    salt: str = "marec-default-session-salt",
    prefix: str = "MRC",
) -> Tuple[pd.DataFrame, pd.DataFrame, List[str]]:
    """Transform selected PII columns and return a crosswalk for local re-identification."""
    out = df.copy()
    crosswalk_rows: List[Dict[str, str]] = []
    processed_cols: List[str] = []
    safe_salt = salt if salt else "marec-default-session-salt"
    safe_prefix = prefix.strip() if prefix and prefix.strip() else "MRC"

    for col in pii_columns:
        if col not in out.columns:
            continue
        processed_cols.append(col)
        col_slug = re.sub(r"[^A-Za-z0-9]", "", str(col)).upper()[:6] or "COL"
        col_prefix = f"{safe_prefix}_{col_slug}"

        def _transform_cell(val: object) -> object:
            if pd.isna(val):
                return val
            raw_str = str(val).strip()
            if not raw_str:
                return val
            token = _mask_value(raw_str, mode=mode, salt=safe_salt, prefix=col_prefix)
            if mode == "Pseudonymize (HMAC Token)":
                crosswalk_rows.append(
                    {
                        "column_name": str(col),
                        "token": token,
                        "original_value": raw_str,
                    }
                )
            return token

        out[col] = out[col].apply(_transform_cell)

    crosswalk_df = (
        pd.DataFrame(crosswalk_rows).drop_duplicates().reset_index(drop=True)
        if crosswalk_rows
        else pd.DataFrame(columns=["column_name", "token", "original_value"])
    )
    return out, crosswalk_df, processed_cols


def reidentify_dataframe(df: pd.DataFrame, crosswalk_df: pd.DataFrame) -> pd.DataFrame:
    """Restore original values using a provided crosswalk table."""
    restored = df.copy()
    if crosswalk_df is None or crosswalk_df.empty:
        return restored
    required_cols = {"column_name", "token", "original_value"}
    if not required_cols.issubset(set(crosswalk_df.columns)):
        return restored

    lookup: Dict[Tuple[str, str], str] = {
        (str(r["column_name"]), str(r["token"])): str(r["original_value"])
        for _, r in crosswalk_df.iterrows()
    }

    for col in restored.columns:
        col_matches = {tok: orig for (c, tok), orig in lookup.items() if c == str(col)}
        if col_matches:
            restored[col] = restored[col].apply(
                lambda v: col_matches.get(str(v), v) if pd.notna(v) else v
            )

    return restored


def apply_laplace_noise(
    df: pd.DataFrame,
    numeric_columns: Iterable[str],
    epsilon: float = 1.0,
    sensitivity: float = 1.0,
    seed: Optional[int] = 42,
) -> Tuple[pd.DataFrame, List[str]]:
    """Add zero-mean Laplace noise to selected numeric columns."""
    noisy = df.copy()
    rng = np.random.default_rng(seed)
    scale = sensitivity / max(epsilon, 1e-6)
    applied: List[str] = []

    for col in numeric_columns:
        if col not in noisy.columns or not pd.api.types.is_numeric_dtype(noisy[col]):
            continue
        mask = noisy[col].notna()
        count = int(mask.sum())
        if count == 0:
            continue
        noise = rng.laplace(loc=0.0, scale=scale, size=count)
        noisy.loc[mask, col] = noisy.loc[mask, col].astype(float) + noise
        applied.append(col)

    return noisy, applied