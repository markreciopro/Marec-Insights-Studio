from __future__ import annotations

import base64
import hashlib
import hmac
import io
import os
import re
import secrets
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
    from PIL import Image, ImageDraw
except Exception:
    Image = None
    ImageDraw = None


# ---------------------------------------------------------------------------
# Brand & Metadata
# ---------------------------------------------------------------------------
APP_DIR = Path(__file__).resolve().parent
LOGO_PATH = APP_DIR / "assets" / "logo.png"
SIG_PATH = APP_DIR / "assets" / "signature.png"
LOGO_URL = (
    "https://raw.githubusercontent.com/markreciopro/marec_insights/main/"
    "da6f48_ac636927f1fd4856b1f0515eaa8435e5~mv2.png"
)
SITE_URL = "https://marec.site"
LINKEDIN_URL = "https://www.linkedin.com/in/marecio/"
FOUNDER_NAME = "Mark Anthony Recio, MBA"
FOUNDER_ROLE = "Founder & Principal Consultant"
CONTACT_EMAIL = "mark.recio@marec.site"
CONTACT_PHONE = "(702) 695-8470"
ALT_PHONE = "(702) 763-2573"
TAGLINE = "Revenue up, labor down. This is the goal."

OFFERS: List[Dict[str, object]] = [
    {
        "name": "Independent AI & Workforce Tool Validation",
        "weeks": 2,
        "default_fee": 3500,
        "deliverables": [
            "Data & readiness audit across all uploaded worksheet tabs",
            "Backtest error (WAPE/bias), rule check & k-anonymity audit",
            "GO / FIX / HOLD verdict memo & drift monitoring plan",
        ],
    },
    {
        "name": "30-Day People Analytics & Strategy Diagnostic",
        "weeks": 4,
        "default_fee": 5500,
        "deliverables": [
            "Multi-tab standardized dataset + masked copy for approved analysis tools",
            "5-phase x 4-step diagnostic workbook (Power BI, Python, R & SQL scripts)",
            "Ranked action plan with cost, impact, owners & executive readout",
        ],
    },
    {
        "name": "Quarterly Workforce & Strategy Review",
        "weeks": 6,
        "default_fee": 4500,
        "deliverables": [
            "Refreshed KPI scorecards & variance bridges",
            "Accuracy, parity & drift re-check with human sign-off",
            "Quarterly board briefing & next-quarter backlog",
        ],
    },
]

ENGAGEMENT_PHASES: List[Tuple[str, str, str, str]] = [
    ("1", "Frame the decision", "Descriptive -> Diagnostic", "Define KPIs once, lock boundaries, and agree owners & success measures."),
    ("2", "Baseline & environment", "Descriptive", "Drop leaks, reconcile all tabs, standardize labels/dates, and mask before analysis."),
    ("3", "Diagnose", "Diagnostic", "Test drivers, overtime variances, retention cohorts & fairness parity."),
    ("4", "Decide", "Predictive & Prescriptive", "Model forecasts, risk bounds (P10/P50/P90) & RICE-ranked options."),
    ("5", "Act & monitor", "Prescriptive", "Publish scorecards, track drift with human approval & review results."),
]


# ---------------------------------------------------------------------------
# Safe Logo & UI Helpers
# ---------------------------------------------------------------------------
def _fallback_emblem_png(px: int = 180) -> Optional[bytes]:
    if Image is None or ImageDraw is None:
        return None
    size = max(int(px), 96)
    canvas = Image.new("RGBA", (size, size), (9, 21, 46, 255))
    d = ImageDraw.Draw(canvas)
    pad = int(0.1 * size)
    d.arc([pad, pad, size - pad, size - pad], start=130, end=60, fill=(34, 211, 238, 255), width=max(4, int(0.08 * size)))
    r = int(0.09 * size)
    cx, cy = int(0.5 * size), int(0.38 * size)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(236, 72, 153, 255))
    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue()


def _verify_png_bytes(raw: Optional[bytes]) -> Optional[bytes]:
    if not raw or Image is None:
        return None
    try:
        with Image.open(io.BytesIO(raw)) as probe:
            probe.verify()
        img = Image.open(io.BytesIO(raw)).convert("RGBA")
        img.load()
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return None


