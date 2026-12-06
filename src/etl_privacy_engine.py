from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

try:
    from pypdf import PdfReader
except Exception:
    PdfReader = None


PII_PATTERNS: Dict[str, re.Pattern[str]] = {
    "email": re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"),
    "phone": re.compile(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
}

PII_HINTS: Tuple[str, ...] = (
    "name",
    "full_name",
    "first_name",
    "last_name",
    "employee_name",
    "guest_name",
    "email",
    "mail",
    "phone",
    "mobile",
    "ssn",
    "address",
    "employee_id",
    "emp_id",
    "customer_id",
    "guest_id",
)


@dataclass
class HealthScorecard:
    completeness_pct: float
    missing_values: int
    duplicate_rows: int
    pii_risk_columns: int
    pii_column_names: List[str] = field(default_factory=list)


def _sample_revenue_management() -> pd.DataFrame:
    rng = np.random.default_rng(2026)
    dates = pd.date_range("2026-01-01", periods=60, freq="D").strftime("%Y-%m-%d")
    revpar = np.round(rng.uniform(120.0, 440.0, size=60), 2)
    adr = np.round(revpar * rng.uniform(1.45, 1.85, size=60), 2)
    trevpar = np.round(revpar * rng.uniform(1.55, 2.20, size=60), 2)
    notes = [
        "Peak convention weekend; strong banquet upsell | Status: Verified",
        "Midweek leisure pace; housekeeping overtime flagged | Status: Review",
        "Group block pickup steady; ADR holds above forecast | Status: Verified",
        "Unstructured shift note: banquet labor variance observed | Status: Action",
    ]
    df = pd.DataFrame(
        {
            "date": dates,
            "revpar": revpar,
            "adr": adr,
            "trevpar": trevpar,
            "segment": rng.choice(["Transient", "Corporate", "Group_Convention", "Leisure"], size=60),
            "operational_notes": [notes[i % len(notes)] for i in range(60)],
        }
    )
    return pd.concat([df, df.iloc[[0, 1]]], ignore_index=True)


def _sample_workforce_labor() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "employee_id": ["E-101", "E-102", "E-103", "E-104", "E-105", "E-106"],
            "full_name": ["Elena Morales", "Marcus Vance", "Priya Nair", "Devon Brooks", "Hannah Kim", "Carlos Mendez"],
            "department": ["Banquets", "Housekeeping", "Front Desk", "Banquets", "Culinary", "Housekeeping"],
            "overtime_hours": [6.5, 11.0, 2.0, 8.5, 4.0, 9.5],
            "labor_cost": [159.25, 231.0, 45.5, 212.5, 106.0, 204.25],
        }
    )


def load_sources_from_upload(uploaded_files: List[object]) -> Tuple[Dict[str, pd.DataFrame], str]:
    """Parse uploaded .xlsx/.xls, .csv, or .pdf files into named tables."""
    sources: Dict[str, pd.DataFrame] = {}
    status_messages: List[str] = []

    if not uploaded_files:
        sources["Revenue_Management"] = _sample_revenue_management()
        sources["Workforce_Labor"] = _sample_workforce_labor()
        return sources, "Loaded built-in multi-tab sample workbook: 2 tabs ready (Revenue_Management, Workforce_Labor)."

    for f in uploaded_files:
        fname = str(getattr(f, "name", "uploaded_file"))
        lower = fname.lower()
        data_bytes = f.getvalue() if hasattr(f, "getvalue") else f.read()

        if lower.endswith((".xlsx", ".xls")):
            excel_dict = pd.read_excel(io.BytesIO(data_bytes), sheet_name=None)
            for sheet_name, sheet_df in excel_dict.items():
                clean_key = re.sub(r"[^A-Za-z0-9_]+", "_", str(sheet_name)).strip("_") or "Sheet"
                if len(uploaded_files) > 1:
                    base_prefix = re.sub(r"[^A-Za-z0-9_]+", "_", fname.rsplit(".", 1)[0]).strip("_")
                    clean_key = f"{base_prefix}_{clean_key}"
                sources[clean_key] = sheet_df
            status_messages.append(f"Successfully loaded Excel workbook '{fname}': {len(excel_dict)} individual tab(s) detected.")

        elif lower.endswith(".csv"):
            key = re.sub(r"[^A-Za-z0-9_]+", "_", fname.rsplit(".", 1)[0]).strip("_") or "CSV_Source"
            sources[key] = pd.read_csv(io.BytesIO(data_bytes))
            status_messages.append(f"Successfully loaded CSV '{fname}'.")

        elif lower.endswith(".pdf"):
            key = re.sub(r"[^A-Za-z0-9_]+", "_", fname.rsplit(".", 1)[0]).strip("_") or "PDF_Source"
            lines: List[str] = []
            if PdfReader is not None:
                reader = PdfReader(io.BytesIO(data_bytes))
                for idx, page in enumerate(reader.pages, start=1):
                    txt = page.extract_text() or ""
                    for ln in txt.splitlines():
                        ln_s = ln.strip()
                        if ln_s:
                            lines.append(ln_s)
                if not lines:
                    lines = [f"PDF parsed ({len(reader.pages)} pages), no selectable text layers found."]
            else:
                lines = ["pypdf not installed in environment; add pypdf to requirements.txt for full PDF text extraction."]

            rows = []
            for i, line in enumerate(lines[:500], start=1):
                nums = re.findall(r"[-+]?\d[\d,]*\.?\d*", line)
                first_num: Optional[float] = None
                if nums:
                    try:
                        first_num = float(nums[0].replace(",", ""))
                    except ValueError:
                        first_num = None
                rows.append({"line_no": i, "extracted_text": line, "extracted_value": first_num})
            sources[key] = pd.DataFrame(rows)
            status_messages.append(f"Successfully parsed PDF '{fname}' into {len(rows)} structured text row(s).")

    return sources, " | ".join(status_messages)


