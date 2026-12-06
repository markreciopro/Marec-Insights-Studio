from __future__ import annotations

from typing import Dict, List, Optional
import pandas as pd


ENGAGEMENT_PHASES: List[Dict[str, object]] = [
    {
        "phase_num": "1",
        "title": "Frame the decision",
        "hr_analytics": "Define each metric once.",
        "people_analytics": "Write the questions as testable hypotheses.",
        "consulting": "Agree the decision, owner and success measures.",
        "tools": {
            "Python": "Define metric schemas, data contracts & hypothesis specs (dataclasses / JSON / pandas dtypes).",
            "R": "Document hypothesis formulas, factor levels & analytical plan in R Markdown / Quarto.",
            "Power BI": "Define single-source-of-truth metric names & data dictionary in semantic model.",
            "Tableau": "Standardize dimension/measure naming & KPI layout frame before building views.",
        },
    },
    {
        "phase_num": "2",
        "title": "Baseline and environment",
        "hr_analytics": "Audit the data and set the baseline.",
        "people_analytics": "Segment the workforce to see where patterns differ.",
        "consulting": "Run PESTEL, SWOT and Porter's Five Forces.",
        "tools": {
            "Python": "Audit nulls, duplicates & PII with pandas/numpy; profile segment baselines & noise impact.",
            "R": "Run dplyr/skimr summaries & segment breakdowns across cohorts/departments.",
            "Power BI": "Build baseline overview report & Power Query data-quality checks.",
            "Tableau": "Build exploratory segment comparison sheets & environment/baseline visual checks.",
        },
    },
    {
        "phase_num": "3",
        "title": "Diagnose",
        "hr_analytics": "Benchmark and trend the core metrics.",
        "people_analytics": "Use hypothesis testing to separate causes from noise.",
        "consulting": "Apply VRIN, the BCG Matrix and Blue Ocean to the options.",
        "tools": {
            "Python": "Run scipy/statsmodels hypothesis tests, correlation/driver checks & differential privacy sensitivity.",
            "R": "Run ANOVA/t-tests/regressions (stats, broom) to separate true signal from noise.",
            "Power BI": "Use DAX measures, drill-throughs & decomposition/trend visuals to spot variance drivers.",
            "Tableau": "Use scatter/quadrant (BCG), trend lines & highlight actions to diagnose outliers.",
        },
    },
    {
        "phase_num": "4",
        "title": "Decide",
        "hr_analytics": "Put a cost and benefit on each option.",
        "people_analytics": "Model scenarios and risk, with fairness checks.",
        "consulting": "Rank options with RICE and write the plan.",
        "tools": {
            "Python": "Simulate scenarios, RICE scoring & group fairness/parity metrics across options.",
            "R": "Run confidence intervals, scenario comparisons & sensitivity checks.",
            "Power BI": "Build what-if / scenario comparison page & cost-vs-benefit executive summary.",
            "Tableau": "Build parameter-driven scenario & RICE prioritization dashboard for stakeholders.",
        },
    },
    {
        "phase_num": "5",
        "title": "Act and monitor",
        "hr_analytics": "Deliver a scorecard and dashboard.",
        "people_analytics": "Monitor accuracy and drift, with human approval.",
        "consulting": "Support change management and review results.",
        "tools": {
            "Python": "Schedule repeatable ETL, privacy masking & data/model drift checks with human-in-the-loop gate.",
            "R": "Automate recurring validation/reporting scripts & post-launch evaluation checks.",
            "Power BI": "Publish live executive & operational scorecard with refresh monitoring & role security.",
            "Tableau": "Publish interactive monitoring workbook with alerts & 30-day review tracking.",
        },
    },
]


