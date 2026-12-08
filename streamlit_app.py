from __future__ import annotations

import base64
import hashlib
import io
import os
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

try:
    from fpdf import FPDF
except Exception:
    FPDF = None

try:
    from PIL import Image
except Exception:
    Image = None


APP_DIR = Path(__file__).resolve().parent
LOGO_PATH = APP_DIR / "assets" / "marec_parrot_logo.png"
LOGO_URL = (
    "https://raw.githubusercontent.com/markreciopro/marec_insights/main/"
    "da6f48_ac636927f1fd4856b1f0515eaa8435e5~mv2.png"
)
SIGNATURE_PATH = APP_DIR / "assets" / "signature.png"
SIGNATURE_URL = "https://raw.githubusercontent.com/markreciopro/marec_insights/main/signature.png"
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


@lru_cache(maxsize=1)
def _logo_bytes() -> Optional[bytes]:
    if LOGO_PATH.exists():
        try:
            return LOGO_PATH.read_bytes()
        except OSError:
            pass
    try:
        req = Request(LOGO_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(req, timeout=6) as resp:
            return resp.read()
    except Exception:
        return None


@lru_cache(maxsize=8)
def _logo_resized(max_px: int) -> Optional[bytes]:
    raw = _logo_bytes()
    if raw is None or Image is None:
        return raw
    try:
        img = Image.open(io.BytesIO(raw)).convert("RGBA")
        img.thumbnail((max_px, max_px))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return raw


def logo_data_uri(max_px: int = 240) -> str:
    data = _logo_resized(max_px)
    if not data:
        return ""
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def logo_image(max_px: int = 256):
    data = _logo_resized(max_px)
    if data and Image is not None:
        try:
            return Image.open(io.BytesIO(data))
        except Exception:
            return None
    return None


st.set_page_config(
    page_title="Marec Insights Studio — HR & People Analytics, AI Validation & Proposal Studio",
    page_icon=logo_image(64) or "🦜",
    layout="wide",
)

try:
    _sidebar_logo = logo_image(256)
    if _sidebar_logo is not None:
        st.logo(_sidebar_logo)
except Exception:
    pass


def html_block(text: str) -> str:
    return re.sub(r"^\s+", "", text, flags=re.M)


st.markdown(
    html_block(
        """
<style>
.marec-hero {
    display: flex; align-items: center; gap: 1.4rem;
    background: linear-gradient(135deg, #09152E 0%, #0F2347 100%);
    border: 1px solid #1E3A6E; border-radius: 14px;
    padding: 1.2rem 1.6rem; margin-bottom: 1rem;
}
.hero-logo { width: 118px; height: 118px; border-radius: 50%; flex-shrink: 0;
    box-shadow: 0 0 28px rgba(34, 211, 238, 0.25); }
.marec-kicker { color: #22D3EE; font-family: monospace; font-size: 0.85rem;
    font-weight: 700; letter-spacing: 0.04em; margin-bottom: 0.3rem; }
.marec-title { color: #F8FAFC; font-size: 1.75rem; font-weight: 800; line-height: 1.2; margin: 0 0 0.4rem 0; }
.marec-sub { color: #E2E8F0; font-size: 0.97rem; line-height: 1.5; margin: 0 0 0.6rem 0; }
.marec-footer { color: #94A3B8; font-size: 0.85rem; margin-top: 1.5rem; padding-top: 0.75rem;
    border-top: 1px solid #1E3A6E; }
</style>
"""
    ),
    unsafe_allow_html=True,
)


def show_df(df: pd.DataFrame) -> None:
    try:
        st.dataframe(df, width="stretch", hide_index=True)
    except Exception:
        st.dataframe(df, use_container_width=True, hide_index=True)


def show_plot(fig, key: Optional[str] = None) -> None:
    fig.update_layout(
        paper_bgcolor="#081226",
        plot_bgcolor="#0D1B38",
        font=dict(color="#F8FAFC"),
        margin=dict(l=40, r=24, t=42, b=40),
    )
    try:
        st.plotly_chart(fig, width="stretch", key=key)
    except Exception:
        st.plotly_chart(fig, use_container_width=True, key=key)


def dl_button(label: str, data, file_name: str, mime: str, key: str) -> None:
    try:
        st.download_button(label, data=data, file_name=file_name, mime=mime, key=key, width="stretch")
    except Exception:
        st.download_button(label, data=data, file_name=file_name, mime=mime, key=key, use_container_width=True)


def _sample_revenue_management() -> pd.DataFrame:
    rng = np.random.default_rng(2026)
    dates = pd.date_range("2026-01-01", periods=60, freq="D").strftime("%Y-%m-%d")
    revpar = np.round(rng.uniform(120.0, 440.0, size=60), 2)
    adr = np.round(revpar * rng.uniform(1.45, 1.85, size=60), 2)
    trevpar = np.round(revpar * rng.uniform(1.55, 2.20, size=60), 2)
    notes = [
        "Peak convention weekend; strong banquet upsell | Status: Verified",
        "Midweek leisure pace; housekeeping overtime flagged | Status: Review",
        "Group block pickup steady; ADR holds above forecast | Status: Verified",
        "Banquet event order labor variance under review | Status: Pending",
    ]
    return pd.DataFrame({
        "date": dates,
        "revpar": revpar,
        "adr": adr,
        "trevpar": trevpar,
        "operational_note": [notes[i % len(notes)] for i in range(60)],
    })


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


def build_proposal_pdf_bytes(
    client_org: str,
    offer_name: str,
    decision_text: str,
    methods_selected: List[str],
    fee_amount: int,
    valid_until: date,
) -> Optional[bytes]:
    if FPDF is None:
        return None
    try:
        pdf = FPDF(orientation="P", unit="mm", format="Letter")
        pdf.set_margins(14, 14, 14)
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()
        usable_w = max(pdf.w - pdf.l_margin - pdf.r_margin, 60.0)

        def clean_s(val: str) -> str:
            return str(val).encode("latin-1", errors="replace").decode("latin-1")

        pdf.set_font("Helvetica", "B", 14)
        pdf.set_text_color(9, 35, 71)
        pdf.set_x(pdf.l_margin)
        pdf.cell(usable_w, 8, clean_s("MAREC Insights - Scope of Engagement & Proposal"), ln=1)

        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(30, 41, 59)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            usable_w,
            5,
            clean_s(
                f"Client: {client_org or 'Prospective Client'} | Offer: {offer_name}\n"
                f"Prepared by: {FOUNDER_NAME} ({FOUNDER_ROLE}) | {CONTACT_EMAIL} | {CONTACT_PHONE}\n"
                f"Valid until: {valid_until:%B %d, %Y} | Fee: ${fee_amount:,.0f} USD"
            ),
        )
        pdf.ln(3)

        pdf.set_font("Helvetica", "B", 10.5)
        pdf.set_x(pdf.l_margin)
        pdf.cell(usable_w, 6.5, clean_s("Decision & Scope"), ln=1)
        pdf.set_font("Helvetica", "", 9.2)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(usable_w, 5, clean_s(f"Decision: {decision_text or 'Workforce & analytics alignment'}"))
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            usable_w,
            5,
            clean_s(f"Selected Methods & KPIs: {', '.join(methods_selected) if methods_selected else 'Core baseline'}"),
        )
        pdf.ln(2)

        for step_label, step_desc in [
            ("Descriptive", "Baseline KPIs, workforce segmentation, and historical variance tracking."),
            ("Diagnostic", "Root-cause analysis, hypothesis testing, and driver/cohort comparisons."),
            ("Predictive", "Demand/attrition forecasting, scenario bounds, and accuracy checks."),
            ("Prescriptive", "Ranked action plans, staffing/cost options, and drift monitoring."),
        ]:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(usable_w, 4.8, clean_s(f"* {step_label}: {step_desc}"))

        raw = pdf.output()
        return bytes(raw) if isinstance(raw, (bytes, bytearray)) else str(raw).encode("latin-1")
    except Exception:
        return None


