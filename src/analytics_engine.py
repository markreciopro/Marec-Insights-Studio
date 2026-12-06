from __future__ import annotations

from typing import Dict, List, Optional
import pandas as pd


def _dataset_stats(df: pd.DataFrame, num_col: Optional[str], cat_col: Optional[str]) -> Dict[str, object]:
    rows_n = len(df)
    missing_pct = round(float(df.isna().mean().mean() * 100), 1) if rows_n else 0.0
    top_seg = "N/A"
    bot_seg = "N/A"
    top_mean = 0.0
    bot_mean = 0.0
    overall_mean = 0.0
    overall_std = 0.0

    if num_col and num_col in df.columns:
        s = pd.to_numeric(df[num_col], errors="coerce").dropna()
        if not s.empty:
            overall_mean = round(float(s.mean()), 2)
            overall_std = round(float(s.std(ddof=1)), 2) if len(s) > 1 else 0.0

    if cat_col and num_col and cat_col in df.columns and num_col in df.columns:
        grp = df.groupby(cat_col, dropna=False)[num_col].mean().sort_values(ascending=False)
        if not grp.empty:
            top_seg = str(grp.index[0])
            top_mean = round(float(grp.iloc[0]), 2)
            bot_seg = str(grp.index[-1])
            bot_mean = round(float(grp.iloc[-1]), 2)

    return {
        "rows": rows_n,
        "cols": len(df.columns),
        "missing_pct": missing_pct,
        "top_seg": top_seg,
        "bot_seg": bot_seg,
        "top_mean": top_mean,
        "bot_mean": bot_mean,
        "overall_mean": overall_mean,
        "overall_std": overall_std,
    }


def extract_discipline_insights(
    active_df: pd.DataFrame,
    dataset_label: str,
    pii_cols: List[str],
    num_col: Optional[str],
    cat_col: Optional[str],
    is_masked: bool,
) -> Dict[str, List[Dict[str, str]]]:
    """
    Generate structured insights and recommendations tailored to the active dataset
    (Cleaned Raw vs. Masked) across Management Consulting (PEST, RICE, BCG, Blue Ocean),
    People Analytics, and Data Science.
    """
    st_info = _dataset_stats(active_df, num_col, cat_col)
    metric_label = num_col or "selected metric"
    seg_label = cat_col or "segment"
    handling_rule = (
        "Safe for AI prompts, external collaborators, and shared reporting; pair with local crosswalk only when re-ID is authorized."
        if is_masked
        else "Contains unmasked/cleaned raw fields—keep in local/restricted environments and avoid pasting into external AI tools."
    )

    consulting_items = [
        {
            "Active Dataset": dataset_label,
            "Framework": "PEST",
            "Insight": f"[{dataset_label}] {st_info['rows']} rows × {st_info['cols']} cols ({st_info['missing_pct']}% missing) under evolving wage, scheduling, and data-privacy expectations.",
            "Recommended Next Step": handling_rule,
        },
        {
            "Active Dataset": dataset_label,
            "Framework": "RICE",
            "Insight": f"[{dataset_label}] {len(pii_cols)} PII/ID column(s) tracked; '{st_info['top_seg']}' leads '{metric_label}' at {st_info['top_mean']} vs. '{st_info['bot_seg']}' at {st_info['bot_mean']}.",
            "Recommended Next Step": "Rank operational fixes by (Reach × Impact × Confidence) / Effort so quick-win schedule/process improvements ship first.",
        },
        {
            "Active Dataset": dataset_label,
            "Framework": "BCG Matrix",
            "Insight": f"[{dataset_label}] '{seg_label}' spread runs from {st_info['bot_mean']} ('{st_info['bot_seg']}') to {st_info['top_mean']} ('{st_info['top_seg']}').",
            "Recommended Next Step": "Protect high-return 'Cash Cows', resource high-growth 'Stars', pilot 'Question Marks', and trim 'Dogs'.",
        },
        {
            "Active Dataset": dataset_label,
            "Framework": "Blue Ocean (ERRC)",
            "Insight": f"[{dataset_label}] Opportunities exist to eliminate manual rework and raise cross-team agility.",
            "Recommended Next Step": "Eliminate manual spreadsheet patching & risky raw-data sharing; raise cross-training & schedule clarity ('Revenue up, labor down.').",
        },
    ]

    people_items = [
        {
            "Active Dataset": dataset_label,
            "Focus Area": "Workload & Overtime / Activity",
            "Insight": f"[{dataset_label}] '{metric_label}' mean is {st_info['overall_mean']} (SD={st_info['overall_std']}), highest in '{st_info['top_seg']}' ({st_info['top_mean']}).",
            "Recommended Next Step": (
                "Audit individual/record-level spikes locally for manager check-ins and fatigue prevention."
                if not is_masked
                else "Compare department/group averages and tokenized cohort trends safely across leadership views."
            ),
        },
        {
            "Active Dataset": dataset_label,
            "Focus Area": "Cross-Training & Retention",
            "Insight": f"[{dataset_label}] Gap between '{st_info['top_seg']}' ({st_info['top_mean']}) and '{st_info['bot_seg']}' ({st_info['bot_mean']}) highlights capacity imbalance.",
            "Recommended Next Step": "Build cross-trained float pools across peak/off-peak segments to stabilize coverage and retention.",
        },
    ]

    data_science_items = [
        {
            "Active Dataset": dataset_label,
            "Focus Area": "Data Readiness & Integrity",
            "Insight": f"[{dataset_label}] {st_info['rows']} clean records with {st_info['missing_pct']}% average cell missingness.",
            "Recommended Next Step": (
                "Run exact type enforcement, outlier checks, and baseline statistical/ML training in local Python/R."
                if not is_masked
                else "Verify group aggregations and model features on masked/noisy columns before scaling pipelines."
            ),
        },
        {
            "Active Dataset": dataset_label,
            "Focus Area": "Model & Pipeline Execution",
            "Insight": f"[{dataset_label}] Ready for segment forecasting, regression/driver testing, and Power BI KPI modeling on '{metric_label}'.",
            "Recommended Next Step": "Use the generated Python, R, SQL, and DAX scripts in the Runnable Scripts tab against this exact dataset.",
        },
    ]

    return {
        "Management Consulting (PEST, RICE, BCG, Blue Ocean)": consulting_items,
        "People Analytics": people_items,
        "Data Science": data_science_items,
    }


