from __future__ import annotations

import base64
import hashlib
import io
import re
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

try:
    from fpdf import FPDF
except Exception:
    FPDF = None

try:
    from PIL import Image, ImageDraw
except Exception:
    Image = None
    ImageDraw = None


# ---------------------------------------------------------------------------
# Brand & App Constants
# ---------------------------------------------------------------------------
APP_DIR = Path(__file__).resolve().parent
SITE_URL = "https://marec.site"
LINKEDIN_URL = "https://www.linkedin.com/in/marecio/"
FOUNDER_NAME = "Mark Anthony Recio, MBA"
FOUNDER_ROLE = "Founder & Principal Consultant"
CONTACT_EMAIL = "mark.recio@marec.site"
CONTACT_PHONE = "(702) 695-8470"
ALT_PHONE = "(702) 763-2573"
TAGLINE = "Revenue up, labor down. This is the goal."

CORE_STACK_TOOLS: List[str] = ["Power BI", "Python", "R Programming", "Tableau"]
LADDER_STEPS: Tuple[str, ...] = ("Descriptive", "Diagnostic", "Predictive", "Prescriptive")

VIEW_CLEAN = "Clean & mask data"
VIEW_VAL = "Check an AI tool"
VIEW_DIAG = "30-day diagnostic"
VIEW_SAFETY = "AI safety checklist"
VIEW_SCOPE = "Scope of Engagement & Proposal"
VIEW_CHECK = "5-phase checklist"
VIEW_DEV = "Developer code"

ENGAGEMENT_PHASES: List[Dict[str, str]] = [
    {
        "phase_num": "1",
        "title": "Frame the decision",
        "steps": "Descriptive -> Diagnostic",
        "hr": "Define KPIs once (headcount, turnover, overtime, labor cost).",
        "people": "Turn questions into testable hypotheses.",
        "consulting": "Agree decision, owner, scope boundaries, and success measures.",
    },
    {
        "phase_num": "2",
        "title": "Baseline and environment",
        "steps": "Descriptive",
        "hr": "Reconcile HRIS, payroll, and schedules; establish baseline.",
        "people": "Segment by department, shift, and tenure cohort.",
        "consulting": "Run PESTEL, SWOT, and Porter's Five Forces.",
    },
    {
        "phase_num": "3",
        "title": "Diagnose",
        "steps": "Diagnostic",
        "hr": "Benchmark and trend core metrics across segments.",
        "people": "Test root causes with statistics, segmentation, and drivers.",
        "consulting": "Evaluate options with VRIN, BCG Matrix, and Blue Ocean.",
    },
    {
        "phase_num": "4",
        "title": "Decide",
        "steps": "Predictive & Prescriptive",
        "hr": "Quantify cost and benefit for each option.",
        "people": "Forecast demand/attrition where supported; test scenarios and fairness.",
        "consulting": "Rank options with RICE and finalize the action plan.",
    },
    {
        "phase_num": "5",
        "title": "Act and monitor",
        "steps": "Prescriptive",
        "hr": "Deliver live scorecard and dashboard.",
        "people": "Track accuracy and drift with human approval.",
        "consulting": "Support change management and review results.",
    },
]

OFFERS: List[Dict[str, object]] = [
    {
        "name": "Independent AI & Workforce Tool Validation",
        "weeks": 2,
        "desc": "Backtests a scheduling, forecasting, or HR AI tool on client data and rules to deliver a GO, FIX, or HOLD verdict with a monitoring plan.",
        "deliverable": "Validation report with GO / FIX / HOLD verdict and monitoring plan",
    },
    {
        "name": "30-Day People Analytics & Strategy Diagnostic",
        "weeks": 4,
        "desc": "Establishes baselines, tests leadership questions across 5 phases and 4 analytics steps, and delivers a ranked action plan.",
        "deliverable": "Ranked action plan with cost, impact, owners, and KPI dashboard",
    },
    {
        "name": "Quarterly Workforce & Strategy Review",
        "weeks": 6,
        "desc": "Refreshes dashboards, re-checks AI tool accuracy and drift, tests new questions, and delivers a leadership readout.",
        "deliverable": "Quarterly readout, refreshed dashboards, and drift re-check",
    },
]