_logo_uri = logo_data_uri(240)
_logo_html = f'<img class="hero-logo" src="{_logo_uri}" alt="MAREC Insights parrot logo"/>' if _logo_uri else ""

st.markdown(
    html_block(
        f"""
<div class="marec-hero">
  {_logo_html}
  <div>
    <div class="marec-kicker">POWER BI · PYTHON · R PROGRAMMING · TABLEAU · {TAGLINE.upper()}</div>
    <h1 class="marec-title">Marec Insights Studio</h1>
    <p class="marec-sub">HR &amp; People Analytics, AI Tool Validation, 5-Phase Consulting &amp; Proposal Builder across Descriptive, Diagnostic, Predictive &amp; Prescriptive analytics.</p>
  </div>
</div>
"""
    ),
    unsafe_allow_html=True,
)

# Left sidebar without the removed tool/analytics filters
with st.sidebar:
    st.markdown("### Marec Insights Studio")
    st.caption(TAGLINE)
    st.divider()
    st.markdown(f"**{FOUNDER_NAME}**")
    st.caption(FOUNDER_ROLE)
    st.caption(f"{CONTACT_EMAIL}")
    st.caption(f"{CONTACT_PHONE} · {ALT_PHONE}")
    st.markdown(f"[marec.site]({SITE_URL}) · [LinkedIn]({LINKEDIN_URL})")