@lru_cache(maxsize=1)
def _logo_bytes() -> Optional[bytes]:
    if LOGO_PATH.exists():
        try:
            verified = _verify_png_bytes(LOGO_PATH.read_bytes())
            if verified:
                return verified
        except OSError:
            pass
    try:
        req = Request(LOGO_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(req, timeout=8) as resp:
            verified = _verify_png_bytes(resp.read())
            if verified:
                return verified
    except Exception:
        pass
    return _fallback_emblem_png(220)


@lru_cache(maxsize=4)
def _logo_resized(max_w: int = 320, max_h: int = 110) -> Optional[bytes]:
    raw = _logo_bytes()
    if not raw or Image is None:
        return None
    try:
        img = Image.open(io.BytesIO(raw)).convert("RGBA")
        img.load()
        img.thumbnail((max_w, max_h))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return _fallback_emblem_png(180)


def logo_data_uri(max_w: int = 320, max_h: int = 110) -> str:
    data = _logo_resized(max_w, max_h)
    if not data:
        return ""
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def html_block(text: str) -> str:
    return re.sub(r"^\s+", "", text, flags=re.M)


def show_df(df: pd.DataFrame) -> None:
    try:
        st.dataframe(df, width="stretch", hide_index=True)
    except Exception:
        st.dataframe(df, use_container_width=True, hide_index=True)


def dl_button(label: str, data, file_name: str, mime: str, key: str) -> None:
    try:
        st.download_button(label, data=data, file_name=file_name, mime=mime, key=key, width="stretch")
    except Exception:
        st.download_button(label, data=data, file_name=file_name, mime=mime, key=key, use_container_width=True)


st.set_page_config(
    page_title="Marec Insights Studio — HR & People Analytics, AI Validation & Proposal Studio",
    page_icon="🦜",
    layout="wide",
)

st.markdown(
    html_block(
        """
<style>
.marec-hero {
    display: flex; align-items: center; gap: 1.4rem;
    background: linear-gradient(135deg, #060D24 0%, #0D1B38 100%);
    border: 1px solid #1E3A6E; border-radius: 14px;
    padding: 1.15rem 1.5rem; margin-bottom: 1rem;
}
.hero-logo { height: 64px; max-width: 280px; width: auto; border-radius: 8px;
    object-fit: contain; flex-shrink: 0; }
.marec-kicker { color: #22D3EE; font-family: monospace; font-size: 0.84rem;
    font-weight: 700; letter-spacing: 0.04em; margin-bottom: 0.25rem; }
.marec-title { color: #F8FAFC; font-size: 1.7rem; font-weight: 800; line-height: 1.2; margin: 0 0 0.3rem 0; }
.marec-sub { color: #E2E8F0; font-size: 0.95rem; line-height: 1.48; margin: 0; }
.marec-footer { color: #94A3B8; font-size: 0.84rem; margin-top: 1.5rem; padding-top: 0.75rem;
    border-top: 1px solid #1E3A6E; }
</style>
"""
    ),
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Multi-Tab Workbook Loader & Audit-Grade Drop + Masking
# ---------------------------------------------------------------------------
def _sample_workbook_sheets() -> Dict[str, pd.DataFrame]:
    rng = np.random.default_rng(2026)
    props = ["Palms Resort", "palms resort ", "Downtown Hotel", "downtown hotel"]
    depts = ["banq", "Banquets", "hskp", "Housekeeping", "front desk", "Front Desk", "cul", "Culinary"]
    titles = ["Banquet Server", "Banquet Manager", "Room Attendant", "Housekeeping Supervisor", "Front Desk Agent", "Sous Chef"]

    hris_rows = []
    for i in range(60):
        hire = (date.today() - timedelta(days=int(rng.integers(30, 2200)))).strftime("%m/%d/%Y" if i % 2 == 0 else "%Y-%m-%d")
        dob = (date.today() - timedelta(days=int(rng.integers(21 * 365, 62 * 365)))).strftime("%Y-%m-%d")
        hris_rows.append({
            "Employee_ID": f"E{10000 + i}",
            "Full_Name": f"Employee Name {i}",
            "Email": f"emp{i}@example.com",
            "Email_char_len": 16 + (i % 4),
            "Email_has_alert": False,
            "Union_Member": bool(i % 3 == 0),
            "Hire_Date": hire,
            "DOB": dob,
            "Property": props[i % len(props)],
            "Department": depts[i % len(depts)],
            "Job_Title": titles[i % len(titles)],
            "Pay_Rate": round(float(rng.uniform(16.5, 42.0)), 2),
        })

    time_rows = []
    for i in range(60):
        actual = round(float(rng.normal(160, 14)), 1)
        fcst = round(actual * (0.88 if i % 4 == 0 else 0.99), 1)
        ot = round(max(0.0, actual - fcst), 1)
        time_rows.append({
            "Employee_ID": f"E{10000 + i}",
            "Property": props[i % len(props)],
            "Department": depts[i % len(depts)],
            "Pay_Period_End": "03/15/2026" if i % 2 == 0 else "2026-03-15",
            "Actual_Hours": actual,
            "Forecast_Hours": fcst,
            "Overtime_Hours": ot,
            "Gross_Pay": round(actual * 24.5, 2),
        })
    return {"HRIS": pd.DataFrame(hris_rows), "Timekeeping": pd.DataFrame(time_rows)}


def load_all_sheets(uploaded_file) -> Dict[str, pd.DataFrame]:
    if uploaded_file is None:
        return _sample_workbook_sheets()
    name = uploaded_file.name.lower()
    raw_bytes = uploaded_file.getvalue()
    if name.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(raw_bytes))
        return {(Path(uploaded_file.name).stem[:31] or "Sheet1"): df}
    book = pd.read_excel(io.BytesIO(raw_bytes), sheet_name=None)
    if isinstance(book, dict) and book:
        return {str(k)[:31]: v for k, v in book.items()}
    return _sample_workbook_sheets()


def get_mask_secret_key() -> bytes:
    for env_name in ("MAREC_HMAC_SALT", "MASK_SECRET_KEY"):
        val = os.getenv(env_name, "")
        if val:
            return val.encode("utf-8")
        try:
            sec = st.secrets.get(env_name, "")
            if sec:
                return str(sec).encode("utf-8")
        except Exception:
            pass
    if "mask_session_secret" not in st.session_state:
        st.session_state["mask_session_secret"] = secrets.token_hex(32)
    return str(st.session_state["mask_session_secret"]).encode("utf-8")


def keyed_token_48bit(value: str, namespace: str, secret_key: bytes) -> str:
    msg = f"{namespace}|{str(value).strip().upper()}".encode("utf-8")
    digest = hmac.new(secret_key, msg, hashlib.sha256).hexdigest()[:12].upper()
    return f"MASK_{digest}"


_DEPT_MAP = {
    "banq": "Banquets", "banquet": "Banquets", "banquets": "Banquets", "bnq": "Banquets",
    "hsk": "Housekeeping", "hskp": "Housekeeping", "house keeping": "Housekeeping", "housekeeping": "Housekeeping",
    "fd": "Front Desk", "frontdesk": "Front Desk", "front desk": "Front Desk", "front office": "Front Desk",
    "cul": "Culinary", "kitchen": "Culinary", "culinary": "Culinary",
    "f&b": "Food & Beverage", "fb": "Food & Beverage", "food and beverage": "Food & Beverage",
}


def _standardize_label(val: object, kind: str = "generic") -> object:
    if pd.isna(val):
        return np.nan
    s = re.sub(r"\s+", " ", str(val)).strip()
    if not s or s.upper() in ("NA", "N/A", "NULL", "NONE", "-"):
        return np.nan
    low = re.sub(r"[^a-z0-9& ]+", "", s.lower()).strip()
    if kind == "department":
        return _DEPT_MAP.get(low, s.title())
    if kind == "property":
        return re.sub(r"\b(Llc|Inc|Corp|Co)\b\.?", "", s.title(), flags=re.I).strip()
    return s


def clean_before_masking(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [str(c).strip() for c in out.columns]
    out = out.replace(["", "NA", "N/A", "na", "n/a", "NULL", "null", "None", "none", "-"], np.nan)
    for col in out.columns:
        low = col.lower()
        if "dept" in low or "department" in low:
            out[col] = out[col].apply(lambda v: _standardize_label(v, "department"))
        elif "prop" in low or "property" in low or "location" in low or "site" in low:
            out[col] = out[col].apply(lambda v: _standardize_label(v, "property"))
        elif "date" in low or "dob" in low or "birth" in low or "hire" in low or "period" in low:
            parsed = pd.to_datetime(out[col], errors="coerce", format="mixed")
            out[col] = parsed.dt.strftime("%Y-%m-%d").where(parsed.notna(), out[col])
    return out.drop_duplicates().reset_index(drop=True)


def _to_tenure_band(val: object, ref_date: pd.Timestamp) -> object:
    dt = pd.to_datetime(val, errors="coerce")
    if pd.isna(dt):
        return np.nan
    days = max(0, int((ref_date - dt).days))
    if days < 90:
        return "< 90 days"
    if days < 180:
        return "90-180 days"
    if days < 365:
        return "6-12 months"
    if days < 365 * 3:
        return "1-3 years"
    if days < 365 * 5:
        return "3-5 years"
    return "5+ years"


def _to_age_band(val: object, ref_date: pd.Timestamp) -> object:
    dt = pd.to_datetime(val, errors="coerce")
    if pd.isna(dt):
        return np.nan
    age = int((ref_date - dt).days / 365.25)
    if age < 25:
        return "Under 25"
    if age < 35:
        return "25-34"
    if age < 45:
        return "35-44"
    if age < 55:
        return "45-54"
    if age < 65:
        return "55-64"
    return "65+"


def _to_pay_band(val: object) -> object:
    num = pd.to_numeric(val, errors="coerce")
    if pd.isna(num):
        return np.nan
    r = float(num)
    if r >= 250:
        return "< $65k" if r < 65000 else ("$65k-$99.9k" if r < 100000 else "$100k+")
    return "< $20/hr" if r < 20 else ("$20-$29.99/hr" if r < 30 else ("$30-$39.99/hr" if r < 40 else "$40+/hr"))


def _to_job_family(val: object) -> object:
    if pd.isna(val):
        return np.nan
    t = str(val).lower()
    if any(k in t for k in ("manager", "director", "vp", "supervisor", "lead")):
        return "Management / Leadership"
    if any(k in t for k in ("banquet", "server", "bartender", "cook", "chef", "food", "beverage")):
        return "F&B / Banquets / Culinary"
    if any(k in t for k in ("housekeep", "attendant", "custod", "engineer", "maint")):
        return "Housekeeping / Facilities"
    if any(k in t for k in ("front desk", "guest", "concierge", "valet")):
        return "Guest Services / Front Desk"
    return "Operations / General Staff"


DROP_PATTERNS = ("union_member", "union", "_char_len", "_has_alert")
ID_HINTS = ("employee_id", "emp_id", "employee_code", "full_name", "first_name", "last_name", "name", "email", "phone", "ssn", "address")


def mask_dataset_audit_grade(
    cleaned_df: pd.DataFrame,
    secret_key: bytes,
    extra_drop_cols: Optional[List[str]] = None,
) -> Tuple[pd.DataFrame, Dict[str, object]]:
    out = cleaned_df.copy()
    if "Token_Code" in out.columns:
        out = out.drop(columns=["Token_Code"])

    ref_date = pd.Timestamp(date.today())
    log: Dict[str, object] = {"dropped": [], "banded": [], "tokenized": [], "small_group_pct": 0.0}
    extra_set = {c.lower() for c in (extra_drop_cols or [])}

    for col in list(out.columns):
        low = col.lower()
        if any(p in low for p in DROP_PATTERNS) or low in extra_set:
            out = out.drop(columns=[col])
            log["dropped"].append(col)

    for col in list(out.columns):
        low = col.lower()
        if "hire" in low and "date" in low:
            out["Tenure_Band"] = out[col].apply(lambda v: _to_tenure_band(v, ref_date))
            out = out.drop(columns=[col])
            log["banded"].append(f"{col} -> Tenure_Band")
        elif "dob" in low or "birth" in low:
            out["Age_Band"] = out[col].apply(lambda v: _to_age_band(v, ref_date))
            out = out.drop(columns=[col])
            log["banded"].append(f"{col} -> Age_Band")
        elif "job_title" in low or low == "title":
            out["Job_Family"] = out[col].apply(_to_job_family)
            out = out.drop(columns=[col])
            log["banded"].append(f"{col} -> Job_Family")
        elif "pay_rate" in low or "hourly_rate" in low or low == "salary":
            out["Pay_Band"] = out[col].apply(_to_pay_band)
            out = out.drop(columns=[col])
            log["banded"].append(f"{col} -> Pay_Band")

    for col in list(out.columns):
        low = col.lower()
        if any(h in low for h in ID_HINTS) and col not in ("Tenure_Band", "Age_Band", "Job_Family", "Pay_Band"):
            ns = "EMP_ID" if ("emp" in low or "employee" in low) else low
            out[col] = [np.nan if pd.isna(v) else keyed_token_48bit(str(v), ns, secret_key) for v in out[col]]
            log["tokenized"].append(col)

    qi = [c for c in out.columns if c in ("Tenure_Band", "Property", "Department")]
    if qi and len(out) > 0:
        sizes = out.groupby(qi, dropna=False)[qi[0]].transform("size")
        log["small_group_pct"] = round(float((sizes < 5).mean() * 100.0), 1)
    return out, log


def build_combined_excel(sheets_dict: Dict[str, pd.DataFrame]) -> Optional[bytes]:
    buf = io.BytesIO()
    try:
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            for sheet_name, df in sheets_dict.items():
                safe = re.sub(r"[\[\]:*?/\\]+", "_", str(sheet_name)).strip()[:31] or "Sheet"
                df.to_excel(writer, sheet_name=safe, index=False)
        return buf.getvalue()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# WBS, Gantt & Signed Proposal/Contract PDF
# ---------------------------------------------------------------------------
def build_wbs_dataframe(offer_weeks: int, active_sheets: List[str]) -> pd.DataFrame:
    total_days = max(int(offer_weeks) * 7, 14)
    slices = [
        ("1.0", "1.1 Scope & KPI Alignment", "Descriptive -> Diagnostic", "Power BI · Python", 0.00, 0.15, "Signed charter & KPI dictionary"),
        ("2.0", "2.1 Multi-Tab Cleaning, Drop & Masking", "Descriptive", "Python · SQL", 0.15, 0.38, f"Cleaned & masked tabs ({len(active_sheets)} sheets)"),
        ("3.0", "3.1 Root-Cause & Fairness Audit", "Diagnostic", "R Programming · Python", 0.38, 0.62, "Variance bridges, cohorts & k-anonymity check"),
        ("4.0", "4.1 Forecasting & RICE Prioritization", "Predictive & Prescriptive", "Python · R · Tableau", 0.62, 0.85, "Risk bounds & ranked action backlog"),
        ("5.0", "5.1 Rollout, Drift Plan & Readout", "Prescriptive", "Power BI · Tableau", 0.85, 1.00, "Executive scorecard, drift rules & sign-off"),
    ]
    start_dt = date.today()
    rows: List[Dict[str, object]] = []
    for wbs_id, pkg, step, tools, s_frac, e_frac, deliverable in slices:
        s_off = int(round(total_days * s_frac))
        e_off = max(s_off + 2, int(round(total_days * e_frac)))
        rows.append({
            "WBS": wbs_id,
            "Work Package": pkg,
            "Analytics Step": step,
            "Tools": tools,
            "Start": (start_dt + timedelta(days=s_off)).isoformat(),
            "Finish": (start_dt + timedelta(days=e_off)).isoformat(),
            "Deliverable": deliverable,
        })
    return pd.DataFrame(rows)


def build_gantt_figure(wbs_df: pd.DataFrame):
    plot_df = wbs_df.copy()
    plot_df["Start_dt"] = pd.to_datetime(plot_df["Start"])
    plot_df["Finish_dt"] = pd.to_datetime(plot_df["Finish"])
    plot_df["Label"] = plot_df["WBS"] + " " + plot_df["Work Package"]
    fig = px.timeline(
        plot_df,
        x_start="Start_dt",
        x_end="Finish_dt",
        y="Label",
        color="Analytics Step",
        hover_data=["Tools", "Deliverable"],
        title="Engagement Gantt Chart (WBS Schedule)",
    )
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(
        paper_bgcolor="#081226",
        plot_bgcolor="#0D1B38",
        font=dict(color="#F8FAFC"),
        margin=dict(l=20, r=20, t=48, b=24),
        height=300,
    )
    return fig


def build_gantt_png_bytes(wbs_df: pd.DataFrame) -> Optional[bytes]:
    try:
        from matplotlib.figure import Figure
        import matplotlib.dates as mdates

        fig = Figure(figsize=(8.2, 2.7), dpi=150)
        ax = fig.add_subplot(111)
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor("#F8FAFC")

        starts = pd.to_datetime(wbs_df["Start"])
        finishes = pd.to_datetime(wbs_df["Finish"])
        labels = [f"{r['WBS']} {r['Work Package']}" for _, r in wbs_df.iterrows()]
        y_pos = list(range(len(labels)))

        for i in range(len(labels)):
            s_num = mdates.date2num(starts.iloc[i])
            f_num = mdates.date2num(finishes.iloc[i])
            ax.barh(i, max(f_num - s_num, 1.0), left=s_num, height=0.55, color="#0F2347", edgecolor="#22D3EE", linewidth=1.0)

        ax.set_yticks(y_pos)
        ax.set_yticklabels(labels, fontsize=8, color="#0F172A")
        ax.invert_yaxis()
        ax.xaxis_date()
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
        ax.tick_params(axis="x", labelsize=8, colors="#334155")
        ax.grid(axis="x", linestyle="--", alpha=0.5, color="#CBD5E1")
        ax.set_title("Scope WBS Gantt Schedule", fontsize=10, fontweight="bold", color="#092347")
        fig.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format="PNG", dpi=150)
        return buf.getvalue()
    except Exception:
        return None


def build_signed_scope_contract_pdf(
    client_org: str,
    client_contact: str,
    client_title: str,
    client_signed_name: str,
    client_sign_date: str,
    consultant_signed_name: str,
    consultant_sign_date: str,
    offer_name: str,
    fee_amount: int,
    payment_terms: str,
    decision_text: str,
    scope_notes: str,
    wbs_df: pd.DataFrame,
    valid_until: date,
    logo_bytes: Optional[bytes] = None,
    sig_bytes: Optional[bytes] = None,
) -> Optional[bytes]:
    if FPDF is None:
        return None
    try:
        pdf = FPDF(orientation="P", unit="mm", format="Letter")
        pdf.set_margins(13, 13, 13)
        pdf.set_auto_page_break(auto=True, margin=14)
        pdf.add_page()
        w = max(pdf.w - pdf.l_margin - pdf.r_margin, 60.0)
        s = lambda x: str(x).encode("latin-1", errors="replace").decode("latin-1")

        pdf.set_fill_color(6, 13, 36)
        pdf.rect(0, 0, pdf.w, 32, style="F")
        text_x = pdf.l_margin
        if logo_bytes:
            try:
                tmp_logo = APP_DIR / "_tmp_wbs_logo.png"
                tmp_logo.write_bytes(logo_bytes)
                pdf.image(str(tmp_logo), x=pdf.l_margin, y=8, w=42)
                text_x = pdf.l_margin + 46.0
                tmp_logo.unlink(missing_ok=True)
            except Exception:
                pass

        pdf.set_xy(text_x, 6.5)
        pdf.set_text_color(34, 211, 238)
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.cell(max(w - 46, 40), 4, s("SCOPE OF ENGAGEMENT, WBS & CONTRACT"), ln=1)
        pdf.set_xy(text_x, 11.5)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 11.5)
        pdf.cell(max(w - 46, 40), 5.5, s(offer_name[:58]), ln=1)
        pdf.set_xy(text_x, 18)
        pdf.set_text_color(203, 213, 225)
        pdf.set_font("Helvetica", "", 8)
        pdf.cell(max(w - 46, 40), 4.5, s(f"{FOUNDER_NAME} | {CONTACT_EMAIL} | {CONTACT_PHONE}"), ln=1)

        pdf.set_xy(pdf.l_margin, 38)
        pdf.set_text_color(15, 23, 42)
        pdf.set_font("Helvetica", "", 9.2)
        for ln in [
            f"Client: {client_org or 'Prospective Client'}  |  Contact: {client_contact or 'TBD'} ({client_title or 'Executive'})",
            f"Fee: ${fee_amount:,.0f} USD  |  Terms: {payment_terms}  |  Valid Until: {valid_until:%B %d, %Y}",
            f"Decision Supported: {decision_text}",
            f"Deliverables & Notes: {scope_notes.replace(chr(10), ' ; ')}",
        ]:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(w, 4.8, s(ln))

        pdf.ln(2)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_x(pdf.l_margin)
        pdf.cell(w, 6, s("Work Breakdown Structure (WBS)"), ln=1)
        pdf.set_font("Helvetica", "", 7.8)
        for _, r in wbs_df.iterrows():
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(
                w,
                4.4,
                s(f"{r['WBS']} {r['Work Package']} [{r['Analytics Step']}] ({r['Start']} -> {r['Finish']}): {r['Deliverable']}"),
            )

        gantt_png = build_gantt_png_bytes(wbs_df)
        if gantt_png:
            try:
                tmp_gantt = APP_DIR / "_tmp_gantt.png"
                tmp_gantt.write_bytes(gantt_png)
                pdf.ln(2)
                if pdf.get_y() > 185:
                    pdf.add_page()
                pdf.image(str(tmp_gantt), x=pdf.l_margin, w=w)
                tmp_gantt.unlink(missing_ok=True)
            except Exception:
                pass

        if pdf.get_y() > 218:
            pdf.add_page()
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_x(pdf.l_margin)
        pdf.cell(w, 6, s("Execution & Authorization Signatures"), ln=1)

        half_w = (w - 8.0) / 2.0
        y_sig = pdf.get_y() + 2

        pdf.rect(pdf.l_margin, y_sig, half_w, 34)
        if sig_bytes:
            try:
                tmp_sig = APP_DIR / "_tmp_sig.png"
                tmp_sig.write_bytes(sig_bytes)
                pdf.image(str(tmp_sig), x=pdf.l_margin + 4, y=y_sig + 2, h=11)
                tmp_sig.unlink(missing_ok=True)
            except Exception:
                pass
        pdf.set_xy(pdf.l_margin + 3, y_sig + 15)
        pdf.set_font("Helvetica", "B", 8.8)
        pdf.cell(half_w - 6, 4.5, s(f"Consultant: {consultant_signed_name or FOUNDER_NAME}"), ln=1)
        pdf.set_x(pdf.l_margin + 3)
        pdf.set_font("Helvetica", "", 8.2)
        pdf.cell(half_w - 6, 4.5, s(f"Title: {FOUNDER_ROLE}"), ln=1)
        pdf.set_x(pdf.l_margin + 3)
        pdf.cell(half_w - 6, 4.5, s(f"Date Signed: {consultant_sign_date or date.today().isoformat()}"), ln=1)

        rx = pdf.l_margin + half_w + 8.0
        pdf.rect(rx, y_sig, half_w, 34)
        pdf.set_xy(rx + 3, y_sig + 6)
        pdf.set_font("Helvetica", "B", 8.8)
        pdf.cell(half_w - 6, 4.5, s(f"Client Signatory: {client_signed_name or '______________________'}"), ln=1)
        pdf.set_x(rx + 3)
        pdf.set_font("Helvetica", "", 8.2)
        pdf.cell(half_w - 6, 4.5, s(f"Organization: {client_org or '_______________________'}"), ln=1)
        pdf.set_x(rx + 3)
        pdf.cell(half_w - 6, 4.5, s(f"Title: {client_title or '_____________________'}  Date: {client_sign_date or '________'}"), ln=1)

        raw = pdf.output()
        return bytes(raw) if isinstance(raw, (bytes, bytearray)) else str(raw).encode("latin-1")
    except Exception:
        return None


