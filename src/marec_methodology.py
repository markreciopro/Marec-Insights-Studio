from __future__ import annotations

from typing import Dict, List, Optional
import pandas as pd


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


def _df_to_md(df: pd.DataFrame) -> str:
    """Render a DataFrame as a Markdown table without requiring optional tabulate."""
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