def parse_unstructured_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Extract key-value pairs or numeric signals from freeform text columns."""
    out = df.copy()
    obj_cols = list(out.select_dtypes(include=["object", "string"]).columns)
    for col in obj_cols:
        sample = out[col].dropna().astype(str).head(40)
        if sample.empty:
            continue
        avg_len = float(sample.str.len().mean())
        has_delim = float(sample.str.contains(r"[:|;]", regex=True).mean())
        if avg_len >= 24 or has_delim >= 0.4:
            out[f"{col}_char_len"] = out[col].fillna("").astype(str).str.len()
            out[f"{col}_has_alert"] = (
                out[col]
                .fillna("")
                .astype(str)
                .str.contains(r"flag|alert|warn|error|action|overtime|leak", case=False, regex=True)
            )
    return out


def detect_pii_columns(df: pd.DataFrame) -> List[str]:
    flagged: List[str] = []
    for col in df.columns:
        c_low = str(col).strip().lower()
        if any(h in c_low for h in PII_HINTS):
            flagged.append(col)
            continue
        s = df[col].dropna().astype(str).head(100)
        if s.empty:
            continue
        for pat in PII_PATTERNS.values():
            if float(s.str.contains(pat, regex=True).mean()) >= 0.25:
                flagged.append(col)
                break
    return flagged


def clean_and_score_table(
    df: pd.DataFrame,
    parse_text: bool = True,
) -> Tuple[pd.DataFrame, HealthScorecard]:
    working = df.copy()
    working.columns = [str(c).strip() for c in working.columns]

    total_cells = max(working.shape[0] * working.shape[1], 1)
    missing_before = int(working.isna().sum().sum())
    dups_before = int(working.duplicated().sum())

    null_tokens = ["", "NA", "N/A", "na", "n/a", "NULL", "null", "None", "none", "-"]
    working = working.replace(null_tokens, np.nan)

    for col in working.select_dtypes(include=["object", "string"]).columns:
        working[col] = working[col].apply(
            lambda v: re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else v
        )

    if parse_text:
        working = parse_unstructured_columns(working)

    cleaned = working.drop_duplicates().reset_index(drop=True)
    missing_after = int(cleaned.isna().sum().sum())
    pii_cols = detect_pii_columns(cleaned)
    completeness = round(max(0.0, (1.0 - (missing_before / total_cells)) * 100.0), 1)

    scorecard = HealthScorecard(
        completeness_pct=completeness,
        missing_values=missing_after,
        duplicate_rows=dups_before,
        pii_risk_columns=len(pii_cols),
        pii_column_names=pii_cols,
    )
    return cleaned, scorecard


def build_sanitized_fake_data(
    cleaned_df: pd.DataFrame,
    noise_pct: float,
    pii_cols: List[str],
    seed: int = 42,
) -> pd.DataFrame:
    """Create sanitized dataset with masked PII and differential privacy percentage noise."""
    sanitized = cleaned_df.copy()
    rng = np.random.default_rng(seed)
    noise_frac = max(0.0, float(noise_pct)) / 100.0

    for col in pii_cols:
        if col in sanitized.columns:
            sanitized[col] = [
                f"ANON_{i + 1:04d}" if pd.notna(v) else np.nan
                for i, v in enumerate(sanitized[col])
            ]

    if noise_frac > 0:
        for col in sanitized.select_dtypes(include=["number"]).columns:
            col_std = float(sanitized[col].dropna().std(ddof=1)) if sanitized[col].dropna().shape[0] > 1 else 0.0
            col_mean = float(sanitized[col].dropna().mean()) if not sanitized[col].dropna().empty else 1.0
            scale = max(abs(col_mean) * noise_frac, col_std * noise_frac, 1e-6)
            mask = sanitized[col].notna()
            cnt = int(mask.sum())
            if cnt > 0:
                lap_noise = rng.laplace(loc=0.0, scale=scale, size=cnt)
                vals = sanitized.loc[mask, col].astype(float) + lap_noise
                if pd.api.types.is_integer_dtype(cleaned_df[col]):
                    sanitized.loc[mask, col] = np.rint(vals).astype(int)
                else:
                    sanitized.loc[mask, col] = np.round(vals, 2)

    return sanitized