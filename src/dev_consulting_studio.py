from __future__ import annotations

from typing import Dict, List, Optional
import pandas as pd


def generate_dev_artifacts(
    table_name: str,
    sql_prefix: str,
    noise_pct: float,
    num_col: Optional[str],
    cat_col: Optional[str],
    columns: List[str],
) -> Dict[str, str]:
    safe_table = f"{sql_prefix}{table_name}" if sql_prefix else table_name
    safe_num = num_col or "revpar"
    safe_cat = cat_col or "segment"
    cols_preview = ", ".join(columns[:8]) if columns else "*"

    ai_prompt = (
        f"Act as an expert Data Analyst & Management Consultant. Analyzing table `{safe_table}` "
        f"(noise level: {noise_pct:.0f}%). Key columns: {cols_preview}. "
        f"Evaluate `{safe_num}` by `{safe_cat}` and provide executive insights, risks, and "
        f"recommendations grounded in PEST, RICE, BCG Matrix, and Blue Ocean (ERRC) frameworks."
    )

    python_code = f"""import pandas as pd
import numpy as np

# Load Cleaned Real Data or Sanitized Fake Data CSV downloaded from MAREC Insights Studio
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


def build_consulting_people_ds_tables(
    df: pd.DataFrame,
    label: str,
    num_col: Optional[str],
    cat_col: Optional[str],
    reach: int,
    impact: float,
    confidence_pct: int,
    effort_weeks: float,
) -> Dict[str, object]:
    rice_score = round((reach * impact * (confidence_pct / 100.0)) / max(effort_weeks, 0.25), 1)
    top_seg = "N/A"
    top_val = 0.0
    if cat_col and num_col and cat_col in df.columns and num_col in df.columns:
        s_df = df[[cat_col, num_col]].copy()
        s_df[num_col] = pd.to_numeric(s_df[num_col], errors="coerce")
        grp = s_df.groupby(cat_col, dropna=False)[num_col].mean().dropna().sort_values(ascending=False)
        if not grp.empty:
            top_seg = str(grp.index[0])
            top_val = round(float(grp.iloc[0]), 2)

    consulting_df = pd.DataFrame(
        [
            {"Framework": "PEST", "Finding": f"[{label}] Regulatory privacy rules & operating cost pressures across {len(df)} rows.", "Recommendation": "Use Sanitized Fake Data for external/AI reviews; restrict Cleaned Real Data internally."},
            {"Framework": "RICE", "Finding": f"[{label}] Priority score = {rice_score} on '{num_col or 'metric'}'.", "Recommendation": "Execute high-Reach, high-Impact, low-Effort workflow fixes first."},
            {"Framework": "BCG Matrix", "Finding": f"[{label}] '{top_seg}' leads '{num_col or 'metric'}' at {top_val}.", "Recommendation": "Scale high-performing segments while trimming low-yield friction."},
            {"Framework": "Blue Ocean (ERRC)", "Finding": f"[{label}] Unstructured notes & manual exports create rework.", "Recommendation": "Eliminate manual copy/paste; raise automated ETL & repeatable BI/DS checks."},
        ]
    )

    people_df = pd.DataFrame(
        [
            {"People Analytics Area": "Workload & Shift Balance", "Finding": f"[{label}] Segment '{top_seg}' averages {top_val} on '{num_col or 'metric'}'.", "Recommendation": "Balance schedule load and cross-train staff to curb peak overtime."},
            {"People Analytics Area": "Privacy & Role Access", "Finding": f"[{label}] PII columns are flagged and masked in sanitized outputs.", "Recommendation": "Enforce least-privilege access on real employee/guest records."},
        ]
    )

    ds_df = pd.DataFrame(
        [
            {"Data Science Area": "Feature & Text Structuring", "Finding": f"[{label}] {len(df)} rows × {len(df.columns)} columns ready for modeling.", "Recommendation": "Validate numeric distributions before and after noise injection."},
            {"Data Science Area": "Reproducible Pipelines", "Finding": f"[{label}] Python & R scripts map directly to exported CSV files.", "Recommendation": "Run baseline segmentation, forecasting, and statistical checks locally."},
        ]
    )

    return {
        "rice_score": rice_score,
        "consulting_df": consulting_df,
        "people_df": people_df,
        "ds_df": ds_df,
    }