def build_spreadsheet_code_snippets(sheet_name: str, df: pd.DataFrame) -> Dict[str, str]:
    cols = list(df.columns)
    num_cols = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
    metric_col = num_cols[0] if num_cols else (cols[-1] if cols else "value")
    group_col = "Department" if "Department" in cols else (cols[0] if cols else "group_col")
    safe_sheet = re.sub(r"[^A-Za-z0-9_]+", "_", sheet_name).strip("_") or "Sheet1"

    return {
        "Python": f'''import pandas as pd

sheets = pd.read_excel("MAREC_All_Tabs_Cleaned_Masked.xlsx", sheet_name=None)
df = sheets["{sheet_name}"]
summary = df.groupby("{group_col}", dropna=False)["{metric_col}"].agg(rows="count", mean="mean", total="sum").reset_index()
print(summary)
''',
        "R Programming": f'''library(readxl)
library(dplyr)

df <- read_excel("MAREC_All_Tabs_Cleaned_Masked.xlsx", sheet = "{sheet_name}")
summary <- df %>%
  group_by(.data[["{group_col}"]]) %>%
  summarise(rows = n(), mean_val = mean(.data[["{metric_col}"]], na.rm = TRUE), total_val = sum(.data[["{metric_col}"]], na.rm = TRUE), .groups = "drop")
print(summary)
''',
        "Power BI": f'''// DAX Measure for "{sheet_name}"
{safe_sheet}_Total = CALCULATE(SUM('{sheet_name}'[{metric_col}]))
''',
        "SQL": f'''SELECT "{group_col}", COUNT(*) AS row_count, ROUND(AVG(CAST("{metric_col}" AS REAL)), 2) AS avg_val
FROM "{safe_sheet}"
GROUP BY "{group_col}"
ORDER BY avg_val DESC;
''',
    }


