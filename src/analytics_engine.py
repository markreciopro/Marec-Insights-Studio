from __future__ import annotations

from typing import Dict, List, Optional
import numpy as np
import pandas as pd


def extract_discipline_insights(
    cleaned_df: pd.DataFrame,
    masked_df: pd.DataFrame,
    pii_cols: List[str],
    num_col: Optional[str],
    cat_col: Optional[str],
) -> Dict[str, List[Dict[str, str]]]:
    """
    Generate structured insights and recommendations across:
    1. Management Consulting (PEST, RICE, BCG, Blue Ocean / ERRC)
    2. People Analytics
    3. Data Science
    """
    rows_n = len(cleaned_df)
    missing_pct = round(float(cleaned_df.isna().mean().mean() * 100), 1) if rows_n else 0.0

    top_seg = "Primary Segment"
    bot_seg = "Secondary Segment"
    top_mean = 0.0
    bot_mean = 0.0
    overall_mean = 0.0
    overall_std = 0.0

    if num_col and num_col in masked_df.columns:
        s = pd.to_numeric(masked_df[num_col], errors="coerce").dropna()
        if not s.empty:
            overall_mean = round(float(s.mean()), 2)
            overall_std = round(float(s.std(ddof=1)), 2) if len(s) > 1 else 0.0

    if cat_col and num_col and cat_col in masked_df.columns and num_col in masked_df.columns:
        grp = (
            masked_df.groupby(cat_col, dropna=False)[num_col]
            .mean()
            .sort_values(ascending=False)
        )
        if not grp.empty:
            top_seg = str(grp.index[0])
            top_mean = round(float(grp.iloc[0]), 2)
            bot_seg = str(grp.index[-1])
            bot_mean = round(float(grp.iloc[-1]), 2)

    consulting_items = [
        {
            "Framework / Lens": "PEST (External Drivers)",
            "Insight": f"Wage/schedule expectations, privacy rules, and AI adoption shape how {rows_n} records across {len(masked_df.columns)} fields are governed.",
            "Action for Cleaned Raw File": "Keep only inside secure/local environments for authorized HR/payroll or compliance audits.",
            "Action for Masked File": "Use for external AI assistants, vendor demos, and cross-functional workshops without exposing PII.",
        },
        {
            "Framework / Lens": "RICE (Execution Priority)",
            "Insight": f"Missingness is {missing_pct}% and {len(pii_cols)} PII/ID fields are protected—enabling fast pilot rollout before heavy tooling.",
            "Action for Cleaned Raw File": "Audit remaining nulls or duplicates on source identifiers before system syncs.",
            "Action for Masked File": "Score high-Reach, high-Impact, low-Effort initiatives first (e.g., peak-shift float pool or upsell triggers).",
        },
        {
            "Framework / Lens": "BCG (Portfolio Balance)",
            "Insight": f"'{top_seg}' averages {top_mean} vs. '{bot_seg}' at {bot_mean} on '{num_col or 'metric'}'.",
            "Action for Cleaned Raw File": "Verify exact cost/headcount attribution by individual/record before budget shifts.",
            "Action for Masked File": "Protect core high-volume operations ('Cash Cows'), scale growth plays ('Stars'), and cap low-yield drag ('Dogs').",
        },
        {
            "Framework / Lens": "Blue Ocean / ERRC",
            "Insight": "Eliminate manual spreadsheet juggling and raw-PII AI prompts; raise cross-skilling and schedule clarity.",
            "Action for Cleaned Raw File": "Standardize exception handling so frontline supervisors spend less time fixing bad rows.",
            "Action for Masked File": "Create repeatable playbooks linking staffing agility to margin ('Revenue up, labor down.').",
        },
    ]

    people_items = [
        {
            "People Analytics Area": "Workload & Overtime Distribution",
            "Insight": f"Mean '{num_col or 'metric'}' is {overall_mean} (SD={overall_std}); '{top_seg}' leads at {top_mean}.",
            "Action for Cleaned Raw File": "Identify specific employees/records with repeated overtime or fatigue risk for manager check-ins.",
            "Action for Masked File": "Benchmark department/group workload equity and shift fairness safely in shared dashboards.",
        },
        {
            "People Analytics Area": "Retention & Cross-Training",
            "Insight": f"Uneven segment load between '{top_seg}' and '{bot_seg}' signals potential peak-to-off-peak staffing mismatch.",
            "Action for Cleaned Raw File": "Link exact tenure/role history for targeted retention or scheduling review.",
            "Action for Masked File": "Model cross-department float coverage and schedule predictability scenarios using tokenized IDs.",
        },
        {
            "People Analytics Area": "Privacy & HR Governance",
            "Insight": f"{len(pii_cols)} PII/identifier column(s) detected/masked ({', '.join(pii_cols) if pii_cols else 'none selected'}).",
            "Action for Cleaned Raw File": "Restrict access to role-based HR/payroll folders; never paste into public AI tools.",
            "Action for Masked File": "Pair with the local crosswalk CSV only when authorized re-identification is required.",
        },
    ]

    data_science_items = [
        {
            "Data Science Area": "Data Quality & Feature Prep",
            "Insight": f"Cleaned dataset contains {rows_n} deduplicated rows with {missing_pct}% missingness.",
            "Action for Cleaned Raw File": "Run final type casting, outlier checks, and baseline feature engineering locally.",
            "Action for Masked File": "Validate that categorical groupings and numeric distributions remain intact after masking/noise.",
        },
        {
            "Data Science Area": "Forecasting & Driver Modeling",
            "Insight": f"Segment spread ({bot_mean} to {top_mean}) provides a clear baseline target for regression/time-series models.",
            "Action for Cleaned Raw File": "Train exact individual/entity-level models in local R or Python environments.",
            "Action for Masked File": "Prototype models, test feature pipelines, and share reproducible scripts/outputs safely.",
        },
        {
            "Data Science Area": "Privacy-Utility Tradeoff",
            "Insight": "HMAC tokens preserve join/group consistency while Laplace noise protects numeric privacy when enabled.",
            "Action for Cleaned Raw File": "Use exact values when precision/re-identification is required.",
            "Action for Masked File": "Tune epsilon/sensitivity or switch between Pseudonymize, Partial Mask, and Full Redact based on risk.",
        },
    ]

    return {
        "Management Consulting (PEST, RICE, BCG, Blue Ocean)": consulting_items,
        "People Analytics": people_items,
        "Data Science": data_science_items,
    }


