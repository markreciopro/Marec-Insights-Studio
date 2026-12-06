from __future__ import annotations

from typing import Dict, List, Optional
import pandas as pd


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
    """Generate Python, R, Power BI DAX, SQL, and Tableau scripts aligned with MAREC's 5-phase approach."""
    safe_table = f"{sql_prefix}{table_name}" if sql_prefix else table_name
    num_c = num_col or (columns[0] if columns else "metric_value")
    cat_c = cat_col or (columns[0] if columns else "segment")
    ask_clean = user_ask.strip() if user_ask and user_ask.strip() else f"Evaluate {num_c} across {cat_c} and separate signal from noise."

    if approach == "HR Analytics (What is happening)":
        python_script = f"""import pandas as pd

# MAREC Insights — HR Analytics (Define metric once, baseline, benchmark & scorecard)
# Phase Focus: {phase_focus} | Ask: {ask_clean}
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

# MAREC Insights — HR Analytics Baseline & Benchmark in R
# Phase Focus: {phase_focus} | Ask: {ask_clean}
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
    mutate(share_pct = round(100 * total_metric / sum(total_metric, na.rm = TRUE), 1)) %>%
    arrange(desc(total_metric))
  print(hr_scorecard)
}}
"""

        dax_script = f"""// MAREC Insights — HR Analytics Scorecard Measures ('{safe_table}')
// Phase Focus: {phase_focus} | Ask: {ask_clean}
Baseline {num_c} = AVERAGE('{safe_table}'[{num_c}])

Total {num_c} = SUM('{safe_table}'[{num_c}])

{cat_c} Share % =
DIVIDE(
    SUM('{safe_table}'[{num_c}]),
    CALCULATE(SUM('{safe_table}'[{num_c}]), ALL('{safe_table}'[{cat_c}]))
)
"""

        tableau_script = f"""// Tableau Calculated Fields & View Setup ('{safe_table}')
// Phase Focus: {phase_focus} | Ask: {ask_clean}

// [Total {num_c}]
SUM([{num_c}])

// [Avg {num_c}]
AVG([{num_c}])

// [% Share of Total {num_c}]
SUM([{num_c}]) / TOTAL(SUM([{num_c}]))

// View Setup: Place [{cat_c}] on Rows, [% Share of Total {num_c}] on Columns, sort descending.
"""

        sql_script = f"""-- MAREC Insights — HR Analytics Baseline & Scorecard SQL
-- Phase Focus: {phase_focus} | Ask: {ask_clean}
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
from scipy import stats

# MAREC Insights — People Analytics & Data Science (Hypothesis test, signal vs noise, fairness & drift)
# Phase Focus: {phase_focus} | Ask: {ask_clean}
df = pd.read_csv("{table_name}_sanitized_fake.csv") if "{dataset_label}".startswith("Sanitized") else pd.read_csv("{table_name}_cleaned_real.csv")

if "{cat_c}" in df.columns and "{num_c}" in df.columns:
    clean_sub = df[["{cat_c}", "{num_c}"]].dropna()
    groups = [g["{num_c}"].values for _, g in clean_sub.groupby("{cat_c}") if len(g) >= 2]
    if len(groups) >= 2:
        f_stat, p_val = stats.f_oneway(*groups)
        print(f"ANOVA across {cat_c}: F={{f_stat:.3f}}, p={{p_val:.4f}} (p < 0.05 signals real segment difference vs noise)")

    summary = (
        clean_sub.groupby("{cat_c}")["{num_c}"]
        .agg(n="count", mean="mean", std="std", p90=lambda s: np.percentile(s, 90))
        .round(2)
    )
    summary["fairness_parity_ratio"] = (summary["mean"] / max(summary["mean"].median(), 1e-6)).round(2)
    print(summary)
"""

        r_script = f"""library(dplyr)
library(readr)

# MAREC Insights — People Analytics Hypothesis Testing & Fairness Check in R
# Phase Focus: {phase_focus} | Ask: {ask_clean}
df <- read_csv("{table_name}_sanitized_fake.csv", show_col_types = FALSE)

if (all(c("{cat_c}", "{num_c}") %in% names(df))) {{
  fit <- aov(df[["{num_c}"]] ~ as.factor(df[["{cat_c}"]]))
  print(summary(fit))

  parity_tbl <- df %>%
    group_by(.data[["{cat_c}"]]) %>%
    summarise(
      n = n(),
      mean_val = round(mean(.data[["{num_c}"]], na.rm = TRUE), 2),
      sd_val = round(sd(.data[["{num_c}"]], na.rm = TRUE), 2),
      .groups = "drop"
    ) %>%
    mutate(parity_vs_median = round(mean_val / median(mean_val, na.rm = TRUE), 2))
  print(parity_tbl)
}}
"""

        dax_script = f"""// MAREC Insights — People Analytics & Data Science Variance / Drift Measures ('{safe_table}')
// Phase Focus: {phase_focus} | Ask: {ask_clean}
{num_c} Std Dev = STDEV.S('{safe_table}'[{num_c}])

{num_c} Z-Score vs Portfolio =
DIVIDE(
    AVERAGE('{safe_table}'[{num_c}]) - CALCULATE(AVERAGE('{safe_table}'[{num_c}]), ALL('{safe_table}')),
    CALCULATE(STDEV.S('{safe_table}'[{num_c}]), ALL('{safe_table}'))
)

Fairness Parity Ratio =
DIVIDE(
    AVERAGE('{safe_table}'[{num_c}]),
    CALCULATE(MEDIAN('{safe_table}'[{num_c}]), ALL('{safe_table}'))
)
"""

        tableau_script = f"""// Tableau Calculated Fields for Variance, Parity & Drift ('{safe_table}')
// Phase Focus: {phase_focus} | Ask: {ask_clean}

// [Portfolio Avg {num_c}]
{{ FIXED : AVG([{num_c}]) }}

// [Variance vs Portfolio Avg]
AVG([{num_c}]) - {{ FIXED : AVG([{num_c}]) }}

// [Segment Parity Index]
AVG([{num_c}]) / {{ FIXED : MEDIAN([{num_c}]) }}

// View Setup: Box-and-whisker plot of [{num_c}] by [{cat_c}] with reference line for [Portfolio Avg {num_c}].
"""

        sql_script = f"""-- MAREC Insights — People Analytics & Data Science Signal-vs-Noise & Fairness SQL
-- Phase Focus: {phase_focus} | Ask: {ask_clean}
WITH portfolio AS (
    SELECT
        AVG(CAST("{num_c}" AS DOUBLE PRECISION)) AS mu,
        STDDEV_POP(CAST("{num_c}" AS DOUBLE PRECISION)) AS sigma
    FROM {safe_table}
    WHERE "{num_c}" IS NOT NULL
)
SELECT
    COALESCE(CAST(t."{cat_c}" AS VARCHAR), 'Unassigned') AS segment_name,
    COUNT(*) AS n_records,
    ROUND(AVG(CAST(t."{num_c}" AS DOUBLE PRECISION))::numeric, 2) AS segment_mean,
    ROUND(((AVG(CAST(t."{num_c}" AS DOUBLE PRECISION)) - MAX(p.mu)) / NULLIF(MAX(p.sigma), 0))::numeric, 2) AS z_diff_from_portfolio
FROM {safe_table} t
CROSS JOIN portfolio p
GROUP BY 1
ORDER BY segment_mean DESC;
"""

    else:
        python_script = f"""import pandas as pd
import numpy as np

# MAREC Insights — Management Consulting (BCG Matrix, VRIN, Blue Ocean & RICE Decision Model)
# Phase Focus: {phase_focus} | Ask: {ask_clean}
df = pd.read_csv("{table_name}_sanitized_fake.csv") if "{dataset_label}".startswith("Sanitized") else pd.read_csv("{table_name}_cleaned_real.csv")

if "{cat_c}" in df.columns and "{num_c}" in df.columns:
    bcg = (
        df.groupby("{cat_c}", dropna=False)["{num_c}"]
        .agg(volume="count", avg_metric="mean", total_metric="sum")
        .dropna()
    )
    vol_med = bcg["volume"].median()
    val_med = bcg["avg_metric"].median()
    bcg["bcg_quadrant"] = np.where(
        (bcg["volume"] >= vol_med) & (bcg["avg_metric"] >= val_med), "Star (Invest & Scale)",
        np.where((bcg["volume"] >= vol_med) & (bcg["avg_metric"] < val_med), "Cash Cow (Protect Efficiency)",
        np.where((bcg["volume"] < vol_med) & (bcg["avg_metric"] >= val_med), "Question Mark (Test Hypothesis)", "Dog (ERRC Redesign)"))
    )
    print(bcg.round(2))
"""

        r_script = f"""library(dplyr)
library(readr)

# MAREC Insights — Management Consulting BCG & Decision Ranking in R
# Phase Focus: {phase_focus} | Ask: {ask_clean}
df <- read_csv("{table_name}_sanitized_fake.csv", show_col_types = FALSE)

if (all(c("{cat_c}", "{num_c}") %in% names(df))) {{
  decision_tbl <- df %>%
    group_by(.data[["{cat_c}"]]) %>%
    summarise(
      volume = n(),
      avg_metric = mean(.data[["{num_c}"]], na.rm = TRUE),
      total_metric = sum(.data[["{num_c}"]], na.rm = TRUE),
      .groups = "drop"
    ) %>%
    mutate(
      bcg_position = case_when(
        volume >= median(volume) & avg_metric >= median(avg_metric) ~ "Star",
        volume >= median(volume) & avg_metric <  median(avg_metric) ~ "Cash Cow",
        volume <  median(volume) & avg_metric >= median(avg_metric) ~ "Question Mark",
        TRUE ~ "Dog"
      )
    ) %>%
    arrange(desc(total_metric))
  print(decision_tbl)
}}
"""

        dax_script = f"""// MAREC Insights — Executive Consulting Decision Measures ('{safe_table}')
// Phase Focus: {phase_focus} | Ask: {ask_clean}
Executive Total {num_c} = SUM('{safe_table}'[{num_c}])

Segment Mean {num_c} = AVERAGE('{safe_table}'[{num_c}])

Lift vs Portfolio Benchmark =
AVERAGE('{safe_table}'[{num_c}]) - CALCULATE(AVERAGE('{safe_table}'[{num_c}]), ALL('{safe_table}'))
"""

        tableau_script = f"""// Tableau Calculated Fields for BCG / Decision Portfolio ('{safe_table}')
// Phase Focus: {phase_focus} | Ask: {ask_clean}

// [Segment Volume]
{{ FIXED [{cat_c}] : COUNT([Number of Records]) }}

// [Segment Avg {num_c}]
{{ FIXED [{cat_c}] : AVG([{num_c}]) }}

// [Lift vs Portfolio Avg]
AVG([{num_c}]) - {{ FIXED : AVG([{num_c}]) }}

// View Setup: Scatter/quadrant of [Segment Volume] (Columns) vs [Segment Avg {num_c}] (Rows) colored by [{cat_c}].
"""

        sql_script = f"""-- MAREC Insights — Management Consulting Portfolio & Decision SQL
-- Phase Focus: {phase_focus} | Ask: {ask_clean}
SELECT
    COALESCE(CAST("{cat_c}" AS VARCHAR), 'Unassigned') AS segment_name,
    COUNT(*) AS volume,
    ROUND(AVG(CAST("{num_c}" AS DOUBLE PRECISION))::numeric, 2) AS avg_metric,
    ROUND(SUM(CAST("{num_c}" AS DOUBLE PRECISION))::numeric, 2) AS total_metric,
    ROUND((100.0 * SUM(CAST("{num_c}" AS DOUBLE PRECISION)) / NULLIF(SUM(SUM(CAST("{num_c}" AS DOUBLE PRECISION))) OVER (), 0))::numeric, 1) AS contribution_pct
FROM {safe_table}
GROUP BY 1
ORDER BY total_metric DESC;
"""

    return {
        "Python": python_script,
        "R": r_script,
        "Power BI (DAX)": dax_script,
        "Tableau": tableau_script,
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
    """Combine MAREC 5-phase methodology, privacy governance, and runnable Python/R/Power BI/Tableau/SQL scripts."""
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
        f"### Recommended Power BI (DAX)\n```dax\n{scripts['Power BI (DAX)']}\n```\n\n"
        f"### Recommended Tableau\n```text\n{scripts['Tableau']}\n```"
    )