# ---------------------------------------------------------------------------
# Hero & Sidebar
# ---------------------------------------------------------------------------
_logo_uri = logo_data_uri(320, 110)
_logo_html = f'<img class="hero-logo" src="{_logo_uri}" alt="Marec Insights logo"/>' if _logo_uri else ""

st.markdown(
    html_block(
        f"""
<div class="marec-hero">
  {_logo_html}
  <div>
    <div class="marec-kicker">POWER BI · PYTHON · R PROGRAMMING · TABLEAU · SQL · {TAGLINE.upper()}</div>
    <h1 class="marec-title">Marec Insights Studio</h1>
    <p class="marec-sub">Multi-tab Excel/CSV intake, drop &amp; A- audit masking (48-bit keyed tokens, Tenure/Job/Pay/Age bands, k-anonymity check), Scope of Engagement &amp; Contract with WBS/Gantt/signatures, and spreadsheet-ready code.</p>
  </div>
</div>
"""
    ),
    unsafe_allow_html=True,
)

with st.sidebar:
    if _logo_uri:
        st.markdown(f'<img src="{_logo_uri}" style="max-width:210px;width:100%;border-radius:6px;margin-bottom:0.4rem;"/>', unsafe_allow_html=True)
    st.caption("Founded by Mark Anthony Recio")
    st.caption(TAGLINE)
    st.divider()
    st.markdown(f"**{FOUNDER_NAME}**")
    st.caption(FOUNDER_ROLE)
    st.caption(CONTACT_EMAIL)
    st.caption(f"{CONTACT_PHONE} · {ALT_PHONE}")
    st.markdown(f"[marec.site]({SITE_URL}) · [LinkedIn]({LINKEDIN_URL})")