uploaded = st.file_uploader("Upload CSV or Excel (optional — sample data loaded by default)", type=["csv", "xlsx"])
if uploaded is not None:
    try:
        raw_df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    except Exception as exc:
        st.warning(f"Could not read file ({exc}); using sample workforce data.")
        raw_df = _sample_workforce_df()
else:
    raw_df = _sample_workforce_df()

masked_df, flagged_cols = mask_sensitive_columns(raw_df)

view = st.radio(
    "Workspace view",
    [
        "📝 Scope of Engagement & Proposal",
        "🧹 Clean & mask data",
        "✅ Check an AI tool",
        "📊 30-day diagnostic",
        "🛡️ AI safety checklist",
        "☑️ 5-phase checklist",
        "💻 Developer code",
    ],
    horizontal=True,
    key="main_view",
)

if view == "📝 Scope of Engagement & Proposal":
    st.subheader("Scope of Engagement & Proposal")
    c1, c2, c3 = st.columns(3)
    client_org = c1.text_input("Client / organization", value="", placeholder="e.g. Desert Horizon Resort", key="p_org")
    offer_name = c2.selectbox(
        "Engagement offer",
        [
            "Independent AI & Workforce Tool Validation",
            "30-Day People Analytics & Strategy Diagnostic",
            "Quarterly Workforce & Strategy Review",
        ],
        key="p_offer",
    )
    fee_amount = c3.number_input("Fee (USD)", min_value=0, value=4500, step=500, key="p_fee")
    decision_text = st.text_input(
        "Decision this scope supports",
        value="Reduce overtime and align staffing across departments",
        key="p_decision",
    )

    method_options = [
        "Headcount, Span of Control & Staffing Ratio KPIs",
        "Turnover, Retention & Tenure Cohort KPIs",
        "Overtime, Wage & Labor Cost % KPIs",
        "Absenteeism, Call-Out, Fill-Rate & Recruiting KPIs",
        "Normal Distribution, Z-Score & Bell-Curve Modeling",
        "Monte Carlo Simulation & Risk Bounds",
        "Hypothesis Testing, A/B & Significance Tests",
        "Regression, Driver & Root-Cause Analysis",
        "Survival, Attrition & Drift Analysis",
        "Workforce Fairness & Parity Audits",
        "Trend Lines, Run Charts & Time-Series Forecasts",
        "Variance Bridges (Waterfall) & Pareto Charts",
        "BCG Growth-Share / Volume-Value Matrix",
        "RICE Prioritization Matrix",
    ]
    selected_methods = st.multiselect(
        "Methods, KPIs, charts & matrices in scope",
        options=method_options,
        default=method_options[:4],
        key="p_methods",
    )

    ladder_summary = pd.DataFrame([
        {"Step": "Descriptive", "Focus": "Baseline KPIs, segmentation & historical actuals", "Platforms": "Power BI · Python · R Programming · Tableau"},
        {"Step": "Diagnostic", "Focus": "Root-cause drivers, variance bridges & hypothesis tests", "Platforms": "R Programming · Python · Power BI · Tableau"},
        {"Step": "Predictive", "Focus": "Demand/attrition forecasts, risk bounds & validation", "Platforms": "Python · R Programming · Tableau · Power BI"},
        {"Step": "Prescriptive", "Focus": "Ranked action plans, cost/benefit options & drift checks", "Platforms": "Power BI · Python · R Programming · Tableau"},
    ])
    show_df(ladder_summary)

    pdf_data = build_proposal_pdf_bytes(
        client_org=client_org,
        offer_name=offer_name,
        decision_text=decision_text,
        methods_selected=selected_methods,
        fee_amount=int(fee_amount),
        valid_until=date.today() + timedelta(days=30),
    )
    if pdf_data:
        dl_button(
            "Download Proposal PDF",
            data=pdf_data,
            file_name="MAREC_Scope_and_Proposal.pdf",
            mime="application/pdf",
            key="dl_proposal_pdf_btn",
        )