def generate_runnable_scripts(
    target_mode: str,
    pii_cols: List[str],
    num_col: Optional[str],
    cat_col: Optional[str],
) -> Dict[str, str]:
    """
    Generate executable code scripts for:
      - 'Cleaned Raw CSV' -> marec_insights_cleaned_raw.csv
      - 'Masked CSV' -> marec_insights_masked_dataset.csv
      - 'Both CSVs Together' -> both files
    """
    safe_num = num_col or "overtime_hours"
    safe_cat = cat_col or "department"
    pii_py = repr(pii_cols)
    pii_r = ", ".join(f'"{c}"' for c in pii_cols) if pii_cols else '"full_name", "email"'

    if target_mode == "Cleaned Raw CSV":
        py_code = f"""import pandas as pd

df = pd.read_csv("marec_insights_cleaned_raw.csv")
print("Cleaned Raw shape:", df.shape)
print("Missing %:\\n", (df.isna().mean() * 100).round(2))

if "{safe_cat}" in df.columns and "{safe_num}" in df.columns:
    summary = (
        df.groupby("{safe_cat}", dropna=False)["{safe_num}"]
        .agg(count="count", mean="mean", sum="sum")
        .sort_values("sum", ascending=False)
    )
    print(summary.round(2))
"""
        r_code = f"""library(dplyr)
library(readr)

df <- read_csv("marec_insights_cleaned_raw.csv", show_col_types = FALSE)
glimpse(df)

if (all(c("{safe_cat}", "{safe_num}") %in% names(df))) {{
  tbl <- df %>%
    group_by(.data[["{safe_cat}"]]) %>%
    summarise(
      n = n(),
      mean_val = mean(.data[["{safe_num}"]], na.rm = TRUE),
      total_val = sum(.data[["{safe_num}"]], na.rm = TRUE),
      .groups = "drop"
    ) %>%
    arrange(desc(total_val))
  print(tbl)
}}
"""
        sql_code = f"""-- Query table loaded from marec_insights_cleaned_raw.csv
SELECT
    COALESCE(CAST("{safe_cat}" AS VARCHAR), 'Unassigned') AS segment_group,
    COUNT(*) AS record_count,
    ROUND(AVG(CAST("{safe_num}" AS DOUBLE PRECISION))::numeric, 2) AS avg_metric,
    ROUND(SUM(CAST("{safe_num}" AS DOUBLE PRECISION))::numeric, 2) AS total_metric
FROM marec_insights_cleaned_raw
GROUP BY 1
ORDER BY total_metric DESC;
"""
        dax_code = f"""// Load marec_insights_cleaned_raw.csv in local Power BI only
Cleaned Total {safe_num} = SUM('marec_insights_cleaned_raw'[{safe_num}])
Cleaned Avg {safe_num} = AVERAGE('marec_insights_cleaned_raw'[{safe_num}])
"""

    elif target_mode == "Masked CSV":
        py_code = f"""import pandas as pd

df = pd.read_csv("marec_insights_masked_dataset.csv")
pii_cols = {pii_py}
print("Masked shape:", df.shape)
print("PII columns checked:", [c for c in pii_cols if c in df.columns])

if "{safe_cat}" in df.columns and "{safe_num}" in df.columns:
    summary = (
        df.groupby("{safe_cat}", dropna=False)["{safe_num}"]
        .agg(count="count", mean="mean", sum="sum")
        .sort_values("sum", ascending=False)
    )
    print(summary.round(2))
"""
        r_code = f"""library(dplyr)
library(readr)

df <- read_csv("marec_insights_masked_dataset.csv", show_col_types = FALSE)
safe_df <- df %>% select(-any_of(c({pii_r})))

if (all(c("{safe_cat}", "{safe_num}") %in% names(safe_df))) {{
  tbl <- safe_df %>%
    group_by(.data[["{safe_cat}"]]) %>%
    summarise(
      n = n(),
      mean_val = mean(.data[["{safe_num}"]], na.rm = TRUE),
      total_val = sum(.data[["{safe_num}"]], na.rm = TRUE),
      .groups = "drop"
    ) %>%
    arrange(desc(total_val))
  print(tbl)
}}
"""
        sql_code = f"""-- Query table loaded from marec_insights_masked_dataset.csv
SELECT
    COALESCE(CAST("{safe_cat}" AS VARCHAR), 'Unassigned') AS segment_group,
    COUNT(*) AS record_count,
    ROUND(AVG(CAST("{safe_num}" AS DOUBLE PRECISION))::numeric, 2) AS avg_metric,
    ROUND(SUM(CAST("{safe_num}" AS DOUBLE PRECISION))::numeric, 2) AS total_metric
FROM marec_insights_masked_dataset
GROUP BY 1
ORDER BY total_metric DESC;
"""
        dax_code = f"""// Load marec_insights_masked_dataset.csv for shared/AI-safe Power BI reporting
Masked Total {safe_num} = SUM('marec_insights_masked_dataset'[{safe_num}])
Masked Avg {safe_num} = AVERAGE('marec_insights_masked_dataset'[{safe_num}])
Masked Share % =
DIVIDE(
    SUM('marec_insights_masked_dataset'[{safe_num}]),
    CALCULATE(SUM('marec_insights_masked_dataset'[{safe_num}]), ALL('marec_insights_masked_dataset'[{safe_cat}]))
)
"""

    else:
        py_code = f"""import pandas as pd

cleaned_df = pd.read_csv("marec_insights_cleaned_raw.csv")
masked_df  = pd.read_csv("marec_insights_masked_dataset.csv")

print("Cleaned Raw shape:", cleaned_df.shape)
print("Masked shape:     ", masked_df.shape)

if "{safe_cat}" in masked_df.columns and "{safe_num}" in masked_df.columns:
    comp = pd.DataFrame({{
        "cleaned_mean": cleaned_df.groupby("{safe_cat}", dropna=False)["{safe_num}"].mean(),
        "masked_mean":  masked_df.groupby("{safe_cat}", dropna=False)["{safe_num}"].mean(),
    }}).round(2)
    print(comp)
"""
        r_code = f"""library(dplyr)
library(readr)

cleaned_df <- read_csv("marec_insights_cleaned_raw.csv", show_col_types = FALSE)
masked_df  <- read_csv("marec_insights_masked_dataset.csv", show_col_types = FALSE)

cat("Cleaned rows:", nrow(cleaned_df), "| Masked rows:", nrow(masked_df), "\\n")
"""
        sql_code = f"""-- Compare cleaned raw vs. masked aggregates
SELECT 'cleaned_raw' AS source_file, COUNT(*) AS row_cnt FROM marec_insights_cleaned_raw
UNION ALL
SELECT 'masked_dataset' AS source_file, COUNT(*) AS row_cnt FROM marec_insights_masked_dataset;
"""
        dax_code = f"""// Use Masked table for shared reports & Cleaned Raw table only in restricted local models
Total {safe_num} (Masked) = SUM('marec_insights_masked_dataset'[{safe_num}])
Total {safe_num} (Cleaned Raw) = SUM('marec_insights_cleaned_raw'[{safe_num}])
"""

    return {
        "Python": py_code,
        "R": r_code,
        "SQL": sql_code,
        "Power BI (DAX)": dax_code,
    }