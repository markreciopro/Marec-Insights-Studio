from __future__ import annotations

from typing import Dict, List, Optional
import pandas as pd


def build_column_audit(
    cleaned_df: pd.DataFrame,
    masked_df: pd.DataFrame,
    pii_cols: List[str],
    noisy_cols: List[str],
) -> pd.DataFrame:
    """Summarize per-column data types, missingness, and privacy handling."""
    rows = []
    for col in cleaned_df.columns:
        null_pct = round(float(cleaned_df[col].isna().mean() * 100), 1) if len(cleaned_df) else 0.0
        changed = False
        if col in masked_df.columns:
            changed = not cleaned_df[col].fillna("__NA__").astype(str).equals(
                masked_df[col].fillna("__NA__").astype(str)
            )
        status = "Unchanged"
        if col in pii_cols:
            status = "PII Masked / Tokenized"
        elif col in noisy_cols:
            status = "Laplace Noised"
        elif changed:
            status = "Transformed"

        rows.append(
            {
                "Column": str(col),
                "Dtype": str(cleaned_df[col].dtype),
                "Missing %": null_pct,
                "Unique (Cleaned)": int(cleaned_df[col].nunique(dropna=True)),
                "Privacy Status": status,
            }
        )
    return pd.DataFrame(rows)


def build_consulting_pack(
    df: pd.DataFrame,
    dataset_label: str,
    is_masked: bool,
    num_col: Optional[str],
    cat_col: Optional[str],
    reach: int,
    impact: float,
    confidence_pct: int,
    effort_weeks: float,
) -> Dict[str, object]:
    """Generate PEST, RICE scoring, BCG portfolio mapping, and Blue Ocean (ERRC) items."""
    rice_score = round((reach * impact * (confidence_pct / 100.0)) / max(effort_weeks, 0.25), 1)

    pest_rows = [
        {
            "Pillar": "Political & Regulatory",
            "Observation": f"[{dataset_label}] Data privacy rules, scheduling laws, and wage policies govern how {len(df)} records are stored and shared.",
            "Action": "Keep Cleaned Raw restricted locally; use Masked Dataset for external/AI collaboration.",
        },
        {
            "Pillar": "Economic",
            "Observation": f"[{dataset_label}] Labor cost efficiency and revenue capture remain primary margin levers.",
            "Action": "Target peak-hour cost spikes and high-yield segments before adding headcount.",
        },
        {
            "Pillar": "Social",
            "Observation": f"[{dataset_label}] Workforce schedule predictability and cross-team flexibility drive morale and retention.",
            "Action": "Reduce last-minute shift volatility and reward multi-skill readiness.",
        },
        {
            "Pillar": "Technological",
            "Observation": f"[{dataset_label}] Automated cleaning, pseudonymization, and BI pipelines reduce manual spreadsheet errors.",
            "Action": "Standardize repeatable scripts on downloaded CSVs rather than ad-hoc edits.",
        },
    ]

    bcg_rows: List[Dict[str, str]] = []
    if cat_col and num_col and cat_col in df.columns and num_col in df.columns:
        temp = df[[cat_col, num_col]].copy()
        temp[num_col] = pd.to_numeric(temp[num_col], errors="coerce")
        grp = temp.groupby(cat_col, dropna=False)[num_col].agg(["count", "mean"]).dropna()
        if not grp.empty:
            med_cnt = grp["count"].median()
            med_val = grp["mean"].median()
            for seg, r in grp.iterrows():
                high_vol = r["count"] >= med_cnt
                high_val = r["mean"] >= med_val
                if high_vol and high_val:
                    quadrant = "Star (High Volume, High Metric)"
                    move = "Invest in capacity & quality"
                elif high_vol and not high_val:
                    quadrant = "Cash Cow / Core Volume (High Volume, Lower Metric)"
                    move = "Protect efficiency & trim waste"
                elif (not high_vol) and high_val:
                    quadrant = "Question Mark / Niche High Metric"
                    move = "Pilot & test scalability"
                else:
                    quadrant = "Dog / Low Volume, Lower Metric"
                    move = "Review, bundle, or phase out"
                bcg_rows.append(
                    {
                        "Segment": str(seg),
                        "Records": int(r["count"]),
                        f"Avg {num_col}": round(float(r["mean"]), 2),
                        "BCG Position": quadrant,
                        "Strategic Move": move,
                    }
                )

    blue_ocean_rows = [
        {"ERRC Lever": "Eliminate", "Initiative": "Manual spreadsheet patching & unmasked raw data in AI prompts"},
        {"ERRC Lever": "Reduce", "Initiative": "Last-minute shift gaps, duplicate entries, and unbudgeted overtime spikes"},
        {"ERRC Lever": "Raise", "Initiative": "Cross-trained coverage, schedule transparency, and repeatable BI/DS checks"},
        {"ERRC Lever": "Create", "Initiative": "Shared flex-talent & demand-alignment playbook ('Revenue up, labor down.')"},
    ]

    return {
        "rice_score": rice_score,
        "handling_note": (
            "Masked Dataset active: safe for AI chat, external sharing, and scenario planning."
            if is_masked
            else "Cleaned Raw Dataset active: keep inside secure/local workflows; avoid external AI tools."
        ),
        "pest_df": pd.DataFrame(pest_rows),
        "bcg_df": pd.DataFrame(bcg_rows),
        "errc_df": pd.DataFrame(blue_ocean_rows),
    }