def generate_runnable_scripts(
    pii_cols: List[str],
    num_col: Optional[str],
    cat_col: Optional[str],
) -> Dict[str, str]:
    """
    Generate executable scripts designed to run directly against the two downloaded CSV files:
      - marec_insights_cleaned_raw.csv
      - marec_insights_masked_dataset.csv
    """
    safe_num = num_col or "overtime_hours"
    safe_cat = cat_col or "department"
    pii_py = repr(pii_cols)
    pii_r = ", ".join(f'"{c}"' for c in pii_cols) if pii_cols else '"full_name", "email"'

    python_script = f"""import pandas as pd

CLEANED_FILE = "marec_insights_cleaned_raw.csv"
MASKED_FILE = "marec_insights_masked_dataset.csv"
PII_COLS = {pii_py}

cleaned_df = pd.read_csv(CLEANED_FILE)
masked_df = pd.read_csv(MASKED_FILE)

print("=== CLEANED RAW SUMMARY ===")
print("Shape:", cleaned_df.shape)
print("Missing % by column:\\n", (cleaned_df.isna().mean() * 100).round(2))

print("\\n=== MASKED DATASET SUMMARY ===")
print("Shape:", masked_df.shape)
leaked_pii = [c for c in PII_COLS if c in masked_df.columns]
print("Columns in PII list present in masked file:", leaked_pii)

if "{safe_cat}" in masked_df.columns and "{safe_num}" in masked_df.columns:
    grouped = (
        masked_df.groupby("{safe_cat}", dropna=False)["{safe_num}"]
        .agg(records="count", mean_val="mean", sum_val="sum")
        .sort_values("sum_val", ascending=False)
    )
    print(f"\\n=== BY {{'{safe_cat}'}} ON {{'{safe_num}'}} ===")
    print(grouped.round(2))
"""

    r_script = f"""library(dplyr)
library(readr)

cleaned_df <- read_csv("marec_insights_cleaned_raw.csv", show_col_types = FALSE)
masked_df  <- read_csv("marec_insights_masked_dataset.csv", show_col_types = FALSE)

cat("Cleaned rows/cols:", nrow(cleaned_df), ncol(cleaned_df), "\\n")
cat("Masked rows/cols: ", nrow(masked_df), ncol(masked_df), "\\n")

# Safe analytical view excluding direct PII columns if present
safe_masked <- masked_df %>%
  select(-any_of(c({pii_r})))

if (all(c("{safe_cat}", "{safe_num}") %in% names(safe_masked))) {{
  summary_tbl <- safe_masked %>%
    group_by(.data[["{safe_cat}"]]) %>%
    summarise(
      n = n(),
      mean_val = mean(.data[["{safe_num}"]], na.rm = TRUE),
      sd_val   = sd(.data[["{safe_num}"]], na.rm = TRUE),
      total_val = sum(.data[["{safe_num}"]], na.rm = TRUE),
      .groups = "drop"
    ) %>%
    arrange(desc(total_val))

  print(summary_tbl)
}}
"""

    sql_script = f"""-- Run against loaded tables from marec_insights_cleaned_raw.csv & marec_insights_masked_dataset.csv

-- 1. Check cleaned raw completeness
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN "{safe_num}" IS NULL THEN 1 ELSE 0 END) AS null_metric_rows
FROM marec_insights_cleaned_raw;

-- 2. Aggregate masked dataset by segment
SELECT
    COALESCE(CAST("{safe_cat}" AS VARCHAR), 'Unassigned') AS segment_group,
    COUNT(*) AS record_count,
    ROUND(AVG(CAST("{safe_num}" AS DOUBLE PRECISION))::numeric, 2) AS avg_metric,
    ROUND(SUM(CAST("{safe_num}" AS DOUBLE PRECISION))::numeric, 2) AS total_metric
FROM marec_insights_masked_dataset
GROUP BY 1
ORDER BY total_metric DESC;
"""

    dax_script = f"""// Load marec_insights_masked_dataset.csv into Power BI as 'marec_insights_masked_dataset'

Total {safe_num} = SUM('marec_insights_masked_dataset'[{safe_num}])

Avg {safe_num} = AVERAGE('marec_insights_masked_dataset'[{safe_num}])

{safe_cat} Share % =
DIVIDE(
    SUM('marec_insights_masked_dataset'[{safe_num}]),
    CALCULATE(
        SUM('marec_insights_masked_dataset'[{safe_num}]),
        ALL('marec_insights_masked_dataset'[{safe_cat}])
    )
)
"""

    return {
        "Python (Run Both CSVs)": python_script,
        "R (Run Both CSVs)": r_script,
        "SQL (Cleaned & Masked)": sql_script,
        "Power BI DAX (Masked CSV)": dax_script,
    }