uploaded = st.file_uploader("Upload Excel workbook (.xlsx/.xls with all tabs) or CSV", type=["xlsx", "xls", "csv"])
sheets_raw = load_all_sheets(uploaded)
sheet_names = list(sheets_raw.keys())

all_detected_cols = sorted({str(c) for df in sheets_raw.values() for c in df.columns})
default_drops = [c for c in all_detected_cols if any(p in c.lower() for p in ("union", "_char_len", "_has_alert"))]
extra_drop_cols = st.multiselect(
    "Columns to drop before masking (sensitive leaks removed by default)",
    options=all_detected_cols,
    default=default_drops,
    key="drop_cols_sel",
)

secret_key = get_mask_secret_key()
sheets_cleaned: Dict[str, pd.DataFrame] = {}
sheets_masked: Dict[str, pd.DataFrame] = {}
audit_by_sheet: Dict[str, Dict[str, object]] = {}

for s_name, s_df in sheets_raw.items():
    c_df = clean_before_masking(s_df)
    m_df, a_log = mask_dataset_audit_grade(c_df, secret_key, extra_drop_cols=extra_drop_cols)
    sheets_cleaned[s_name] = c_df
    sheets_masked[s_name] = m_df
    audit_by_sheet[s_name] = a_log

active_sheet = st.selectbox("Active worksheet tab", options=sheet_names, key="active_sheet_sel")
cleaned_df = sheets_cleaned[active_sheet]
masked_df = sheets_masked[active_sheet]
audit = audit_by_sheet[active_sheet]