def build_people_analytics_pack(
    df: pd.DataFrame,
    dataset_label: str,
    is_masked: bool,
    pii_cols: List[str],
    num_col: Optional[str],
    cat_col: Optional[str],
) -> Dict[str, object]:
    """Generate People Analytics summary metrics and workforce/HR recommendations."""
    rows_n = len(df)
    pii_count = len(pii_cols)
    top_group = "N/A"
    top_avg = 0.0
    spread_ratio = 0.0

    if cat_col and num_col and cat_col in df.columns and num_col in df.columns:
        temp = df[[cat_col, num_col]].copy()
        temp[num_col] = pd.to_numeric(temp[num_col], errors="coerce")
        grp = temp.groupby(cat_col, dropna=False)[num_col].mean().dropna().sort_values(ascending=False)
        if not grp.empty:
            top_group = str(grp.index[0])
            top_avg = round(float(grp.iloc[0]), 2)
            low_avg = float(grp.iloc[-1])
            spread_ratio = round(float(grp.iloc[0]) / low_avg, 2) if low_avg > 0 else 0.0

    actions = [
        {
            "People Lens": "Cohort & Workload Balance",
            "Finding": f"[{dataset_label}] Top group '{top_group}' averages {top_avg} on '{num_col or 'metric'}' ({spread_ratio}x lowest group).",
            "Recommendation": (
                "Inspect individual/shift records locally to spot burnout, fatigue, or uneven overtime."
                if not is_masked
                else "Compare cohort/group averages safely without exposing individual employee identities."
            ),
        },
        {
            "People Lens": "Cross-Training & Mobility",
            "Finding": f"[{dataset_label}] {rows_n} records available for cross-functional staffing and retention review.",
            "Recommendation": "Cross-train staff across peak and quieter segments so coverage flexes without excessive overtime.",
        },
        {
            "People Lens": "HR Privacy & Governance",
            "Finding": f"[{dataset_label}] {pii_count} PII/ID column(s) identified ({', '.join(pii_cols) if pii_cols else 'none'}).",
            "Recommendation": (
                "Restrict raw file access to authorized HR/ops roles and log exports."
                if not is_masked
                else "Keep crosswalk files separate from analytics outputs; re-identify only when authorized."
            ),
        },
    ]

    return {
        "top_group": top_group,
        "top_avg": top_avg,
        "spread_ratio": spread_ratio,
        "actions_df": pd.DataFrame(actions),
    }


