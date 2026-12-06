from __future__ import annotations

from typing import List, Optional
import pandas as pd


def build_insights_and_recommendations(
    cleaned_df: pd.DataFrame,
    masked_df: pd.DataFrame,
    pii_cols: List[str],
) -> List[dict]:
    """Generate structured insights and consulting recommendations from the active dataset."""
    recs: List[dict] = []
    num_cols = list(cleaned_df.select_dtypes(include=["number"]).columns)
    cat_cols = [c for c in cleaned_df.columns if c not in num_cols and c not in pii_cols]

    missing_pct = round(float(cleaned_df.isna().mean().mean() * 100), 1) if not cleaned_df.empty else 0.0
    recs.append(
        {
            "Framework": "RICE (Data Readiness)",
            "Finding": f"Dataset has {len(cleaned_df)} clean rows, {len(pii_cols)} PII/ID columns masked, and {missing_pct}% average cell missingness.",
            "Recommendation": "Use the Masked CSV for AI chat/LLM analysis and retain the local crosswalk only for authorized HR/ops re-identification.",
        }
    )

    if cat_cols and num_cols:
        grp_col = cat_cols[0]
        val_col = num_cols[0]
        grouped = masked_df.groupby(grp_col, dropna=False)[val_col].mean().sort_values(ascending=False)
        if not grouped.empty:
            top_seg = str(grouped.index[0])
            top_val = round(float(grouped.iloc[0]), 2)
            bot_seg = str(grouped.index[-1])
            bot_val = round(float(grouped.iloc[-1]), 2)
            recs.append(
                {
                    "Framework": "BCG Portfolio & Shift Balance",
                    "Finding": f"Highest mean '{val_col}' by '{grp_col}' is '{top_seg}' ({top_val}) vs. '{bot_seg}' ({bot_val}).",
                    "Recommendation": f"Rebalance peak coverage toward '{top_seg}' with cross-trained float staff instead of unbudgeted overtime, and test targeted pilots in '{bot_seg}'.",
                }
            )

    recs.append(
        {
            "Framework": "PEST & Blue Ocean (ERRC)",
            "Finding": "Labor cost pressure, schedule expectations, and AI governance rules require transparent workforce metrics.",
            "Recommendation": "Eliminate manual spreadsheet juggling and unmasked PII sharing; raise schedule predictability and cross-functional skills to drive 'Revenue up, labor down.'",
        }
    )
    return recs


def generate_code_snippets(
    df: pd.DataFrame,
    pii_cols: List[str],
    num_col: Optional[str],
    cat_col: Optional[str],
) -> dict:
    """Return Python, R, Power BI DAX, and SQL snippets aligned with active columns."""
    safe_num = num_col or "overtime_hours"
    safe_cat = cat_col or "department"
    pii_list_py = repr(pii_cols)
    pii_list_r = ", ".join(f'"{c}"' for c in pii_cols) if pii_cols else '"full_name", "email"'

    python_code = f"""import hashlib
import hmac
import pandas as pd

df = pd.read_csv("marec_insights_cleaned_dataset.csv")
pii_cols = {pii_list_py}
salt = b"marec-local-salt-2026"

for col in pii_cols:
    if col in df.columns:
        df[col] = df[col].fillna("").astype(str).apply(
            lambda v: "MRC_" + hmac.new(salt, v.strip().encode(), hashlib.sha256).hexdigest()[:12].upper() if v.strip() else v
        )

summary = (
    df.groupby("{safe_cat}", dropna=False)["{safe_num}"]
    .agg(count="count", mean="mean", median="median", total="sum")
    .reset_index()
)
print(summary.to_string(index=False))
"""

    r_code = f"""library(dplyr)
library(readr)

df <- read_csv("marec_insights_protected_dataset.csv", show_col_types = FALSE)

# Drop or verify masked PII columns before statistical/people modeling
protected_df <- df %>%
  select(-any_of(c({pii_list_r})))

summary_tbl <- df %>%
  group_by(.data[["{safe_cat}"]]) %>%
  summarise(
    n_records = n(),
    mean_val = mean(.data[["{safe_num}"]], na.rm = TRUE),
    median_val = median(.data[["{safe_num}"]], na.rm = TRUE),
    total_val = sum(.data[["{safe_num}"]], na.rm = TRUE),
    .groups = "drop"
  ) %>%
  arrange(desc(total_val))

print(summary_tbl)
"""

    dax_code = f"""// MAREC Insights — Power BI Measures
Total Metric Value = SUM('protected_dataset'[{safe_num}])

Avg Metric per Record = AVERAGE('protected_dataset'[{safe_num}])

Segment Share % =
DIVIDE(
    SUM('protected_dataset'[{safe_num}]),
    CALCULATE(SUM('protected_dataset'[{safe_num}]), ALL('protected_dataset'[{safe_cat}]))
)

RICE Priority Score =
DIVIDE(
    SELECTEDVALUE('initiatives'[Reach], 100)
        * SELECTEDVALUE('initiatives'[Impact], 2.0)
        * SELECTEDVALUE('initiatives'[Confidence], 0.8),
    MAX(SELECTEDVALUE('initiatives'[Effort_Weeks], 2.0), 0.25)
)
"""

    sql_code = f"""-- MAREC Insights — Analytical & Governance Query
WITH cleaned_cte AS (
    SELECT
        TRIM(COALESCE(CAST("{safe_cat}" AS VARCHAR), 'Unassigned')) AS segment_name,
        CAST("{safe_num}" AS DOUBLE PRECISION) AS metric_value
    FROM marec_insights_protected_dataset
    WHERE "{safe_num}" IS NOT NULL
)
SELECT
    segment_name,
    COUNT(*) AS record_count,
    ROUND(AVG(metric_value)::numeric, 2) AS avg_metric,
    ROUND(SUM(metric_value)::numeric, 2) AS total_metric
FROM cleaned_cte
GROUP BY segment_name
ORDER BY total_metric DESC;
"""

    return {
        "Python": python_code,
        "R": r_code,
        "Power BI (DAX)": dax_code,
        "SQL": sql_code,
    }