# (category, name, description, steps_tuple, tools_tuple, offer_indices_tuple)
ANALYTICS_CATALOG: List[Tuple[str, str, str, Tuple[str, ...], Tuple[str, ...], Tuple[int, ...]]] = [
    ("HR & Workforce KPIs", "Headcount, Span of Control & Staffing Ratio KPIs", "Active headcount, span of control, and contingent/temp staffing share", ("Descriptive",), ("Power BI", "Tableau"), (1, 2)),
    ("HR & Workforce KPIs", "Turnover, Retention & Tenure Cohort KPIs", "Voluntary/involuntary/regrettable turnover and 30/60/90/180/365-day retention", ("Descriptive", "Diagnostic"), ("Power BI", "Tableau", "R Programming"), (1, 2)),
    ("HR & Workforce KPIs", "Overtime, Wage & Labor Cost % KPIs", "Overtime share, labor cost per shift/unit/hour, labor % of revenue, and premium pay", ("Descriptive", "Prescriptive"), ("Power BI", "Tableau", "Python"), (0, 1, 2)),
    ("HR & Workforce KPIs", "Absenteeism, Call-Out, Fill-Rate & Recruiting KPIs", "Unscheduled absences, call-outs, shift fill rates, time-to-fill, and training completion", ("Descriptive", "Diagnostic"), ("Power BI", "Python", "Tableau"), (0, 1, 2)),
    ("People Analytics & Statistics", "Normal Distribution, Z-Score & Bell-Curve Modeling", "Mean, standard deviation, Z-scores, and distribution tail/outlier checks", ("Descriptive", "Diagnostic"), ("R Programming", "Python"), (0, 1, 2)),
    ("People Analytics & Statistics", "Monte Carlo Simulation & Risk Bounds", "Multi-trial simulation (P10 / P50 / P90) for labor demand, overtime, and budget risk", ("Predictive", "Prescriptive"), ("Python", "R Programming"), (1, 2)),
    ("People Analytics & Statistics", "Hypothesis Testing, A/B & Significance Tests", "t-tests, ANOVA, chi-square, and confidence intervals", ("Diagnostic",), ("R Programming", "Python"), (1,)),
    ("People Analytics & Statistics", "Regression, Driver & Root-Cause Analysis", "Driver modeling, correlation, mobility/sentiment linkages, and root causes", ("Diagnostic", "Predictive"), ("R Programming", "Python"), (1, 2)),
    ("People Analytics & Statistics", "Survival, Attrition & Drift Analysis", "Tenure survival curves, flight risk, backtest error, and drift checks", ("Predictive", "Prescriptive"), ("Python", "R Programming"), (1, 2)),
    ("People Analytics & Statistics", "Workforce Fairness & Parity Audits", "Adverse-impact ratios, group error parity, and scheduling/pay equity", ("Diagnostic", "Prescriptive"), ("R Programming", "Python", "Power BI"), (0, 1, 2)),
    ("Charts & Graphs", "Trend Lines, Run Charts & Time-Series Forecasts", "Actual vs. forecast trajectories, seasonality, and rolling averages", ("Descriptive", "Predictive"), ("Power BI", "Tableau", "Python"), (0, 1, 2)),
    ("Charts & Graphs", "Normal Distribution Bell Curves & Histograms", "Probability/histogram curves with mean, +/-1/2/3 sigma bands, and tail risk", ("Descriptive", "Diagnostic"), ("R Programming", "Python"), (0, 1, 2)),
    ("Charts & Graphs", "Monte Carlo Fan / Percentile Charts", "Simulated outcome bands showing P10-P90 percentiles and overrun risk", ("Predictive", "Prescriptive"), ("Python", "R Programming", "Tableau"), (1, 2)),
    ("Charts & Graphs", "Variance Bridges (Waterfall) & Pareto Charts", "Step-by-step variance bridges and 80/20 Pareto charts", ("Diagnostic", "Prescriptive"), ("Power BI", "Tableau", "Python"), (0, 1, 2)),
    ("Charts & Graphs", "Box/Violin Plots, Heatmaps & Funnel/Cohort Charts", "Spread comparisons, heatmaps, and hiring/retention cohorts", ("Diagnostic",), ("Tableau", "R Programming", "Power BI"), (1, 2)),
    ("Matrices & Strategy Frameworks", "BCG Growth-Share / Volume-Value Matrix", "Segment positioning across volume/share and performance/margin", ("Diagnostic", "Prescriptive"), ("Tableau", "Power BI", "Python"), (1, 2)),
    ("Matrices & Strategy Frameworks", "RICE Prioritization Matrix", "Option scoring by Reach, Impact, Confidence, and Effort", ("Prescriptive",), ("Power BI", "Python"), (1,)),
    ("Matrices & Strategy Frameworks", "2x2 Impact / Feasibility & Risk-Likelihood Matrix", "Prioritization grids for quick wins, bets, and operational/compliance risks", ("Prescriptive",), ("Tableau", "Power BI"), (1, 2)),
    ("Matrices & Strategy Frameworks", "VRIN Capability & Blue Ocean (ERRC) Matrix", "VRIN advantage check and Eliminate-Reduce-Raise-Create redesign", ("Diagnostic", "Prescriptive"), ("Tableau", "Python", "R Programming"), (1,)),
    ("Matrices & Strategy Frameworks", "SWOT, PESTEL & Porter's Five Forces Matrices", "Internal capability and external macro/competitive matrices", ("Descriptive", "Diagnostic"), ("Tableau", "Power BI"), (1, 2)),
]