def generate_ds_scripts(
    file_choice: str,
    pii_cols: List[str],
    num_col: Optional[str],
    cat_col: Optional[str],
) -> Dict[str, str]:
    """Generate Python and R data science scripts for the downloaded CSV file(s)."""
    safe_num = num_col or "overtime_hours"
    safe_cat = cat_col or "department"
    target_csv = (
        "marec_insights_cleaned_raw.csv"
        if file_choice == "Cleaned Raw CSV"
        else "marec_insights_masked_dataset.csv"
    )
    pii_py = repr(pii_cols)
    pii_r = ", ".join(f'"{c}"' for c in pii_cols) if pii_cols else '"full_name", "email"'

    python_ds = f"""import pandas as pd
import numpy as np

# Run against downloaded file: {target_csv}
df = pd.read_csv("{target_csv}")
pii_cols = {pii_py}

# Exclude direct identifier/PII columns when training general statistical/ML models
feature_df = df.drop(columns=[c for c in pii_cols if c in df.columns], errors="ignore")

num_cols = feature_df.select_dtypes(include=[np.number]).columns.tolist()
print("Numeric features:", num_cols)
print(feature_df[num_cols].describe().round(2) if num_cols else "No numeric columns")

if "{safe_cat}" in feature_df.columns and "{safe_num}" in feature_df.columns:
    agg = (
        feature_df.groupby("{safe_cat}", dropna=False)["{safe_num}"]
        .agg(n="count", mean="mean", median="median", std="std")
        .round(2)
    )
    print("\\nSegment summary:")
    print(agg)
"""

    r_ds = f"""library(dplyr)
library(readr)

# Run against downloaded file: {target_csv}
df <- read_csv("{target_csv}", show_col_types = FALSE)

model_df <- df %>%
  select(-any_of(c({pii_r})))

cat("Rows:", nrow(model_df), "Cols:", ncol(model_df), "\\n")

if (all(c("{safe_cat}", "{safe_num}") %in% names(model_df))) {{
  stats_tbl <- model_df %>%
    group_by(.data[["{safe_cat}"]]) %>%
    summarise(
      n = n(),
      mean_val = mean(.data[["{safe_num}"]], na.rm = TRUE),
      median_val = median(.data[["{safe_num}"]], na.rm = TRUE),
      sd_val = sd(.data[["{safe_num}"]], na.rm = TRUE),
      .groups = "drop"
    )
  print(stats_tbl)
}}
"""

    return {"Python (DS & Feature Prep)": python_ds, "R (Statistical & Modeling Prep)": r_ds}


def generate_bi_sql_scripts(
    file_choice: str,
    num_col: Optional[str],
    cat_col: Optional[str],
) -> Dict[str, str]:
    """Generate SQL and Power BI DAX scripts for the downloaded CSV file."""
    safe_num = num_col or "overtime_hours"
    safe_cat = cat_col or "department"
    csv_name = (
        "marec_insights_cleaned_raw.csv"
        if file_choice == "Cleaned Raw CSV"
        else "marec_insights_masked_dataset.csv"
    )
    table_name = csv_name.replace(".csv", "")

    sql_q = f"""-- Source file: {csv_name}
SELECT
    COALESCE(CAST("{safe_cat}" AS VARCHAR), 'Unassigned') AS segment_name,
    COUNT(*) AS total_rows,
    ROUND(AVG(CAST("{safe_num}" AS DOUBLE PRECISION))::numeric, 2) AS avg_value,
    ROUND(SUM(CAST("{safe_num}" AS DOUBLE PRECISION))::numeric, 2) AS total_value
FROM {table_name}
GROUP BY 1
ORDER BY total_value DESC;
"""

    dax_q = f"""// Load {csv_name} into Power BI as '{table_name}'
Total {safe_num} = SUM('{table_name}'[{safe_num}])

Average {safe_num} = AVERAGE('{table_name}'[{safe_num}])

Share of Total {safe_num} =
DIVIDE(
    SUM('{table_name}'[{safe_num}]),
    CALCULATE(SUM('{table_name}'[{safe_num}]), ALL('{table_name}'[{safe_cat}]))
)
"""

    return {"SQL Query": sql_q, "Power BI (DAX Measures)": dax_q}