view = st.radio(
    "Workspace view",
    [
        "🧹 Clean, drop & mask (All Tabs)",
        "📝 Scope of Engagement & Contract",
        "💻 Code (Python · R · Power BI · SQL)",
        "✅ Check an AI tool",
    ],
    horizontal=True,
    key="main_view",
)

if view == "🧹 Clean, drop & mask (All Tabs)":
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Worksheet Tabs", len(sheet_names))
    m2.metric("Small Groups (k < 5)", f"{audit['small_group_pct']}%")
    m3.metric("Dropped Cols", len(audit["dropped"]))
    m4.metric("Banded / Tokenized", len(audit["banded"]) + len(audit["tokenized"]))

    combined_export: Dict[str, pd.DataFrame] = {}
    for s_name in sheet_names:
        combined_export[f"Clean_{s_name}"] = sheets_cleaned[s_name]
        combined_export[f"Masked_{s_name}"] = sheets_masked[s_name]
    xlsx_bytes = build_combined_excel(combined_export)
    if xlsx_bytes:
        dl_button(
            "Download All Tabs Workbook (.xlsx — Clean + Masked Copies for Approved Analysis Tools)",
            xlsx_bytes,
            f"MAREC_All_Tabs_Cleaned_Masked_{date.today().isoformat()}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "dl_all_tabs_xlsx",
        )

    c_left, c_right = st.columns(2)
    with c_left:
        st.markdown(f"#### Cleaned Raw — `{active_sheet}` (Restricted)")
        show_df(cleaned_df)
    with c_right:
        st.markdown(f"#### Masked Copy for Approved Analysis Tools — `{active_sheet}`")
        show_df(masked_df)

