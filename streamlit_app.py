from __future__ import annotations

import hashlib
import io
import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

try:
    from pypdf import PdfReader
except Exception:
    PdfReader = None


st.set_page_config(
    page_title="MAREC Insights — Enterprise ETL, PDF & Decision Studio",
    page_icon="🛡️",
    layout="wide",
)

st.markdown(
    """
    <style>
    .marec-banner {
        background: linear-gradient(135deg, #09152E 0%, #0F2347 100%);
        border: 1px solid #1E3A6E;
        border-radius: 12px;
        padding: 1.1rem 1.4rem;
        margin-bottom: 1rem;
    }
    .marec-kicker {
        color: #22D3EE;
        font-family: monospace;
        font-size: 0.85rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        margin-bottom: 0.35rem;
    }
    .marec-sub {
        color: #E2E8F0;
        font-size: 0.98rem;
        line-height: 1.5;
        margin: 0;
    }
    .phase-card {
        background-color: #0D1B38;
        border: 1px solid #1E3A6E;
        border-radius: 10px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.65rem;
    }
    .phase-title {
        color: #F8FAFC;
        font-weight: 700;
        font-size: 1.02rem;
        margin-bottom: 0.45rem;
    }
    .phase-badge {
        display: inline-block;
        background-color: #22D3EE;
        color: #061021;
        font-weight: 800;
        border-radius: 999px;
        padding: 0.08rem 0.55rem;
        margin-right: 0.45rem;
        font-size: 0.85rem;
    }
    .track-line {
        border-left: 3px solid #22D3EE;
        padding-left: 0.65rem;
        margin: 0.25rem 0;
        color: #CBD5E1;
        font-size: 0.88rem;
    }
    .track-label {
        color: #F8FAFC;
        font-weight: 700;
        font-family: monospace;
        display: inline-block;
        min-width: 145px;
    }
    .track-tools {
        color: #67E8F9;
        font-size: 0.84rem;
        margin-top: 0.35rem;
        font-weight: 600;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


ENGAGEMENT_PHASES: List[Dict[str, str]] = [
    {
        "phase_num": "1",
        "title": "Frame the decision",
        "hr_analytics": "Define each metric once.",
        "people_analytics": "Write the questions as testable hypotheses.",
        "consulting": "Agree the decision, owner and success measures.",
        "tools": "Power BI & Tableau (metric definitions & KPI alignment) · Python (schema & hypothesis validation)",
    },
    {
        "phase_num": "2",
        "title": "Baseline and environment",
        "hr_analytics": "Audit the data and set the baseline.",
        "people_analytics": "Segment the workforce to see where patterns differ.",
        "consulting": "Run PESTEL, SWOT and Porter's Five Forces.",
        "tools": "Python (ETL, data health & segment prep) · Tableau & Power BI (baseline & segment visuals)",
    },
    {
        "phase_num": "3",
        "title": "Diagnose",
        "hr_analytics": "Benchmark and trend the core metrics.",
        "people_analytics": "Use hypothesis testing to separate causes from noise.",
        "consulting": "Apply VRIN, the BCG Matrix and Blue Ocean to the options.",
        "tools": "R Programming (hypothesis testing & statistical inference) · Python (BCG/VRIN modeling) · Tableau & Power BI (trend & distribution comparisons)",
    },
    {
        "phase_num": "4",
        "title": "Decide",
        "hr_analytics": "Put a cost and benefit on each option.",
        "people_analytics": "Model scenarios and risk, with fairness checks.",
        "consulting": "Rank options with RICE and write the plan.",
        "tools": "Python (RICE scoring, scenario & fairness modeling) · R Programming (risk & parity checks) · Power BI & Tableau (decision scenario views)",
    },
    {
        "phase_num": "5",
        "title": "Act and monitor",
        "hr_analytics": "Deliver a scorecard and dashboard.",
        "people_analytics": "Monitor accuracy and drift, with human approval.",
        "consulting": "Support change management and review results.",
        "tools": "Power BI & Tableau (executive scorecards & dashboards) · Python (automated drift checks) · R Programming (periodic statistical drift audits)",
    },
]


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


def load_sources_from_upload(uploaded_files: Optional[List[object]]) -> Tuple[Dict[str, pd.DataFrame], str]:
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
                for page in reader.pages:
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
    out = df.copy()
    for col in list(out.select_dtypes(include=["object", "string"]).columns):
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


def clean_and_score_table(df: pd.DataFrame, parse_text: bool = True) -> Tuple[pd.DataFrame, HealthScorecard]:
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
            s_clean = sanitized[col].dropna()
            col_std = float(s_clean.std(ddof=1)) if s_clean.shape[0] > 1 else 0.0
            col_mean = float(s_clean.mean()) if not s_clean.empty else 1.0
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


def _df_to_md(df: pd.DataFrame) -> str:
    if df is None or df.empty:
        return "_No rows available._"
    cols = [str(c) for c in df.columns]
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    body_lines = []
    for _, row in df.iterrows():
        cells = [str(row[c]).replace("|", "\\|").replace("\n", " ") for c in df.columns]
        body_lines.append("| " + " | ".join(cells) + " |")
    return "\n".join([header, sep] + body_lines)


def generate_dev_artifacts(
    table_name: str,
    sql_prefix: str,
    noise_pct: float,
    num_col: Optional[str],
    cat_col: Optional[str],
    columns: List[str],
) -> Dict[str, str]:
    safe_table = f"{sql_prefix}{table_name}" if sql_prefix else table_name
    safe_num = num_col or (columns[0] if columns else "metric_value")
    safe_cat = cat_col or (columns[0] if columns else "segment")
    cols_preview = ", ".join(columns[:8]) if columns else "*"

    ai_prompt = (
        f"Act as an expert Data Analyst & Management Consultant. Analyzing table `{safe_table}` "
        f"(noise level: {noise_pct:.0f}%). Key columns: {cols_preview}. "
        f"Evaluate `{safe_num}` by `{safe_cat}` across HR Analytics, People Analytics, "
        f"and Management Consulting (PESTEL, SWOT, Porter's Five Forces, VRIN, BCG, Blue Ocean, RICE)."
    )

    python_code = f"""import pandas as pd
import numpy as np

real_df = pd.read_csv("{table_name}_cleaned_real.csv")
fake_df = pd.read_csv("{table_name}_sanitized_fake_{int(noise_pct)}pct.csv")

print("Cleaned Real shape:", real_df.shape)
print("Sanitized Fake shape:", fake_df.shape)

if "{safe_cat}" in fake_df.columns and "{safe_num}" in fake_df.columns:
    summary = (
        fake_df.groupby("{safe_cat}", dropna=False)["{safe_num}"]
        .agg(count="count", mean="mean", median="median", total="sum")
        .round(2)
    )
    print(summary)
"""

    r_code = f"""library(dplyr)
library(readr)

real_df <- read_csv("{table_name}_cleaned_real.csv", show_col_types = FALSE)
fake_df <- read_csv("{table_name}_sanitized_fake_{int(noise_pct)}pct.csv", show_col_types = FALSE)

if (all(c("{safe_cat}", "{safe_num}") %in% names(fake_df))) {{
  summary_tbl <- fake_df %>%
    group_by(.data[["{safe_cat}"]]) %>%
    summarise(
      n = n(),
      mean_val = round(mean(.data[["{safe_num}"]], na.rm = TRUE), 2),
      sd_val = round(sd(.data[["{safe_num}"]], na.rm = TRUE), 2),
      total_val = round(sum(.data[["{safe_num}"]], na.rm = TRUE), 2),
      .groups = "drop"
    ) %>%
    arrange(desc(total_val))

  print(summary_tbl)
}}
"""

    pg_ddl = f"""CREATE TABLE IF NOT EXISTS {safe_table} (
    record_id SERIAL PRIMARY KEY,
    "{safe_cat}" VARCHAR(120),
    "{safe_num}" NUMERIC(14, 2),
    privacy_noise_pct NUMERIC(5, 2) DEFAULT {noise_pct:.2f},
    ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_{safe_table}_{safe_cat}
    ON {safe_table} ("{safe_cat}");
"""

    power_bi_dax = f"""// MAREC Insights Power BI Measures for '{safe_table}'
Total {safe_num} = SUM('{safe_table}'[{safe_num}])

Avg {safe_num} = AVERAGE('{safe_table}'[{safe_num}])

{safe_cat} Share % =
DIVIDE(
    SUM('{safe_table}'[{safe_num}]),
    CALCULATE(SUM('{safe_table}'[{safe_num}]), ALL('{safe_table}'[{safe_cat}]))
)
"""

    return {
        "AI Prompt": ai_prompt,
        "Python": python_code,
        "R": r_code,
        "PostgreSQL DDL": pg_ddl,
        "Power BI": power_bi_dax,
    }


def build_five_phase_execution_pack(
    df: pd.DataFrame,
    dataset_label: str,
    table_name: str,
    noise_pct: float,
    num_col: Optional[str],
    cat_col: Optional[str],
    decision_owner: str,
    hypothesis_text: str,
    reach: int,
    impact: float,
    confidence_pct: int,
    effort_weeks: float,
) -> Dict[str, object]:
    metric = num_col or "metric_value"
    segment = cat_col or "segment"
    rice_score = round((reach * impact * (confidence_pct / 100.0)) / max(effort_weeks, 0.25), 1)

    overall_mean = 0.0
    overall_sum = 0.0
    top_seg = "N/A"
    top_mean = 0.0
    low_seg = "N/A"
    low_mean = 0.0
    spread_ratio = 0.0

    bcg_rows: List[Dict[str, object]] = []
    if num_col and num_col in df.columns:
        s_num = pd.to_numeric(df[num_col], errors="coerce").dropna()
        if not s_num.empty:
            overall_mean = round(float(s_num.mean()), 2)
            overall_sum = round(float(s_num.sum()), 2)

    if cat_col and num_col and cat_col in df.columns and num_col in df.columns:
        temp = df[[cat_col, num_col]].copy()
        temp[num_col] = pd.to_numeric(temp[num_col], errors="coerce")
        grp = temp.groupby(cat_col, dropna=False)[num_col].agg(["count", "mean", "sum"]).dropna()
        if not grp.empty:
            grp_sorted = grp.sort_values("mean", ascending=False)
            top_seg = str(grp_sorted.index[0])
            top_mean = round(float(grp_sorted["mean"].iloc[0]), 2)
            low_seg = str(grp_sorted.index[-1])
            low_mean = round(float(grp_sorted["mean"].iloc[-1]), 2)
            spread_ratio = round(top_mean / low_mean, 2) if low_mean > 0 else 0.0

            med_vol = grp["count"].median()
            med_val = grp["mean"].median()
            for seg_name, r in grp_sorted.iterrows():
                hv = r["count"] >= med_vol
                hm = r["mean"] >= med_val
                if hv and hm:
                    quad = "Star (High Volume, High Metric)"
                    move = "Scale & protect capability (VRIN core)"
                elif hv and not hm:
                    quad = "Cash Cow / Core Volume"
                    move = "Standardize & optimize cost efficiency"
                elif (not hv) and hm:
                    quad = "Question Mark / Niche High Metric"
                    move = "Test hypothesis & validate scalability"
                else:
                    quad = "Dog / Low Volume, Lower Metric"
                    move = "Redesign via Blue Ocean (ERRC) or phase out"
                bcg_rows.append(
                    {
                        "Segment": str(seg_name),
                        "Volume": int(r["count"]),
                        f"Mean {metric}": round(float(r["mean"]), 2),
                        f"Total {metric}": round(float(r["sum"]), 2),
                        "BCG Quadrant": quad,
                        "Consulting Action": move,
                    }
                )

    phase_1_df = pd.DataFrame(
        [
            {"Track": "HR Analytics (What)", "Standard": "Define each metric once", "DS & BI Tools": "Power BI & Tableau", "Applied to Active Source": f"Primary KPI = `{metric}` (Mean={overall_mean}, Total={overall_sum}) across {len(df)} records."},
            {"Track": "People Analytics (Why)", "Standard": "Write questions as testable hypotheses", "DS & BI Tools": "Python & R Programming", "Applied to Active Source": hypothesis_text},
            {"Track": "Management Consulting (Decision)", "Standard": "Agree decision, owner & success measures", "DS & BI Tools": "Power BI & Tableau", "Applied to Active Source": f"Owner: {decision_owner} | Target: Improve `{metric}` across `{segment}` with privacy-safe governance."},
        ]
    )

    phase_2_df = pd.DataFrame(
        [
            {"Framework": "PESTEL", "DS & BI Tools": "Python + Power BI / Tableau", "Focus": "Political, Economic, Social, Tech, Environmental, Legal", "Diagnostic Note": f"[{dataset_label}] Govern PII/noise ({noise_pct:.0f}% fuzzing), labor/operating cost pressure, and repeatable ETL automation."},
            {"Framework": "SWOT", "DS & BI Tools": "Python + Tableau", "Focus": "Strengths, Weaknesses, Opportunities, Threats", "Diagnostic Note": f"[{dataset_label}] Strength: clean multi-tab audit; Weakness: manual handoffs; Opportunity: cross-segment balancing; Threat: unmasked AI leaks."},
            {"Framework": "Porter's Five Forces", "DS & BI Tools": "Power BI + R Programming", "Focus": "Competitive & Operational Leverage", "Diagnostic Note": f"[{dataset_label}] Strengthen bargaining leverage and switching resilience through standardized BI/SQL & workforce intelligence."},
        ]
    )

    phase_3_df = pd.DataFrame(
        [
            {"Lens": "HR Analytics — Benchmark & Trend", "DS & BI Tools": "Power BI & Tableau", "Finding": f"`{top_seg}` leads `{metric}` at {top_mean} vs `{low_seg}` at {low_mean} ({spread_ratio}x spread)."},
            {"Lens": "People Analytics — Separate Causes from Noise", "DS & BI Tools": "R Programming & Python", "Finding": f"Compare `{dataset_label}` at {noise_pct:.0f}% noise against Cleaned Real baseline before attributing variance."},
            {"Lens": "Consulting — VRIN & Blue Ocean (ERRC)", "DS & BI Tools": "Python & Tableau", "Finding": "Eliminate manual spreadsheet patching; Reduce unbudgeted spikes; Raise cross-trained coverage; Create repeatable decision pipelines."},
        ]
    )

    phase_4_df = pd.DataFrame(
        [
            {"Lens": "HR Analytics — Cost & Benefit", "DS & BI Tools": "Python & Power BI", "Action": f"Quantify unit cost vs revenue/output impact on `{metric}` before scaling changes."},
            {"Lens": "People Analytics — Scenario, Risk & Fairness", "DS & BI Tools": "R Programming & Python", "Action": "Check group parity across segments so schedule or policy shifts do not create unfair burden."},
            {"Lens": "Consulting — RICE Ranking & Plan", "DS & BI Tools": "Python & Tableau", "Action": f"Calculated RICE Score = {rice_score} (Reach={reach}, Impact={impact}, Confidence={confidence_pct}%, Effort={effort_weeks} wks)."},
        ]
    )

    phase_5_df = pd.DataFrame(
        [
            {"Lens": "HR Analytics — Scorecard & Dashboard", "DS & BI Tools": "Power BI & Tableau", "Deliverable": f"Publish Power BI DAX, Tableau views & PostgreSQL tables for `{table_name}`."},
            {"Lens": "People Analytics — Accuracy, Drift & Human Approval", "DS & BI Tools": "Python & R Programming", "Deliverable": "Keep human-in-the-loop sign-off on all AI/model recommendations and monitor metric drift."},
            {"Lens": "Consulting — Change Management & Review", "DS & BI Tools": "Power BI & Tableau", "Deliverable": "30-day diagnostic checkpoint reviewing KPI movement against Phase 1 baseline."},
        ]
    )

    blueprint_df = pd.DataFrame(
        [
            {
                "Phase": f"{p['phase_num']}. {p['title']}",
                "HR Analytics": p["hr_analytics"],
                "People Analytics": p["people_analytics"],
                "Consulting": p["consulting"],
                "Recommended DS & BI Tools": p["tools"],
            }
            for p in ENGAGEMENT_PHASES
        ]
    )

    bcg_df = pd.DataFrame(bcg_rows)

    md_report = "\n".join(
        [
            f"# MAREC Insights — 5-Phase Engagement Blueprint & Diagnostic ({table_name})",
            f"- **Active Dataset**: {dataset_label} (Noise: {noise_pct:.0f}%)",
            f"- **Decision Owner**: {decision_owner}",
            f"- **Hypothesis**: {hypothesis_text}",
            f"- **RICE Priority Score**: {rice_score}",
            "",
            "## 5-Phase Blueprint & Tooling Matrix (Python, R Programming, Power BI, Tableau)",
            _df_to_md(blueprint_df),
            "",
            "## Phase 1: Frame the Decision",
            _df_to_md(phase_1_df),
            "",
            "## Phase 2: Baseline & Environment (PESTEL, SWOT, Porter's Five Forces)",
            _df_to_md(phase_2_df),
            "",
            "## Phase 3: Diagnose (Benchmarks, Hypothesis Testing, VRIN, BCG, Blue Ocean)",
            _df_to_md(phase_3_df),
            "",
            _df_to_md(bcg_df) if not bcg_df.empty else "_Select segment & numeric metric for BCG table._",
            "",
            "## Phase 4: Decide (Cost/Benefit, Fairness Check, RICE Plan)",
            _df_to_md(phase_4_df),
            "",
            "## Phase 5: Act & Monitor (Scorecard, Accuracy/Drift & Human Approval, Change Management)",
            _df_to_md(phase_5_df),
        ]
    )

    return {
        "rice_score": rice_score,
        "top_seg": top_seg,
        "top_mean": top_mean,
        "spread_ratio": spread_ratio,
        "blueprint_df": blueprint_df,
        "phase_1_df": phase_1_df,
        "phase_2_df": phase_2_df,
        "phase_3_df": phase_3_df,
        "bcg_df": bcg_df,
        "phase_4_df": phase_4_df,
        "phase_5_df": phase_5_df,
        "md_report": md_report,
    }


def generate_discipline_scripts(
    approach: str,
    phase_focus: str,
    user_ask: str,
    table_name: str,
    sql_prefix: str,
    dataset_label: str,
    num_col: Optional[str],
    cat_col: Optional[str],
    columns: List[str],
) -> Dict[str, str]:
    safe_table = f"{sql_prefix}{table_name}" if sql_prefix else table_name
    num_c = num_col or (columns[0] if columns else "metric_value")
    cat_c = cat_col or (columns[0] if columns else "segment")
    ask_clean = user_ask.strip() if user_ask and user_ask.strip() else f"Evaluate {num_c} across {cat_c} and separate signal from noise."

    if approach == "HR Analytics (What is happening)":
        python_script = f"""import pandas as pd

# Phase: {phase_focus} | Ask: {ask_clean}
df = pd.read_csv("{table_name}_sanitized_fake.csv") if "{dataset_label}".startswith("Sanitized") else pd.read_csv("{table_name}_cleaned_real.csv")

if "{cat_c}" in df.columns and "{num_c}" in df.columns:
    scorecard = (
        df.groupby("{cat_c}", dropna=False)["{num_c}"]
        .agg(records="count", baseline_mean="mean", median="median", total="sum")
        .round(2)
        .sort_values("total", ascending=False)
    )
    scorecard["pct_of_total"] = (100 * scorecard["total"] / max(scorecard["total"].sum(), 1e-6)).round(1)
    print(scorecard)
"""
        r_script = f"""library(dplyr)
library(readr)

# Phase: {phase_focus} | Ask: {ask_clean}
df <- read_csv("{table_name}_sanitized_fake.csv", show_col_types = FALSE)

if (all(c("{cat_c}", "{num_c}") %in% names(df))) {{
  hr_scorecard <- df %>%
    group_by(.data[["{cat_c}"]]) %>%
    summarise(
      records = n(),
      baseline_mean = round(mean(.data[["{num_c}"]], na.rm = TRUE), 2),
      total_metric = round(sum(.data[["{num_c}"]], na.rm = TRUE), 2),
      .groups = "drop"
    ) %>%
    arrange(desc(total_metric))
  print(hr_scorecard)
}}
"""
        dax_script = f"""// Phase: {phase_focus} | Ask: {ask_clean}
Baseline {num_c} = AVERAGE('{safe_table}'[{num_c}])
Total {num_c} = SUM('{safe_table}'[{num_c}])
{cat_c} Share % = DIVIDE(SUM('{safe_table}'[{num_c}]), CALCULATE(SUM('{safe_table}'[{num_c}]), ALL('{safe_table}'[{cat_c}])))
"""
        sql_script = f"""-- Phase: {phase_focus} | Ask: {ask_clean}
SELECT
    COALESCE(CAST("{cat_c}" AS VARCHAR), 'Unassigned') AS segment_name,
    COUNT(*) AS record_count,
    ROUND(AVG(CAST("{num_c}" AS DOUBLE PRECISION))::numeric, 2) AS baseline_mean,
    ROUND(SUM(CAST("{num_c}" AS DOUBLE PRECISION))::numeric, 2) AS total_metric
FROM {safe_table}
GROUP BY 1
ORDER BY total_metric DESC;
"""
    elif approach in ("People Analytics (Why it happens)", "Data Science (Hypothesis, Noise & Drift)"):
        python_script = f"""import pandas as pd
import numpy as np

# Phase: {phase_focus} | Ask: {ask_clean}
df = pd.read_csv("{table_name}_sanitized_fake.csv") if "{dataset_label}".startswith("Sanitized") else pd.read_csv("{table_name}_cleaned_real.csv")

if "{cat_c}" in df.columns and "{num_c}" in df.columns:
    clean_sub = df[["{cat_c}", "{num_c}"]].dropna()
    summary = (
        clean_sub.groupby("{cat_c}")["{num_c}"]
        .agg(n="count", mean="mean", std="std", p90=lambda s: np.percentile(s, 90))
        .round(2)
    )
    summary["parity_vs_median"] = (summary["mean"] / max(summary["mean"].median(), 1e-6)).round(2)
    print(summary)
"""
        r_script = f"""library(dplyr)
library(readr)

# Phase: {phase_focus} | Ask: {ask_clean}
df <- read_csv("{table_name}_sanitized_fake.csv", show_col_types = FALSE)

if (all(c("{cat_c}", "{num_c}") %in% names(df))) {{
  fit <- aov(df[["{num_c}"]] ~ as.factor(df[["{cat_c}"]]))
  print(summary(fit))
}}
"""
        dax_script = f"""// Phase: {phase_focus} | Ask: {ask_clean}
{num_c} Std Dev = STDEV.S('{safe_table}'[{num_c}])
Fairness Parity Ratio = DIVIDE(AVERAGE('{safe_table}'[{num_c}]), CALCULATE(MEDIAN('{safe_table}'[{num_c}]), ALL('{safe_table}')))
"""
        sql_script = f"""-- Phase: {phase_focus} | Ask: {ask_clean}
WITH portfolio AS (
    SELECT AVG(CAST("{num_c}" AS DOUBLE PRECISION)) AS mu, STDDEV_POP(CAST("{num_c}" AS DOUBLE PRECISION)) AS sigma
    FROM {safe_table} WHERE "{num_c}" IS NOT NULL
)
SELECT
    COALESCE(CAST(t."{cat_c}" AS VARCHAR), 'Unassigned') AS segment_name,
    COUNT(*) AS n_records,
    ROUND(AVG(CAST(t."{num_c}" AS DOUBLE PRECISION))::numeric, 2) AS segment_mean,
    ROUND(((AVG(CAST(t."{num_c}" AS DOUBLE PRECISION)) - MAX(p.mu)) / NULLIF(MAX(p.sigma), 0))::numeric, 2) AS z_diff_from_portfolio
FROM {safe_table} t CROSS JOIN portfolio p
GROUP BY 1 ORDER BY segment_mean DESC;
"""
    else:
        python_script = f"""import pandas as pd
import numpy as np

# Phase: {phase_focus} | Ask: {ask_clean}
df = pd.read_csv("{table_name}_sanitized_fake.csv") if "{dataset_label}".startswith("Sanitized") else pd.read_csv("{table_name}_cleaned_real.csv")

if "{cat_c}" in df.columns and "{num_c}" in df.columns:
    bcg = df.groupby("{cat_c}", dropna=False)["{num_c}"].agg(volume="count", avg_metric="mean", total_metric="sum").dropna()
    vol_med = bcg["volume"].median()
    val_med = bcg["avg_metric"].median()
    bcg["bcg_quadrant"] = np.where(
        (bcg["volume"] >= vol_med) & (bcg["avg_metric"] >= val_med), "Star",
        np.where((bcg["volume"] >= vol_med) & (bcg["avg_metric"] < val_med), "Cash Cow",
        np.where((bcg["volume"] < vol_med) & (bcg["avg_metric"] >= val_med), "Question Mark", "Dog"))
    )
    print(bcg.round(2))
"""
        r_script = f"""library(dplyr)
library(readr)

# Phase: {phase_focus} | Ask: {ask_clean}
df <- read_csv("{table_name}_sanitized_fake.csv", show_col_types = FALSE)

if (all(c("{cat_c}", "{num_c}") %in% names(df))) {{
  decision_tbl <- df %>%
    group_by(.data[["{cat_c}"]]) %>%
    summarise(volume = n(), avg_metric = mean(.data[["{num_c}"]], na.rm = TRUE), total_metric = sum(.data[["{num_c}"]], na.rm = TRUE), .groups = "drop") %>%
    arrange(desc(total_metric))
  print(decision_tbl)
}}
"""
        dax_script = f"""// Phase: {phase_focus} | Ask: {ask_clean}
Executive Total {num_c} = SUM('{safe_table}'[{num_c}])
Segment Mean {num_c} = AVERAGE('{safe_table}'[{num_c}])
"""
        sql_script = f"""-- Phase: {phase_focus} | Ask: {ask_clean}
SELECT
    COALESCE(CAST("{cat_c}" AS VARCHAR), 'Unassigned') AS segment_name,
    COUNT(*) AS volume,
    ROUND(AVG(CAST("{num_c}" AS DOUBLE PRECISION))::numeric, 2) AS avg_metric,
    ROUND(SUM(CAST("{num_c}" AS DOUBLE PRECISION))::numeric, 2) AS total_metric
FROM {safe_table}
GROUP BY 1 ORDER BY total_metric DESC;
"""

    return {
        "Python": python_script,
        "R": r_script,
        "Power BI (DAX)": dax_script,
        "SQL": sql_script,
    }


def build_chat_guidance_with_code(
    prompt: str,
    approach: str,
    phase_focus: str,
    user_ask: str,
    df: pd.DataFrame,
    table_name: str,
    sql_prefix: str,
    dataset_label: str,
    num_col: Optional[str],
    cat_col: Optional[str],
) -> str:
    is_fake = dataset_label.startswith("Sanitized")
    privacy_note = (
        "Privacy Guardrail: **Sanitized Fake Data** active (safe for AI prompts & external sharing; human approval required before production decisions)."
        if is_fake
        else "Privacy Guardrail: **Cleaned Real Data** active (keep inside local/authorized workflows; switch to Sanitized Fake Data before external AI sharing)."
    )
    combined_ask = user_ask.strip() if user_ask and user_ask.strip() else prompt
    scripts = generate_discipline_scripts(
        approach=approach,
        phase_focus=phase_focus,
        user_ask=combined_ask,
        table_name=table_name,
        sql_prefix=sql_prefix,
        dataset_label=dataset_label,
        num_col=num_col,
        cat_col=cat_col,
        columns=list(df.columns),
    )
    return (
        f"{privacy_note}\n\n"
        f"**MAREC Engagement Lens:** {approach} | **Phase:** {phase_focus}\n"
        f"**Decision / Analytical Ask:** {combined_ask}\n\n"
        f"### Recommended SQL\n```sql\n{scripts['SQL']}\n```\n\n"
        f"### Recommended Python\n```python\n{scripts['Python']}\n```\n\n"
        f"### Recommended R\n```r\n{scripts['R']}\n```\n\n"
        f"### Recommended Power BI (DAX)\n```dax\n{scripts['Power BI (DAX)']}\n```"
    )


def _csv_bytes(df: pd.DataFrame) -> bytes:
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8")


def _call_openai_chat(base_url: str, api_key: str, model: str, messages: list[dict]) -> str:
    url = base_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url = f"{url}/chat/completions"
    payload = json.dumps({"model": model, "messages": messages, "temperature": 0.3}).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    return res["choices"][0]["message"]["content"]


with st.sidebar:
    st.header("🛡️ MAREC Controls")
    noise_pct = st.slider("Differential Privacy Noise (%)", min_value=0, max_value=50, value=10, step=1)
    sql_prefix = st.text_input("SQL Table Prefix", value="safe_table_")

    st.divider()
    st.subheader("🔒 Privacy & AI Safety Brief")
    st.markdown(f"**Current Noise Injection:** `{noise_pct}%`")
    st.caption(
        "Applies randomized mathematical fuzzing to quantitative columns while structuring "
        "unstructured text logs and parsing PDFs. Monitor accuracy and drift, with human approval."
    )

    with st.expander("🧭 How a MAREC Engagement Works", expanded=False):
        st.caption(
            "HR analytics measures what is happening, people analytics explains why, "
            "and management consulting turns both into a decision."
        )
        for p in ENGAGEMENT_PHASES:
            st.markdown(f"**{p['phase_num']}. {p['title']}**")
            st.caption(f"• HR: {p['hr_analytics']}\n• People: {p['people_analytics']}\n• Consulting: {p['consulting']}\n• Tools: {p['tools']}")

st.title("🛡️ MAREC Insights — Enterprise ETL, PDF & Decision Studio")
st.markdown(
    """
    <div class="marec-banner">
        <div class="marec-kicker">How an engagement works · Revenue up, labor down. This is the goal.</div>
        <p class="marec-sub">
            <strong>HR analytics</strong> measures what is happening, <strong>people analytics</strong> explains why,
            and <strong>management consulting</strong> turns both into a decision. Every phase uses all three—backed by
            automated ETL, privacy-safe synthetic data, and runnable Python, R, Power BI, and SQL artifacts.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

uploaded_files = st.file_uploader(
    "Upload Data Source (Excel .xlsx/.xls, CSV .csv, or Unstructured PDF .pdf)",
    type=["xlsx", "xls", "csv", "pdf"],
    accept_multiple_files=True,
)

sources_map, load_msg = load_sources_from_upload(uploaded_files)
st.success(load_msg)

table_names = list(sources_map.keys())
selected_table = st.selectbox("📌 Select Table / Tab / Parsed Source to Evaluate & Clean:", options=table_names)
parse_text_cols = st.checkbox("🔍 Enable Automated Unstructured-to-Structured Parsing on Text Columns", value=True)

raw_table_df = sources_map[selected_table]
cleaned_df, scorecard = clean_and_score_table(raw_table_df, parse_text=parse_text_cols)
sanitized_df = build_sanitized_fake_data(
    cleaned_df=cleaned_df,
    noise_pct=float(noise_pct),
    pii_cols=scorecard.pii_column_names,
    seed=42,
)

sig = hashlib.md5(f"{selected_table}|{noise_pct}|{parse_text_cols}|{len(cleaned_df)}".encode("utf-8")).hexdigest()[:8]

st.markdown(f"## 📋 1. Data Health Scorecard (HR Analytics Baseline): `{selected_table}`")
h1, h2, h3, h4 = st.columns(4)
h1.metric("Completeness", f"{scorecard.completeness_pct}%")
h2.metric("Missing Values", scorecard.missing_values)
h3.metric("Duplicate Rows", scorecard.duplicate_rows)
h4.metric("PII Risk Columns", scorecard.pii_risk_columns)

st.markdown(f"## 2. Comparative Review: `{selected_table}` ({len(cleaned_df)} rows, {len(cleaned_df.columns)} cols)")
comp_l, comp_r = st.columns(2)
with comp_l:
    st.markdown("### 🧹 Cleaned & Structured Real Data")
    st.download_button(
        f"Download Cleaned Real CSV ({selected_table})",
        data=_csv_bytes(cleaned_df),
        file_name=f"{selected_table}_cleaned_real.csv",
        mime="text/csv",
        use_container_width=True,
        key=f"dl_real_{sig}",
    )
    st.dataframe(cleaned_df, use_container_width=True, hide_index=True)

with comp_r:
    st.markdown("### 🔒 Sanitized Fake Data")
    st.download_button(
        f"Download Sanitized Fake CSV ({noise_pct}% Noise)",
        data=_csv_bytes(sanitized_df),
        file_name=f"{selected_table}_sanitized_fake_{noise_pct}pct.csv",
        mime="text/csv",
        use_container_width=True,
        key=f"dl_fake_{sig}",
    )
    st.dataframe(sanitized_df, use_container_width=True, hide_index=True)

numeric_cols = list(cleaned_df.select_dtypes(include=["number"]).columns)
cat_cols = [c for c in cleaned_df.columns if c not in numeric_cols]

st.markdown(f"## 3. Visual Comparative Distributions (`{selected_table}`)")
if numeric_cols:
    num_choice = st.selectbox("Select Numeric Feature to Compare Distribution:", options=numeric_cols, key=f"dist_num_{sig}")
    v_left, v_right = st.columns(2)

    with v_left:
        st.markdown(f"**Cleaned Real Data:** `{num_choice}`")
        fig_real = px.bar(cleaned_df.reset_index(), x="index", y=num_choice, template="plotly_dark")
        fig_real.update_layout(xaxis_title="Row Index", yaxis_title=num_choice, showlegend=False)
        st.plotly_chart(fig_real, use_container_width=True)

    with v_right:
        st.markdown(f"**Sanitized Fake Data (Noise: {noise_pct}%):** `{num_choice}`")
        fig_fake = px.bar(sanitized_df.reset_index(), x="index", y=num_choice, template="plotly_dark")
        fig_fake.update_layout(xaxis_title="Row Index", yaxis_title=num_choice, showlegend=False)
        st.plotly_chart(fig_fake, use_container_width=True)
else:
    st.info("No numeric columns detected in this source for bar distribution comparison.")

with st.expander("🛡️ Deep Dive: Differential Privacy, Drift & Unstructured Parsing"):
    st.write(f"- **Detected PII / Identifier Columns:** {', '.join(scorecard.pii_column_names) if scorecard.pii_column_names else 'None detected'}")
    st.write(f"- **Laplace Noise Percentage:** {noise_pct}% applied to numeric columns in the Sanitized Fake dataset.")
    st.write(f"- **Unstructured Text Parsing:** {'Enabled' if parse_text_cols else 'Disabled'}.")
    st.write("- **Human-in-the-Loop Governance:** Monitor accuracy and drift, with human approval before executing operational changes.")

st.markdown("## 4. Developer Integration Studio")
dev_tab1, dev_tab2, dev_tab3, dev_tab4, dev_tab5 = st.tabs(
    ["🤖 AI Prompt", "🐍 Python", "📊 R", "🐘 PostgreSQL DDL", "📈 Power BI"]
)

artifacts = generate_dev_artifacts(
    table_name=selected_table,
    sql_prefix=sql_prefix,
    noise_pct=float(noise_pct),
    num_col=numeric_cols[0] if numeric_cols else None,
    cat_col=cat_cols[0] if cat_cols else None,
    columns=list(cleaned_df.columns),
)

with dev_tab1:
    st.code(artifacts["AI Prompt"], language="text")
with dev_tab2:
    st.code(artifacts["Python"], language="python")
with dev_tab3:
    st.code(artifacts["R"], language="r")
with dev_tab4:
    st.code(artifacts["PostgreSQL DDL"], language="sql")
with dev_tab5:
    st.code(artifacts["Power BI"], language="dax")

st.divider()
st.markdown("## 5. MAREC 5-Phase Engagement & AI Decision Workbench")

m_col1, m_col2, m_col3 = st.columns(3)
c_ds_choice = m_col1.selectbox("Active Dataset Lens:", ["Sanitized Fake Data", "Cleaned Real Data"], key=f"c_ds_{sig}")
active_metric = m_col2.selectbox("Primary KPI Metric (Define Once):", options=numeric_cols if numeric_cols else [None], key=f"m_kpi_{sig}")
active_segment = m_col3.selectbox("Workforce / Business Segment:", options=cat_cols if cat_cols else [None], key=f"m_seg_{sig}")

active_ins_df = sanitized_df if c_ds_choice == "Sanitized Fake Data" else cleaned_df

f_col1, f_col2 = st.columns([1, 2])
decision_owner = f_col1.text_input("Decision Owner (Phase 1)", value="Operations & People Leadership", key=f"own_{sig}")
hypothesis_input = f_col2.text_input(
    "Testable Hypothesis (Phase 1)",
    value=f"Differences in {active_metric or 'performance'} across {active_segment or 'segments'} reflect operational bottlenecks rather than random noise.",
    key=f"hyp_{sig}",
)

r_col1, r_col2, r_col3, r_col4 = st.columns(4)
r_reach = r_col1.number_input("Phase 4 RICE Reach", min_value=1, value=max(len(active_ins_df), 10), key=f"r_reach_{sig}")
r_impact = r_col2.selectbox("Phase 4 RICE Impact", [0.25, 0.5, 1.0, 2.0, 3.0], index=3, key=f"r_imp_{sig}")
r_conf = r_col3.slider("Phase 4 RICE Confidence (%)", min_value=10, max_value=100, value=80, step=5, key=f"r_conf_{sig}")
r_eff = r_col4.number_input("Phase 4 RICE Effort (wks)", min_value=0.25, value=2.0, step=0.25, key=f"r_eff_{sig}")

exec_pack = build_five_phase_execution_pack(
    df=active_ins_df,
    dataset_label=c_ds_choice,
    table_name=selected_table,
    noise_pct=float(noise_pct),
    num_col=active_metric,
    cat_col=active_segment,
    decision_owner=decision_owner,
    hypothesis_text=hypothesis_input,
    reach=int(r_reach),
    impact=float(r_impact),
    confidence_pct=int(r_conf),
    effort_weeks=float(r_eff),
)

(
    tab_phases,
    tab_p12,
    tab_p3,
    tab_p45,
    tab_ai_studio,
) = st.tabs(
    [
        "🧭 5-Phase Engagement Blueprint",
        "1–2: Frame & Baseline (PESTEL/SWOT/5 Forces)",
        "3: Diagnose (Hypothesis, VRIN, BCG, Blue Ocean)",
        "4–5: Decide & Act (RICE, Fairness, Monitor)",
        "🤖 AI Chatbox & Code Advisor",
    ]
)

with tab_phases:
    st.download_button(
        "Download Complete 5-Phase Diagnostic Report (.md)",
        data=str(exec_pack["md_report"]).encode("utf-8"),
        file_name=f"marec_5phase_diagnostic_{selected_table}.md",
        mime="text/markdown",
        key=f"dl_5p_{sig}",
    )
    st.markdown("### 5-Phase Blueprint & Tooling Matrix (Python, R Programming, Power BI, Tableau)")
    st.dataframe(exec_pack["blueprint_df"], use_container_width=True, hide_index=True)
    for p in ENGAGEMENT_PHASES:
        st.markdown(
            f"""
            <div class="phase-card">
                <div class="phase-title"><span class="phase-badge">{p['phase_num']}</span>{p['title']}</div>
                <div class="track-line"><span class="track-label">HR Analytics</span>{p['hr_analytics']}</div>
                <div class="track-line"><span class="track-label">People Analytics</span>{p['people_analytics']}</div>
                <div class="track-line"><span class="track-label">Consulting</span>{p['consulting']}</div>
                <div class="track-tools">Tools (Python · R Programming · Power BI · Tableau): {p['tools']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

with tab_p12:
    st.markdown("### Phase 1: Frame the Decision")
    st.dataframe(exec_pack["phase_1_df"], use_container_width=True, hide_index=True)
    st.markdown("### Phase 2: Baseline & Environment (PESTEL, SWOT & Porter's Five Forces)")
    st.dataframe(exec_pack["phase_2_df"], use_container_width=True, hide_index=True)

with tab_p3:
    st.markdown("### Phase 3: Diagnose — Benchmarks, Hypothesis Testing, VRIN & Blue Ocean")
    st.dataframe(exec_pack["phase_3_df"], use_container_width=True, hide_index=True)
    st.markdown("### BCG Matrix Positioning")
    if not exec_pack["bcg_df"].empty:
        st.dataframe(exec_pack["bcg_df"], use_container_width=True, hide_index=True)
    else:
        st.caption("Select both a segment and numeric KPI above to populate the BCG Matrix.")

with tab_p45:
    p_m1, p_m2, p_m3 = st.columns(3)
    p_m1.metric("Phase 4 RICE Score", exec_pack["rice_score"])
    p_m2.metric("Leading Segment", exec_pack["top_seg"])
    p_m3.metric("High-to-Low Spread", f"{exec_pack['spread_ratio']}x")

    st.markdown("### Phase 4: Decide (Cost/Benefit, Fairness Check & RICE Plan)")
    st.dataframe(exec_pack["phase_4_df"], use_container_width=True, hide_index=True)
    st.markdown("### Phase 5: Act & Monitor (Scorecard, Accuracy/Drift & Human Approval)")
    st.dataframe(exec_pack["phase_5_df"], use_container_width=True, hide_index=True)

with tab_ai_studio:
    st.markdown("### AI Chatbox & Code Advisor (HR Analytics · People Analytics · Data Science · Consulting)")
    st.caption(
        "Combines privacy-safe Sanitized Fake Data context with runnable Python, R, Power BI (DAX), "
        "and SQL scripts tailored to your active engagement phase and analytical ask."
    )

    a_col1, a_col2, a_col3 = st.columns([1.2, 1.2, 1.6])
    chat_approach = a_col1.selectbox(
        "Discipline Lens",
        [
            "Full MAREC Integrated Approach",
            "HR Analytics (What is happening)",
            "People Analytics (Why it happens)",
            "Data Science (Hypothesis, Noise & Drift)",
            "Management Consulting (Turn into a decision)",
        ],
        key=f"chat_app_{sig}",
    )
    phase_focus = a_col2.selectbox(
        "Engagement Phase",
        [
            "1. Frame the decision",
            "2. Baseline and environment",
            "3. Diagnose",
            "4. Decide",
            "5. Act and monitor",
        ],
        index=2,
        key=f"chat_ph_{sig}",
    )
    user_ask_input = a_col3.text_input(
        "Your Ask / Decision Objective",
        value=hypothesis_input,
        key=f"chat_ask_{sig}",
    )

    chat_scripts = generate_discipline_scripts(
        approach=chat_approach,
        phase_focus=phase_focus,
        user_ask=user_ask_input,
        table_name=selected_table,
        sql_prefix=sql_prefix,
        dataset_label=c_ds_choice,
        num_col=active_metric,
        cat_col=active_segment,
        columns=list(cleaned_df.columns),
    )

    with st.expander("⚡ Recommended Python, R, Power BI (DAX) & SQL Scripts for Your Ask", expanded=True):
        sc_t1, sc_t2, sc_t3, sc_t4 = st.tabs(["Python", "R", "Power BI (DAX)", "SQL"])
        with sc_t1:
            st.code(chat_scripts["Python"], language="python")
            st.download_button(
                "Download Python (.py)",
                data=chat_scripts["Python"].encode("utf-8"),
                file_name=f"{selected_table}_marec_analysis.py",
                mime="text/x-python",
                key=f"dl_ai_py_{sig}",
            )
        with sc_t2:
            st.code(chat_scripts["R"], language="r")
            st.download_button(
                "Download R (.R)",
                data=chat_scripts["R"].encode("utf-8"),
                file_name=f"{selected_table}_marec_analysis.R",
                mime="text/plain",
                key=f"dl_ai_r_{sig}",
            )
        with sc_t3:
            st.code(chat_scripts["Power BI (DAX)"], language="dax")
            st.download_button(
                "Download Power BI DAX (.txt)",
                data=chat_scripts["Power BI (DAX)"].encode("utf-8"),
                file_name=f"{selected_table}_marec_dax.txt",
                mime="text/plain",
                key=f"dl_ai_dax_{sig}",
            )
        with sc_t4:
            st.code(chat_scripts["SQL"], language="sql")
            st.download_button(
                "Download SQL (.sql)",
                data=chat_scripts["SQL"].encode("utf-8"),
                file_name=f"{selected_table}_marec_query.sql",
                mime="application/sql",
                key=f"dl_ai_sql_{sig}",
            )

    ctx_summary = (
        f"MAREC Insights Context | Table: {selected_table} | Dataset: {c_ds_choice} | "
        f"Lens: {chat_approach} | Phase: {phase_focus} | Owner: {decision_owner} | Ask: {user_ask_input}\n"
        f"Rows: {len(active_ins_df)} | Columns: {', '.join(map(str, active_ins_df.columns))}\n"
        f"Sample CSV:\n{active_ins_df.head(8).to_csv(index=False)}"
    )

    ep_c1, ep_c2, ep_c3 = st.columns(3)
    b_url = ep_c1.text_input("OpenAI-compatible Base URL", value="https://api.openai.com/v1", key="cb_url")
    b_key = ep_c2.text_input("API Key (optional)", value="", type="password", key="cb_key")
    b_mod = ep_c3.text_input("Model", value="gpt-4o-mini", key="cb_mod")

    if "studio_chat_msgs" not in st.session_state:
        st.session_state["studio_chat_msgs"] = [
            {
                "role": "assistant",
                "content": (
                    "Ask a question across **HR Analytics** (what is happening), **People Analytics** (why), "
                    "**Data Science**, or **Management Consulting** (turning findings into a decision)—and get "
                    "tailored **Python**, **R**, **Power BI (DAX)**, and **SQL** scripts."
                ),
            }
        ]

    for m in st.session_state["studio_chat_msgs"]:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

    u_msg = st.chat_input("Ask about any phase, hypothesis, fairness check, or request Python/R/Power BI/SQL scripts...")
    if u_msg:
        st.session_state["studio_chat_msgs"].append({"role": "user", "content": u_msg})
        with st.chat_message("user"):
            st.markdown(u_msg)

        if b_key.strip() or ("localhost" in b_url or "127.0.0.1" in b_url):
            try:
                system_guide = (
                    f"{ctx_summary}\n\n"
                    "Follow the MAREC Insights 5-Phase Engagement methodology: HR Analytics measures what is happening, "
                    "People Analytics explains why (hypothesis testing, signal vs noise, fairness checks, accuracy/drift with human approval), "
                    "and Management Consulting turns both into a decision (PESTEL, SWOT, Porter's Five Forces, VRIN, BCG Matrix, Blue Ocean, RICE). "
                    "Provide runnable Python, R, Power BI DAX, and SQL code tailored to the user's ask."
                )
                msgs = [{"role": "system", "content": system_guide}] + st.session_state["studio_chat_msgs"]
                reply = _call_openai_chat(b_url, b_key, b_mod, msgs)
            except Exception as err:
                reply = (
                    f"Endpoint fallback ({err}).\n\n"
                    + build_chat_guidance_with_code(
                        prompt=u_msg,
                        approach=chat_approach,
                        phase_focus=phase_focus,
                        user_ask=user_ask_input,
                        df=active_ins_df,
                        table_name=selected_table,
                        sql_prefix=sql_prefix,
                        dataset_label=c_ds_choice,
                        num_col=active_metric,
                        cat_col=active_segment,
                    )
                )
        else:
            reply = build_chat_guidance_with_code(
                prompt=u_msg,
                approach=chat_approach,
                phase_focus=phase_focus,
                user_ask=user_ask_input,
                df=active_ins_df,
                table_name=selected_table,
                sql_prefix=sql_prefix,
                dataset_label=c_ds_choice,
                num_col=active_metric,
                cat_col=active_segment,
            )

        st.session_state["studio_chat_msgs"].append({"role": "assistant", "content": reply})
        with st.chat_message("assistant"):
            st.markdown(reply)