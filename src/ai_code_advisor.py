from __future__ import annotations

from typing import Dict, List, Optional
import pandas as pd


def generate_discipline_scripts(
    approach: str,
    user_ask: str,
    table_name: str,
    sql_prefix: str,
    dataset_label: str,
    num_col: Optional[str],
    cat_col: Optional[str],
    columns: List[str],
) -> Dict[str, str]:
    """Generate Python, R, Power BI DAX, and SQL scripts tailored to the selected approach and ask."""
    safe_table = f"{sql_prefix}{table_name}" if sql_prefix else table_name
    num_c = num_col or (columns[0] if columns else "metric_value")
    cat_c = cat_col or (columns[0] if columns else "segment")
    ask_clean = user_ask.strip() if user_ask and user_ask.strip() else f"Optimize {num_c} by {cat_c} with strong privacy controls."

    if approach == "People Analytics":
        python_script = f"""import pandas as pd
import numpy as np

# People Analytics Pipeline | Source: {dataset_label} | Ask: {ask_clean}
df = pd.read_csv("{table_name}_sanitized_fake.csv") if "{dataset_label}".startswith("Sanitized") else pd.read_csv("{table_name}_cleaned_real.csv")

if "{cat_c}" in df.columns and "{num_c}" in df.columns:
    cohort_summary = (
        df.groupby("{cat_c}", dropna=False)["{num_c}"]
        .agg(headcount_or_rows="count", mean_load="mean", median_load="median", p90_load=lambda s: np.nanpercentile(s.dropna(), 90) if len(s.dropna()) else np.nan, max_load="max")
        .round(2)
    )
    overall_mean = cohort_summary["mean_load"].mean()
    cohort_summary["load_index_vs_avg"] = (cohort_summary["mean_load"] / max(overall_mean, 1e-6)).round(2)
    print(cohort_summary.sort_values("mean_load", ascending=False))
"""

        r_script = f"""library(dplyr)
library(readr)

# People Analytics R Script | Source: {dataset_label} | Ask: {ask_clean}
df <- read_csv("{table_name}_sanitized_fake.csv", show_col_types = FALSE)

if (all(c("{cat_c}", "{num_c}") %in% names(df))) {{
  workforce_tbl <- df %>%
    group_by(.data[["{cat_c}"]]) %>%
    summarise(
      records = n(),
      avg_val = round(mean(.data[["{num_c}"]], na.rm = TRUE), 2),
      sd_val = round(sd(.data[["{num_c}"]], na.rm = TRUE), 2),
      .groups = "drop"
    ) %>%
    mutate(workload_ratio_to_max = round(avg_val / max(avg_val, na.rm = TRUE), 2)) %>%
    arrange(desc(avg_val))

  print(workforce_tbl)
}}
"""

        dax_script = f"""// People Analytics DAX Measures | Table: '{safe_table}' | Ask: {ask_clean}
Avg {num_c} per Record = AVERAGE('{safe_table}'[{num_c}])

Total {num_c} Load = SUM('{safe_table}'[{num_c}])

{cat_c} Workload Share % =
DIVIDE(
    SUM('{safe_table}'[{num_c}]),
    CALCULATE(SUM('{safe_table}'[{num_c}]), ALL('{safe_table}'[{cat_c}]))
)
"""

        sql_script = f"""-- People Analytics Cohort & Overtime/Workload Concentration SQL
-- Ask: {ask_clean}
SELECT
    COALESCE(CAST("{cat_c}" AS VARCHAR), 'Unassigned') AS workforce_group,
    COUNT(*) AS record_count,
    ROUND(AVG(CAST("{num_c}" AS DOUBLE PRECISION))::numeric, 2) AS avg_metric,
    ROUND(SUM(CAST("{num_c}" AS DOUBLE PRECISION))::numeric, 2) AS total_metric
FROM {safe_table}
GROUP BY 1
ORDER BY total_metric DESC;
"""

    elif approach == "Data Science":
        python_script = f"""import pandas as pd
import numpy as np

# Data Science Feature & Modeling Prep | Source: {dataset_label} | Ask: {ask_clean}
df = pd.read_csv("{table_name}_sanitized_fake.csv") if "{dataset_label}".startswith("Sanitized") else pd.read_csv("{table_name}_cleaned_real.csv")

num_df = df.select_dtypes(include=[np.number]).copy()
print("Numeric columns:", list(num_df.columns))
print(num_df.describe().T[["count", "mean", "std", "min", "50%", "max"]].round(2))

if "{cat_c}" in df.columns and "{num_c}" in df.columns:
    z_scores = (df["{num_c}"] - df["{num_c}"].mean()) / max(df["{num_c}"].std(ddof=1), 1e-6)
    df["metric_zscore"] = z_scores.round(2)
    print(df[[c for c in ["{cat_c}", "{num_c}", "metric_zscore"] if c in df.columns]].head(10))
"""

        r_script = f"""library(dplyr)
library(readr)

# Data Science Statistical Prep in R | Source: {dataset_label} | Ask: {ask_clean}
df <- read_csv("{table_name}_sanitized_fake.csv", show_col_types = FALSE)

if ("{num_c}" %in% names(df)) {{
  ds_clean <- df %>%
    mutate(
      z_metric = as.numeric(scale(.data[["{num_c}"]])),
      outlier_flag = abs(z_metric) > 2
    )
  print(summary(ds_clean$z_metric))
  print(table(ds_clean$outlier_flag, useNA = "ifany"))
}}
"""

        dax_script = f"""// Data Science KPIs & Variance Measures | Table: '{safe_table}' | Ask: {ask_clean}
{num_c} Std Dev = STDEV.S('{safe_table}'[{num_c}])

{num_c} Median = MEDIAN('{safe_table}'[{num_c}])

{num_c} Variance vs Mean =
AVERAGE('{safe_table}'[{num_c}]) - CALCULATE(AVERAGE('{safe_table}'[{num_c}]), ALL('{safe_table}'))
"""

        sql_script = f"""-- Data Science Distribution & Outlier Screening SQL
-- Ask: {ask_clean}
WITH stats AS (
    SELECT
        AVG(CAST("{num_c}" AS DOUBLE PRECISION)) AS mu,
        STDDEV_POP(CAST("{num_c}" AS DOUBLE PRECISION)) AS sigma
    FROM {safe_table}
    WHERE "{num_c}" IS NOT NULL
)
SELECT
    t.*,
    ROUND(((CAST(t."{num_c}" AS DOUBLE PRECISION) - s.mu) / NULLIF(s.sigma, 0))::numeric, 2) AS z_score
FROM {safe_table} t
CROSS JOIN stats s;
"""

    else:
        # Management Consulting (PEST, RICE, BCG, Blue Ocean) or All Approaches
        python_script = f"""import pandas as pd
import numpy as np

# Management Consulting (BCG & RICE Helper) | Source: {dataset_label} | Ask: {ask_clean}
df = pd.read_csv("{table_name}_sanitized_fake.csv") if "{dataset_label}".startswith("Sanitized") else pd.read_csv("{table_name}_cleaned_real.csv")

if "{cat_c}" in df.columns and "{num_c}" in df.columns:
    bcg = (
        df.groupby("{cat_c}", dropna=False)["{num_c}"]
        .agg(volume="count", avg_value="mean", total_value="sum")
        .dropna()
    )
    vol_med = bcg["volume"].median()
    val_med = bcg["avg_value"].median()
    bcg["bcg_quadrant"] = np.where(
        (bcg["volume"] >= vol_med) & (bcg["avg_value"] >= val_med), "Star",
        np.where((bcg["volume"] >= vol_med) & (bcg["avg_value"] < val_med), "Cash Cow / Volume",
        np.where((bcg["volume"] < vol_med) & (bcg["avg_value"] >= val_med), "Question Mark / Niche", "Dog / Review"))
    )
    print(bcg.round(2))
"""

        r_script = f"""library(dplyr)
library(readr)

# Management Consulting BCG & Segment Ranking in R | Source: {dataset_label} | Ask: {ask_clean}
df <- read_csv("{table_name}_sanitized_fake.csv", show_col_types = FALSE)

if (all(c("{cat_c}", "{num_c}") %in% names(df))) {{
  bcg_tbl <- df %>%
    group_by(.data[["{cat_c}"]]) %>%
    summarise(
      volume = n(),
      avg_val = mean(.data[["{num_c}"]], na.rm = TRUE),
      tot_val = sum(.data[["{num_c}"]], na.rm = TRUE),
      .groups = "drop"
    ) %>%
    mutate(
      quadrant = case_when(
        volume >= median(volume) & avg_val >= median(avg_val) ~ "Star",
        volume >= median(volume) & avg_val <  median(avg_val) ~ "Cash Cow / Volume",
        volume <  median(volume) & avg_val >= median(avg_val) ~ "Question Mark / Niche",
        TRUE ~ "Dog / Review"
      )
    ) %>%
    arrange(desc(tot_val))

  print(bcg_tbl)
}}
"""

        dax_script = f"""// Management Consulting Executive Measures | Table: '{safe_table}' | Ask: {ask_clean}
Executive Total {num_c} = SUM('{safe_table}'[{num_c}])

Segment Avg {num_c} = AVERAGE('{safe_table}'[{num_c}])

Portfolio Avg {num_c} = CALCULATE(AVERAGE('{safe_table}'[{num_c}]), ALL('{safe_table}'))
"""

        sql_script = f"""-- Management Consulting Segment Contribution & Pareto SQL
-- Ask: {ask_clean}
SELECT
    COALESCE(CAST("{cat_c}" AS VARCHAR), 'Unassigned') AS segment_name,
    COUNT(*) AS record_volume,
    ROUND(AVG(CAST("{num_c}" AS DOUBLE PRECISION))::numeric, 2) AS avg_metric,
    ROUND(SUM(CAST("{num_c}" AS DOUBLE PRECISION))::numeric, 2) AS total_metric,
    ROUND((100.0 * SUM(CAST("{num_c}" AS DOUBLE PRECISION)) / NULLIF(SUM(SUM(CAST("{num_c}" AS DOUBLE PRECISION))) OVER (), 0))::numeric, 1) AS pct_share
FROM {safe_table}
GROUP BY 1
ORDER BY total_metric DESC;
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
    user_ask: str,
    df: pd.DataFrame,
    table_name: str,
    sql_prefix: str,
    dataset_label: str,
    num_col: Optional[str],
    cat_col: Optional[str],
) -> str:
    """Build a structured response combining privacy awareness, discipline approach, and runnable code."""
    is_fake = dataset_label.startswith("Sanitized")
    privacy_note = (
        "Using **Sanitized Fake Data** (safe for external AI prompts and sharing)."
        if is_fake
        else "Using **Cleaned Real Data** (keep restricted to secure/local workflows; switch to Sanitized Fake Data for external AI)."
    )
    combined_ask = user_ask.strip() if user_ask and user_ask.strip() else prompt
    scripts = generate_discipline_scripts(
        approach=approach,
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
        f"**Approach:** {approach} | **Ask:** {combined_ask}\n\n"
        f"### Recommended SQL\n```sql\n{scripts['SQL']}\n```\n\n"
        f"### Recommended Python\n```python\n{scripts['Python']}\n```\n\n"
        f"### Recommended R\n```r\n{scripts['R']}\n```\n\n"
        f"### Recommended Power BI (DAX)\n```dax\n{scripts['Power BI (DAX)']}\n```"
    )