# ---------------------------------------------------------------------------
# Helper Functions (Defined before any call)
# ---------------------------------------------------------------------------
def build_ladder_tool_breakdown(
    selected_methods: Optional[List[str]] = None,
    active_tools: Optional[List[str]] = None,
    active_steps: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Safely builds the Descriptive / Diagnostic / Predictive / Prescriptive breakdown
    across Power BI, Python, R Programming, and Tableau without raising NameError."""
    tools_use = [t for t in CORE_STACK_TOOLS if t in (active_tools or CORE_STACK_TOOLS)]
    if not tools_use:
        tools_use = list(CORE_STACK_TOOLS)

    steps_use = [s for s in LADDER_STEPS if s in (active_steps or LADDER_STEPS)]
    if not steps_use:
        steps_use = list(LADDER_STEPS)

    methods_list = list(selected_methods or [])
    cat_map = {name: (steps, tools) for _, name, _, steps, tools, _ in ANALYTICS_CATALOG}

    role_by_tool = {
        "Power BI": {
            "Descriptive": "DAX KPIs & baseline scorecards",
            "Diagnostic": "Variance bridges & drill-throughs",
            "Predictive": "Forecast vs. actual tracking",
            "Prescriptive": "Scenario & ROI decision views",
        },
        "Python": {
            "Descriptive": "ETL cleaning, masking & profiling",
            "Diagnostic": "Driver & anomaly analysis",
            "Predictive": "Forecasting & Monte Carlo (P10/P50/P90)",
            "Prescriptive": "RICE scoring & drift alerts",
        },
        "R Programming": {
            "Descriptive": "Distributions, Z-scores & summaries",
            "Diagnostic": "Hypothesis tests, ANOVA & regression",
            "Predictive": "Survival/risk curves & validation",
            "Prescriptive": "Fairness parity & statistical drift",
        },
        "Tableau": {
            "Descriptive": "Segment & trend visual exploration",
            "Diagnostic": "Cohort heatmaps & matrices",
            "Predictive": "Forecast bands & scenario charts",
            "Prescriptive": "Executive trade-off & action views",
        },
    }

    rows: List[Dict[str, str]] = []
    for step in steps_use:
        matched_methods: List[str] = []
        matched_tools: List[str] = []
        for m in methods_list:
            m_steps, m_tools = cat_map.get(m, ((), ()))
            if step in m_steps and (not m_tools or any(t in tools_use for t in m_tools)):
                matched_methods.append(str(m))
                for t in m_tools:
                    if t in tools_use and t not in matched_tools:
                        matched_tools.append(t)

        tool_notes = " | ".join(f"{t}: {role_by_tool[t][step]}" for t in tools_use)
        rows.append({
            "Analytics Step": step,
            "Selected Methods & KPIs": ", ".join(matched_methods) if matched_methods else "None selected yet",
            "Active Platforms": ", ".join(matched_tools) if matched_tools else ", ".join(tools_use),
            "How Platforms Execute This Step": tool_notes,
        })
    return pd.DataFrame(rows)


@lru_cache(maxsize=4)
def _parrot_emblem_bytes(px: int = 160) -> bytes:
    if Image is None or ImageDraw is None:
        return b""
    size = max(int(px), 96)
    s = size * 3
    canvas = Image.new("RGBA", (s, s), (6, 17, 38, 255))

    grad_x = np.linspace(0.0, 1.0, s, dtype=np.float32)
    c_cyan = np.array([34, 211, 238], dtype=np.float32)
    c_violet = np.array([129, 140, 248], dtype=np.float32)
    c_pink = np.array([236, 72, 153], dtype=np.float32)

    row_rgb = np.zeros((s, 3), dtype=np.float32)
    left = grad_x <= 0.5
    row_rgb[left] = (1.0 - (grad_x[left] / 0.5)[:, None]) * c_cyan + ((grad_x[left] / 0.5)[:, None]) * c_violet
    right = ~left
    row_rgb[right] = (1.0 - ((grad_x[right] - 0.5) / 0.5)[:, None]) * c_violet + (((grad_x[right] - 0.5) / 0.5)[:, None]) * c_pink

    grad_img = Image.fromarray(np.broadcast_to(row_rgb.astype(np.uint8)[None, :, :], (s, s, 3)), mode="RGB").convert("RGBA")

    mask = Image.new("L", (s, s), 0)
    d = ImageDraw.Draw(mask)
    pad = int(0.06 * s)
    d.arc([pad, pad, s - pad, s - pad], start=130, end=60, fill=255, width=int(0.055 * s))
    eye_x, eye_y, eye_r = int(0.50 * s), int(0.35 * s), int(0.065 * s)
    d.ellipse([eye_x - eye_r, eye_y - eye_r, eye_x + eye_r, eye_y + eye_r], fill=255)
    d.pieslice([int(0.46 * s), int(0.28 * s), int(0.86 * s), int(0.68 * s)], start=-45, end=50, fill=255)
    d.chord([int(0.52 * s), int(0.32 * s), int(0.82 * s), int(0.62 * s)], start=-35, end=42, fill=0)
    d.arc([int(0.20 * s), int(0.48 * s), int(0.52 * s), int(0.60 * s)], start=20, end=75, fill=255, width=int(0.04 * s))
    d.arc([int(0.24 * s), int(0.56 * s), int(0.54 * s), int(0.68 * s)], start=15, end=75, fill=255, width=int(0.04 * s))
    d.arc([int(0.29 * s), int(0.64 * s), int(0.56 * s), int(0.76 * s)], start=10, end=75, fill=255, width=int(0.038 * s))

    composed = Image.alpha_composite(canvas, Image.composite(grad_img, Image.new("RGBA", (s, s), (0, 0, 0, 0)), mask))
    out = composed.resize((size, size), resample=Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    out.save(buf, format="PNG")
    return buf.getvalue()


def parrot_data_uri(px: int = 160) -> str:
    raw = _parrot_emblem_bytes(px)
    if not raw:
        return ""
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


def _sample_workforce_df() -> pd.DataFrame:
    rng = np.random.default_rng(2026)
    depts = ["Banquets", "Housekeeping", "Front Desk", "Culinary"]
    rows = []
    for i in range(48):
        dept = depts[i % len(depts)]
        actual_hrs = round(float(rng.normal(280 if dept == "Banquets" else 340, 35)), 1)
        pred_hrs = round(actual_hrs * (0.86 if dept == "Banquets" else 0.99), 1)
        ot_hrs = round(max(0.0, actual_hrs - pred_hrs), 1)
        rows.append({
            "employee_code": f"EMP_{1000 + i}",
            "department": dept,
            "actual_labor_hours": actual_hrs,
            "forecast_labor_hours": pred_hrs,
            "overtime_hours": ot_hrs,
            "labor_cost": round(actual_hrs * 24.5, 2),
        })
    return pd.DataFrame(rows)


def mask_sensitive_columns(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    out = df.copy()
    pii_hints = ("name", "email", "phone", "ssn", "dob", "birth", "address", "employee_code", "emp_id")
    flagged = [c for c in out.columns if any(h in str(c).lower() for h in pii_hints)]
    for col in flagged:
        token_map: Dict[str, str] = {}
        new_vals = []
        for v in out[col]:
            if pd.isna(v):
                new_vals.append(np.nan)
            else:
                s = str(v)
                if s not in token_map:
                    token_map[s] = "MASK_" + hashlib.sha256(f"{col}|{s}".encode("utf-8")).hexdigest()[:6].upper()
                new_vals.append(token_map[s])
        out[col] = new_vals
    return out, flagged


def build_proposal_pdf(
    client_org: str,
    offer_name: str,
    decision_text: str,
    tools_selected: List[str],
    steps_selected: List[str],
    methods_selected: List[str],
    ladder_df: pd.DataFrame,
    fee_amount: int,
    valid_until: date,
) -> Optional[bytes]:
    if FPDF is None:
        return None
    pdf = FPDF(orientation="P", unit="mm", format="Letter")
    pdf.set_margins(14, 14, 14)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    def safe_txt(t: str) -> str:
        return str(t).encode("latin-1", errors="replace").decode("latin-1")

    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(9, 35, 71)
    pdf.cell(0, 8, safe_txt(f"MAREC Insights - Scope of Engagement & Proposal"), ln=1)

    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(40, 50, 65)
    pdf.cell(0, 5, safe_txt(f"Prepared for: {client_org or 'Prospective Client'} | Offer: {offer_name}"), ln=1)
    pdf.cell(0, 5, safe_txt(f"Prepared by: {FOUNDER_NAME} ({FOUNDER_ROLE}) | {CONTACT_EMAIL} | {CONTACT_PHONE}"), ln=1)
    pdf.cell(0, 5, safe_txt(f"Valid until: {valid_until:%B %d, %Y} | Fee: ${fee_amount:,.0f} USD"), ln=1)
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, safe_txt("1. Decision & Analytics Scope"), ln=1)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.multi_cell(0, 5, safe_txt(f"Decision supported: {decision_text or 'To be confirmed at kickoff'}"))
    pdf.multi_cell(0, 5, safe_txt(f"Platforms: {', '.join(tools_selected or CORE_STACK_TOOLS)}"))
    pdf.multi_cell(0, 5, safe_txt(f"Analytics steps: {', '.join(steps_selected or LADDER_STEPS)}"))
    pdf.multi_cell(0, 5, safe_txt(f"Selected methods & KPIs: {', '.join(methods_selected) if methods_selected else 'Standard baseline'}"))
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, safe_txt("2. Descriptive, Diagnostic, Predictive & Prescriptive Breakdown"), ln=1)
    pdf.set_font("Helvetica", "", 8.5)
    if ladder_df is not None and not ladder_df.empty:
        for row in ladder_df.to_dict("records"):
            pdf.multi_cell(
                0,
                4.8,
                safe_txt(
                    f"[{row.get('Analytics Step', '')}] Methods: {row.get('Selected Methods & KPIs', '')} | "
                    f"Execution: {row.get('How Platforms Execute This Step', '')}"
                ),
            )
            pdf.ln(1)

    raw_out = pdf.output()
    return bytes(raw_out) if isinstance(raw_out, (bytes, bytearray)) else str(raw_out).encode("latin-1")


# ---------------------------------------------------------------------------
# Page Setup & Styling
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Marec Insights Studio",
    page_icon="🦜",
    layout="wide",
)

_p_uri = parrot_data_uri(180)
_p_img_tag = f'<img class="parrot-circle" src="{_p_uri}" alt="Marec Insights parrot"/>' if _p_uri else ""

st.markdown(
    f"""
<style>
.marec-hero {{
    display: flex; align-items: center; gap: 1.4rem;
    background: linear-gradient(135deg, #09152E 0%, #0F2347 100%);
    border: 1px solid #1E3A6E; border-radius: 14px;
    padding: 1.2rem 1.5rem; margin-bottom: 1rem;
}}
.parrot-wrap {{ display: flex; flex-direction: column; align-items: center; gap: 0.45rem; flex-shrink: 0; }}
.parrot-circle {{ width: 120px; height: 120px; border-radius: 50%; object-fit: cover; border: 2px solid #22D3EE; }}
.parrot-label {{ color: #F8FAFC; font-weight: 700; font-size: 0.92rem; text-align: center; }}
.marec-kicker {{ color: #22D3EE; font-family: monospace; font-size: 0.85rem; font-weight: 700; margin-bottom: 0.25rem; }}
.marec-title {{ color: #F8FAFC; font-size: 1.7rem; font-weight: 800; margin: 0 0 0.35rem 0; }}
.marec-sub {{ color: #E2E8F0; font-size: 0.96rem; margin: 0; }}
</style>
<div class="marec-hero">
  <div class="parrot-wrap">
    {_p_img_tag}
    <div class="parrot-label">Marec Insights</div>
  </div>
  <div>
    <div class="marec-kicker">POWER BI · PYTHON · R PROGRAMMING · TABLEAU · {TAGLINE.upper()}</div>
    <h1 class="marec-title">Marec Insights Studio</h1>
    <p class="marec-sub">HR &amp; People Analytics across <strong>Descriptive</strong>, <strong>Diagnostic</strong>, <strong>Predictive</strong>, and <strong>Prescriptive</strong> steps with 5-phase consulting execution and client proposals.</p>
  </div>
</div>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Sidebar Filters (Safe Defaults)
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Marec Insights Studio")
    active_tools = st.multiselect(
        "Filter by platform:",
        options=CORE_STACK_TOOLS,
        default=list(CORE_STACK_TOOLS),
        key="sb_tools",
    )
    active_steps = st.multiselect(
        "Filter by analytics step:",
        options=list(LADDER_STEPS),
        default=list(LADDER_STEPS),
        key="sb_steps",
    )
    st.divider()
    st.caption(f"{FOUNDER_NAME} · {FOUNDER_ROLE}")
    st.caption(f"{CONTACT_EMAIL} · {CONTACT_PHONE} / {ALT_PHONE}")
    st.markdown(f"[marec.site]({SITE_URL}) · [LinkedIn]({LINKEDIN_URL})")

tools_filter = [t for t in CORE_STACK_TOOLS if t in (active_tools or CORE_STACK_TOOLS)] or list(CORE_STACK_TOOLS)
steps_filter = [s for s in LADDER_STEPS if s in (active_steps or LADDER_STEPS)] or list(LADDER_STEPS)


# ---------------------------------------------------------------------------
# Data Intake & View Selector
# ---------------------------------------------------------------------------
uploaded = st.file_uploader("Upload CSV or Excel (optional — sample data loaded by default)", type=["csv", "xlsx"])
if uploaded is not None:
    try:
        raw_df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    except Exception as exc:
        st.warning(f"Could not read file ({exc}); using built-in sample data.")
        raw_df = _sample_workforce_df()
else:
    raw_df = _sample_workforce_df()

masked_df, flagged_cols = mask_sensitive_columns(raw_df)

view = st.radio(
    "Workspace view",
    [VIEW_SCOPE, VIEW_CLEAN, VIEW_VAL, VIEW_DIAG, VIEW_SAFETY, VIEW_CHECK, VIEW_DEV],
    horizontal=True,
    key="main_view",
)


# ---------------------------------------------------------------------------
# Scope of Engagement & Proposal (Default View)
# ---------------------------------------------------------------------------
if view == VIEW_SCOPE:
    st.subheader("Scope of Engagement & Client Proposal")

    c1, c2, c3 = st.columns(3)
    client_org = c1.text_input("Client / organization", value="", placeholder="e.g. Desert Horizon Resort", key="pr_org")
    offer_choice = c2.selectbox("Engagement offer", [str(o["name"]) for o in OFFERS], key="pr_offer")
    fee_amount = c3.number_input("Professional fee (USD)", min_value=0, value=4500, step=500, key="pr_fee")

    decision_text = st.text_input(
        "Decision this scope supports",
        value="Reduce banquet and housekeeping overtime while maintaining service coverage",
        key="pr_decision",
    )

    st.markdown("#### Select HR & People Analytics Methods, KPIs, Charts & Matrices")
    selected_methods: List[str] = []
    cols_grid = st.columns(2)
    cats = ["HR & Workforce KPIs", "People Analytics & Statistics", "Charts & Graphs", "Matrices & Strategy Frameworks"]
    for idx_cat, cat_name in enumerate(cats):
        with cols_grid[idx_cat % 2]:
            st.markdown(f"**{cat_name}**")
            for idx_item, (m_cat, m_name, m_desc, m_steps, m_tools, _) in enumerate(ANALYTICS_CATALOG):
                if m_cat != cat_name:
                    continue
                if not any(t in tools_filter for t in m_tools):
                    continue
                if not any(s in steps_filter for s in m_steps):
                    continue
                chk_key = f"pr_m_{idx_cat}_{idx_item}"
                default_checked = idx_item < 2
                if st.checkbox(f"**{m_name}** — _{m_desc}_ `[{', '.join(m_steps)} | {', '.join(m_tools)}]`", value=default_checked, key=chk_key):
                    selected_methods.append(m_name)

    custom_raw = st.text_input("Additional custom KPIs or methods (comma-separated)", value="", key="pr_custom")
    if custom_raw.strip():
        for extra in [x.strip() for x in custom_raw.split(",") if x.strip()]:
            if extra not in selected_methods:
                selected_methods.append(extra)

    st.markdown("#### Descriptive · Diagnostic · Predictive · Prescriptive Proposal Summary")
    ladder_df = build_ladder_tool_breakdown(
        selected_methods=selected_methods,
        active_tools=tools_filter,
        active_steps=steps_filter,
    )
    st.dataframe(ladder_df, use_container_width=True, hide_index=True)

    pdf_bytes = build_proposal_pdf(
        client_org=client_org,
        offer_name=offer_choice,
        decision_text=decision_text,
        tools_selected=tools_filter,
        steps_selected=steps_filter,
        methods_selected=selected_methods,
        ladder_df=ladder_df,
        fee_amount=int(fee_amount),
        valid_until=date.today() + timedelta(days=30),
    )
    if pdf_bytes:
        st.download_button(
            "Download Scope & Proposal PDF",
            data=pdf_bytes,
            file_name="MAREC_Scope_and_Proposal.pdf",
            mime="application/pdf",
            key="dl_pr_pdf",
        )


# ---------------------------------------------------------------------------
# Clean & Mask Data
# ---------------------------------------------------------------------------
elif view == VIEW_CLEAN:
    st.subheader("Clean & Mask Data")
    st.write(f"Flagged & masked identifier columns: {', '.join(flagged_cols) if flagged_cols else 'None'}")
    l_col, r_col = st.columns(2)
    with l_col:
        st.markdown("**Cleaned Source Data**")
        st.dataframe(raw_df, use_container_width=True, hide_index=True)
    with r_col:
        st.markdown("**Masked Safe Data (Numbers Preserved)**")
        st.dataframe(masked_df, use_container_width=True, hide_index=True)


# ---------------------------------------------------------------------------
# Check an AI Tool
# ---------------------------------------------------------------------------
elif view == VIEW_VAL:
    st.subheader("Independent AI & Workforce Tool Validation")
    num_cols = list(raw_df.select_dtypes(include=["number"]).columns)
    if len(num_cols) >= 2:
        act_c = st.selectbox("Actuals column", num_cols, index=0, key="val_act")
        fcst_c = st.selectbox("Forecast column", num_cols, index=min(1, len(num_cols) - 1), key="val_fcst")
        s_act = pd.to_numeric(raw_df[act_c], errors="coerce").dropna()
        s_fcst = pd.to_numeric(raw_df[fcst_c], errors="coerce").reindex(s_act.index).dropna()
        common_idx = s_act.index.intersection(s_fcst.index)
        if len(common_idx) > 0 and s_act.loc[common_idx].abs().sum() > 0:
            wape = float((s_fcst.loc[common_idx] - s_act.loc[common_idx]).abs().sum() / s_act.loc[common_idx].abs().sum() * 100.0)
            bias = float((s_fcst.loc[common_idx] - s_act.loc[common_idx]).sum() / s_act.loc[common_idx].sum() * 100.0)
            verdict = "GO" if wape <= 15 and abs(bias) <= 5 else ("FIX" if wape <= 30 else "HOLD")
            m1, m2, m3 = st.columns(3)
            m1.metric("Verdict", verdict)
            m2.metric("WAPE", f"{wape:.1f}%")
            m3.metric("Bias", f"{bias:+.1f}%")


# ---------------------------------------------------------------------------
# 30-Day Diagnostic
# ---------------------------------------------------------------------------
elif view == VIEW_DIAG:
    st.subheader("30-Day Diagnostic (5 Phases x 4 Analytics Steps)")
    for p in ENGAGEMENT_PHASES:
        if steps_filter and not any(s.lower() in p["steps"].lower() for s in steps_filter):
            continue
        with st.expander(f"Phase {p['phase_num']}: {p['title']} ({p['steps']})", expanded=True):
            st.write(f"**HR Analytics:** {p['hr']}")
            st.write(f"**People Analytics:** {p['people']}")
            st.write(f"**Consulting:** {p['consulting']}")


# ---------------------------------------------------------------------------
# AI Safety Checklist
# ---------------------------------------------------------------------------
elif view == VIEW_SAFETY:
    st.subheader("AI Safety & Governance Checklist")
    checks = [
        "Mask PII, HR, HIPAA, and proprietary IP before public AI use",
        "Keep a named human approver for decisions affecting people",
        "Check outputs, sources, and baseline accuracy",
        "Audit fairness across departments, shifts, or cohorts",
        "Monitor drift after rollout with a rollback plan",
    ]
    for i, item in enumerate(checks):
        st.checkbox(item, value=True, key=f"safe_{i}")


# ---------------------------------------------------------------------------
# 5-Phase Checklist
# ---------------------------------------------------------------------------
elif view == VIEW_CHECK:
    st.subheader("5-Phase Consultant Checklist")
    for p in ENGAGEMENT_PHASES:
        st.checkbox(f"Phase {p['phase_num']}: {p['title']} — {p['consulting']}", key=f"chk5_{p['phase_num']}")


# ---------------------------------------------------------------------------
# Developer Code
# ---------------------------------------------------------------------------
elif view == VIEW_DEV:
    st.subheader("Developer Reference Snippets")
    st.code(
        "# Python & R summary snippet\n"
        "df.groupby('department')['overtime_hours'].agg(['count', 'mean', 'sum'])",
        language="python",
    )