elif view == "📝 Scope of Engagement & Contract":
    st.subheader("Scope of Engagement & Contract")
    offer_names = [str(o["name"]) for o in OFFERS]
    c1, c2, c3 = st.columns(3)
    client_org = c1.text_input("Client / organization", value="", placeholder="e.g. Desert Horizon Resort", key="c_org")
    client_contact = c2.text_input("Client signatory / contact", value="", placeholder="e.g. VP of Operations", key="c_contact")
    offer_choice = c3.selectbox("Engagement offer", offer_names, index=1, key="c_offer")

    selected_offer = next((o for o in OFFERS if str(o["name"]) == offer_choice), OFFERS[1])
    d1, d2 = st.columns(2)
    fee_amount = d1.number_input("Engagement fee (USD)", min_value=0, value=int(selected_offer["default_fee"]), step=500, key="c_fee")
    payment_terms = d2.selectbox("Payment terms", ["Net 15", "Net 30", "50% Deposit / 50% at Readout"], key="c_terms")

    decision_text = st.text_input("Primary business decision supported", value="Reduce overtime and align staffing across departments", key="c_dec")
    deliverables_default = "\n".join(f"- {item}" for item in selected_offer["deliverables"])  # type: ignore[union-attr]
    scope_notes = st.text_area("Deliverables & contract notes", value=deliverables_default, height=100, key="c_notes")

    phase_df = pd.DataFrame([{"Phase": p, "Title": t, "Analytics Step": stp, "Key Outcome": out} for p, t, stp, out in ENGAGEMENT_PHASES])
    show_df(phase_df)

    wbs_df = build_wbs_dataframe(offer_weeks=int(selected_offer["weeks"]), active_sheets=sheet_names)
    st.markdown("### Work Breakdown Structure (WBS)")
    show_df(wbs_df)

    st.markdown("### Gantt Chart")
    gantt_fig = build_gantt_figure(wbs_df)
    try:
        st.plotly_chart(gantt_fig, width="stretch", key="scope_gantt_chart")
    except Exception:
        st.plotly_chart(gantt_fig, use_container_width=True, key="scope_gantt_chart")

    st.markdown("### Signatures & Contract Authorization")
    sig_l, sig_r = st.columns(2)
    with sig_l:
        st.markdown("**Consultant Signature (MAREC Insights)**")
        consultant_name = st.text_input("Consultant name", value=FOUNDER_NAME, key="sig_c_name")
        consultant_date = st.text_input("Consultant date", value=date.today().isoformat(), key="sig_c_date")
        sig_bytes: Optional[bytes] = _verify_png_bytes(SIG_PATH.read_bytes()) if SIG_PATH.exists() else None
        if sig_bytes:
            st.image(sig_bytes, caption="Saved Signature on File", width=220)
        up_sig = st.file_uploader("Upload / override signature PNG (optional)", type=["png", "jpg", "jpeg"], key="sig_up")
        if up_sig is not None:
            sig_bytes = _verify_png_bytes(up_sig.getvalue()) or up_sig.getvalue()
            st.image(sig_bytes, caption="Uploaded Signature Preview", width=220)
    with sig_r:
        st.markdown("**Client Authorization Section**")
        client_signer = st.text_input("Client authorized signer", value=client_contact, key="sig_cl_name")
        client_title = st.text_input("Client signer title", value="", key="sig_cl_title")
        client_date = st.text_input("Client date signed", value="", placeholder="YYYY-MM-DD", key="sig_cl_date")
        st.checkbox("Client authorizes Scope of Engagement, WBS, Gantt schedule, and fee terms", key="sig_cl_agree")

    pdf_bytes = build_signed_scope_contract_pdf(
        client_org=client_org,
        client_contact=client_contact,
        client_title=client_title,
        client_signed_name=client_signer,
        client_sign_date=client_date,
        consultant_signed_name=consultant_name,
        consultant_sign_date=consultant_date,
        offer_name=offer_choice,
        fee_amount=int(fee_amount),
        payment_terms=payment_terms,
        decision_text=decision_text,
        scope_notes=scope_notes,
        wbs_df=wbs_df,
        valid_until=date.today() + timedelta(days=30),
        logo_bytes=_logo_resized(260, 90),
        sig_bytes=sig_bytes,
    )
    if pdf_bytes:
        dl_button(
            "Download Signed Scope, WBS, Gantt & Contract (PDF)",
            data=pdf_bytes,
            file_name=f"MAREC_Signed_Scope_Contract_{date.today().isoformat()}.pdf",
            mime="application/pdf",
            key="dl_signed_scope_pdf",
        )