elif view == "🧹 Clean & mask data":
    st.subheader("Clean & Mask Data")
    st.write(f"Masked columns: {', '.join(flagged_cols) if flagged_cols else 'None'}")
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("**Source Data**")
        show_df(raw_df)
    with col_b:
        st.markdown("**Masked Data (Numbers Preserved)**")
        show_df(masked_df)

elif view == "✅ Check an AI tool":
    st.subheader("Independent AI & Workforce Tool Validation")
    num_cols = list(raw_df.select_dtypes(include=["number"]).columns)
    if len(num_cols) >= 2:
        a_col = st.selectbox("Actuals column", num_cols, index=0, key="v_act")
        f_col = st.selectbox("Forecast column", num_cols, index=min(1, len(num_cols) - 1), key="v_fcst")
        s_a = pd.to_numeric(raw_df[a_col], errors="coerce").dropna()
        s_f = pd.to_numeric(raw_df[f_col], errors="coerce").reindex(s_a.index).dropna()
        idx = s_a.index.intersection(s_f.index)
        if len(idx) > 0 and s_a.loc[idx].abs().sum() > 0:
            wape = float((s_f.loc[idx] - s_a.loc[idx]).abs().sum() / s_a.loc[idx].abs().sum() * 100.0)
            bias = float((s_f.loc[idx] - s_a.loc[idx]).sum() / s_a.loc[idx].sum() * 100.0)
            verdict = "GO" if wape <= 15 and abs(bias) <= 5 else ("FIX" if wape <= 30 else "HOLD")
            m1, m2, m3 = st.columns(3)
            m1.metric("Verdict", verdict)
            m2.metric("WAPE", f"{wape:.1f}%")
            m3.metric("Bias", f"{bias:+.1f}%")

elif view == "📊 30-day diagnostic":
    st.subheader("30-Day Diagnostic (5 Phases × 4 Analytics Steps)")
    for num, title, step_name, detail in [
        ("1", "Frame the decision", "Descriptive -> Diagnostic", "Define KPIs once, turn questions into testable hypotheses, and agree scope."),
        ("2", "Baseline and environment", "Descriptive", "Reconcile data sources, establish baseline KPIs, and segment workforce cohorts."),
        ("3", "Diagnose", "Diagnostic", "Test root causes, compare segments, and evaluate strategic options."),
        ("4", "Decide", "Predictive & Prescriptive", "Model scenarios, forecast risk bounds, and rank action plans."),
        ("5", "Act and monitor", "Prescriptive", "Publish scorecards, monitor accuracy/drift with human approval, and review outcomes."),
    ]:
        with st.expander(f"Phase {num}: {title} ({step_name})", expanded=True):
            st.write(detail)

elif view == "🛡️ AI safety checklist":
    st.subheader("AI Safety Checklist")
    for i, lbl in enumerate([
        "Mask PII, HR, HIPAA, and proprietary IP before public AI use",
        "Keep a named human approver for decisions affecting people",
        "Verify outputs, sources, and baseline accuracy",
        "Audit fairness across departments, shifts, and cohorts",
        "Monitor drift after rollout with a rollback plan",
    ]):
        st.checkbox(lbl, value=True, key=f"saf_{i}")

elif view == "☑️ 5-phase checklist":
    st.subheader("5-Phase Checklist")
    for i, lbl in enumerate([
        "Phase 1: Decision, owner, metric definitions, and success measures agreed",
        "Phase 2: Baseline data reconciled, masked, and segmented",
        "Phase 3: Root causes tested and strategic options evaluated",
        "Phase 4: Scenarios/forecasts checked and action plan ranked",
        "Phase 5: Scorecard live, drift monitored, and results reviewed",
    ]):
        st.checkbox(lbl, value=False, key=f"phk_{i}")

elif view == "💻 Developer code":
    st.subheader("Developer Code")
    st.code(
        "# Python & R summary example\n"
        "df.groupby('department')[['actual_labor_hours', 'overtime_hours']].mean()",
        language="python",
    )

st.markdown(
    html_block(
        f'<div class="marec-footer">{FOUNDER_NAME} · {FOUNDER_ROLE} · {CONTACT_EMAIL} · {CONTACT_PHONE} · <a href="{SITE_URL}" style="color:#22D3EE;">marec.site</a></div>'
    ),
    unsafe_allow_html=True,
)