def build_phase_tooling_table(phase_num: Optional[str] = None) -> pd.DataFrame:
    """Return a clean table of Python, R, Power BI, and Tableau usage across phases."""
    rows = []
    for p in ENGAGEMENT_PHASES:
        if phase_num and str(p["phase_num"]) != str(phase_num):
            continue
        t = p["tools"]  # type: ignore[index]
        rows.append(
            {
                "Phase": f"{p['phase_num']}. {p['title']}",
                "Python": t["Python"],
                "R Programming": t["R"],
                "Power BI": t["Power BI"],
                "Tableau": t["Tableau"],
            }
        )
    return pd.DataFrame(rows)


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
    """Build phase-by-phase outputs connecting HR Analytics, People Analytics, Consulting, and DS/BI tools."""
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
            {"Track": "HR Analytics (What)", "Standard": "Define each metric once", "Applied to Active Source": f"Primary KPI = `{metric}` (Mean={overall_mean}, Total={overall_sum}) across {len(df)} records."},
            {"Track": "People Analytics (Why)", "Standard": "Write questions as testable hypotheses", "Applied to Active Source": hypothesis_text},
            {"Track": "Management Consulting (Decision)", "Standard": "Agree decision, owner & success measures", "Applied to Active Source": f"Owner: {decision_owner} | Target: Improve `{metric}` across `{segment}` with privacy-safe governance."},
        ]
    )

    phase_2_df = pd.DataFrame(
        [
            {"Framework": "PESTEL", "Focus": "Political, Economic, Social, Tech, Environmental, Legal", "Diagnostic Note": f"[{dataset_label}] Govern PII/noise ({noise_pct:.0f}% fuzzing), labor/operating cost pressure, and repeatable ETL automation."},
            {"Framework": "SWOT", "Focus": "Strengths, Weaknesses, Opportunities, Threats", "Diagnostic Note": f"[{dataset_label}] Strength: clean multi-tab audit; Weakness: manual handoffs; Opportunity: cross-segment balancing; Threat: unmasked AI leaks."},
            {"Framework": "Porter's Five Forces", "Focus": "Competitive & Operational Leverage", "Diagnostic Note": f"[{dataset_label}] Strengthen bargaining leverage and switching resilience through standardized BI/SQL & workforce intelligence."},
        ]
    )

    phase_3_df = pd.DataFrame(
        [
            {"Lens": "HR Analytics — Benchmark & Trend", "Finding": f"`{top_seg}` leads `{metric}` at {top_mean} vs `{low_seg}` at {low_mean} ({spread_ratio}x spread)."},
            {"Lens": "People Analytics — Separate Causes from Noise", "Finding": f"Compare `{dataset_label}` at {noise_pct:.0f}% noise against Cleaned Real baseline before attributing variance."},
            {"Lens": "Consulting — VRIN & Blue Ocean (ERRC)", "Finding": "Eliminate manual spreadsheet patching; Reduce unbudgeted spikes; Raise cross-trained coverage; Create repeatable decision pipelines."},
        ]
    )

    phase_4_df = pd.DataFrame(
        [
            {"Lens": "HR Analytics — Cost & Benefit", "Action": f"Quantify unit cost vs revenue/output impact on `{metric}` before scaling changes."},
            {"Lens": "People Analytics — Scenario, Risk & Fairness", "Action": "Check group parity across segments so schedule or policy shifts do not create unfair burden."},
            {"Lens": "Consulting — RICE Ranking & Plan", "Action": f"Calculated RICE Score = {rice_score} (Reach={reach}, Impact={impact}, Confidence={confidence_pct}%, Effort={effort_weeks} wks)."},
        ]
    )

    phase_5_df = pd.DataFrame(
        [
            {"Lens": "HR Analytics — Scorecard & Dashboard", "Deliverable": f"Publish Power BI DAX, Tableau workbook & PostgreSQL views for `{table_name}`."},
            {"Lens": "People Analytics — Accuracy, Drift & Human Approval", "Deliverable": "Keep human-in-the-loop sign-off on all AI/model recommendations and monitor metric drift."},
            {"Lens": "Consulting — Change Management & Review", "Deliverable": "30-day diagnostic checkpoint reviewing KPI movement against Phase 1 baseline."},
        ]
    )

    tooling_df = build_phase_tooling_table()

    md_report = "\n".join(
        [
            f"# MAREC Insights — 5-Phase Engagement Diagnostic ({table_name})",
            f"- **Active Dataset**: {dataset_label} (Noise: {noise_pct:.0f}%)",
            f"- **Decision Owner**: {decision_owner}",
            f"- **Hypothesis**: {hypothesis_text}",
            f"- **RICE Priority Score**: {rice_score}",
            "",
            "## Phase 1: Frame the Decision",
            phase_1_df.to_markdown(index=False),
            "",
            "## Phase 2: Baseline & Environment (PESTEL, SWOT, Porter's Five Forces)",
            phase_2_df.to_markdown(index=False),
            "",
            "## Phase 3: Diagnose (Benchmarks, Hypothesis Testing, VRIN, BCG, Blue Ocean)",
            phase_3_df.to_markdown(index=False),
            "",
            pd.DataFrame(bcg_rows).to_markdown(index=False) if bcg_rows else "_Select segment & numeric metric for BCG table._",
            "",
            "## Phase 4: Decide (Cost/Benefit, Fairness Check, RICE Plan)",
            phase_4_df.to_markdown(index=False),
            "",
            "## Phase 5: Act & Monitor (Scorecard, Accuracy/Drift & Human Approval)",
            phase_5_df.to_markdown(index=False),
            "",
            "## Data Science & BI Tooling Across All 5 Phases (Python, R, Power BI, Tableau)",
            tooling_df.to_markdown(index=False),
        ]
    )

    return {
        "rice_score": rice_score,
        "top_seg": top_seg,
        "top_mean": top_mean,
        "spread_ratio": spread_ratio,
        "phase_1_df": phase_1_df,
        "phase_2_df": phase_2_df,
        "phase_3_df": phase_3_df,
        "bcg_df": pd.DataFrame(bcg_rows),
        "phase_4_df": phase_4_df,
        "phase_5_df": phase_5_df,
        "tooling_df": tooling_df,
        "md_report": md_report,
    }