elif view == "💻 Code (Python · R · Power BI · SQL)":
    st.subheader(f"Runnable Spreadsheet Code — Tab `{active_sheet}`")
    snippets = build_spreadsheet_code_snippets(active_sheet, masked_df)
    lang_tab = st.selectbox("Select language / platform", ["Python", "R Programming", "Power BI", "SQL"], key="code_lang")
    st.code(snippets[lang_tab], language="python" if lang_tab == "Python" else ("r" if lang_tab == "R Programming" else ("sql" if lang_tab == "SQL" else "dax")))

elif view == "✅ Check an AI tool":
    st.subheader("Independent AI & Workforce Tool Validation")
    num_cols = [c for c in masked_df.columns if pd.api.types.is_numeric_dtype(masked_df[c])]
    if len(num_cols) >= 2:
        a_col = st.selectbox("Actuals column", num_cols, index=0, key="v_act")
        f_col = st.selectbox("Forecast column", num_cols, index=min(1, len(num_cols) - 1), key="v_fcst")
        s_a = pd.to_numeric(masked_df[a_col], errors="coerce").dropna()
        s_f = pd.to_numeric(masked_df[f_col], errors="coerce").reindex(s_a.index).dropna()
        idx = s_a.index.intersection(s_f.index)
        if len(idx) > 0 and s_a.loc[idx].abs().sum() > 0:
            wape = float((s_f.loc[idx] - s_a.loc[idx]).abs().sum() / s_a.loc[idx].abs().sum() * 100.0)
            bias = float((s_f.loc[idx] - s_a.loc[idx]).sum() / s_a.loc[idx].sum() * 100.0)
            verdict = "GO" if wape <= 15 and abs(bias) <= 5 else ("FIX" if wape <= 30 else "HOLD")
            c1, c2, c3 = st.columns(3)
            c1.metric("Verdict", verdict)
            c2.metric("WAPE", f"{wape:.1f}%")
            c3.metric("Bias", f"{bias:+.1f}%")
    show_df(masked_df.head(20))

st.markdown(
    html_block(
        f'<div class="marec-footer">{FOUNDER_NAME} · {FOUNDER_ROLE} · {CONTACT_EMAIL} · {CONTACT_PHONE} · <a href="{SITE_URL}" style="color:#22D3EE;">marec.site</a></div>'
    ),
    unsafe_allow_html=True,
)