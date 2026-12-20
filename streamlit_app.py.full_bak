from __future__ import annotations

import base64
import hashlib
import hmac
import io
import re
import secrets
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
import streamlit as st

try:
    from fpdf import FPDF
except Exception:
    FPDF = None

try:
    from PIL import Image
except Exception:
    Image = None


# ---------------------------------------------------------------------------
# Brand & Metadata
# ---------------------------------------------------------------------------
APP_DIR = Path(__file__).resolve().parent
LOGO_PATH = APP_DIR / "assets" / "marec_parrot_logo.png"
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

CORE_STACK_TOOLS: List[str] = ["Power BI", "Python", "R Programming", "Tableau", "SQL"]
LADDER_STEPS: Tuple[str, ...] = ("Descriptive", "Diagnostic", "Predictive", "Prescriptive")

OFFERS: List[Dict[str, object]] = [
    {
        "name": "Independent AI & Workforce Tool Validation",
        "weeks": 2,
        "default_fee": 3500,
        "summary": "Backtests scheduling, forecasting, or HR AI tools against historical actuals, labor rules, and fairness checks; returns a GO, FIX, or HOLD verdict with a monitoring plan.",
        "deliverables": [
            "Data & readiness audit across uploaded worksheet tabs",
            "Backtest error (WAPE/MAE/bias), rule-violation & k-anonymity report",
            "GO / FIX / HOLD verdict memo & post-rollout drift monitoring plan",
        ],
    },
    {
        "name": "30-Day People Analytics & Strategy Diagnostic",
        "weeks": 4,
        "default_fee": 5500,
        "summary": "Establishes cleaned baselines across HRIS, payroll, and scheduling tabs, tests leadership hypotheses across 5 phases, and delivers a ranked action plan.",
        "deliverables": [
            "Multi-tab standardized dataset + masked copy for approved analysis tools",
            "5-phase × 4-step diagnostic workbook (Power BI, Python, R & SQL scripts)",
            "Prioritized action plan with cost, impact, owners & executive readout",
        ],
    },
    {
        "name": "Quarterly Workforce & Strategy Review",
        "weeks": 6,
        "default_fee": 4500,
        "summary": "Refreshes multi-tab KPIs, re-checks model accuracy and drift, evaluates new questions, and delivers a leadership readout.",
        "deliverables": [
            "Refreshed KPI scorecards & variance bridges",
            "Accuracy, parity & drift re-check with human-in-the-loop sign-off",
            "Quarterly board briefing & next-quarter backlog",
        ],
    },
]

ENGAGEMENT_PHASES: List[Tuple[str, str, str, str]] = [
    ("1", "Frame the decision", "Descriptive -> Diagnostic", "Define KPIs once, lock scope boundaries, and agree owners & success measures."),
    ("2", "Baseline & environment", "Descriptive", "Reconcile all uploaded tabs, standardize labels/dates, and mask before analysis."),
    ("3", "Diagnose", "Diagnostic", "Test drivers, overtime variances, retention cohorts, and fairness parity."),
    ("4", "Decide", "Predictive & Prescriptive", "Model forecasts, risk bounds (P10/P50/P90), and RICE-ranked options."),
    ("5", "Act & monitor", "Prescriptive", "Publish scorecards, track drift with human approval, and review outcomes."),
]


# ---------------------------------------------------------------------------
# Safe Logo Helpers (PIL decode-verified)
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _logo_bytes() -> Optional[bytes]:
    if LOGO_PATH.exists():
        try:
            raw = LOGO_PATH.read_bytes()
            if raw and Image is not None:
                with Image.open(io.BytesIO(raw)) as probe:
                    probe.verify()
                im = Image.open(io.BytesIO(raw)).convert("RGBA")
                im.load()
            return raw
        except Exception:
            pass
    try:
        req = Request(LOGO_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(req, timeout=6) as resp:
            raw = resp.read()
        if raw and Image is not None:
            with Image.open(io.BytesIO(raw)) as probe:
                probe.verify()
            im = Image.open(io.BytesIO(raw)).convert("RGBA")
            im.load()
        return raw
    except Exception:
        return None


@lru_cache(maxsize=4)
def _logo_resized(max_px: int) -> Optional[bytes]:
    raw = _logo_bytes()
    if not raw or Image is None:
        return None
    try:
        img = Image.open(io.BytesIO(raw)).convert("RGBA")
        img.load()
        img.thumbnail((max_px, max_px))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return None


def logo_data_uri(max_px: int = 240) -> str:
    data = _logo_resized(max_px)
    if not data:
        return ""
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


st.set_page_config(
    page_title="Marec Insights Studio — HR & People Analytics, AI Validation & Proposal Studio",
    page_icon="🦜",
    layout="wide",
)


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
.hero-logo { width: 112px; height: 112px; border-radius: 50%; flex-shrink: 0;
    border: 2px solid #22D3EE; box-shadow: 0 0 28px rgba(34, 211, 238, 0.25); }
.marec-kicker { color: #22D3EE; font-family: monospace; font-size: 0.85rem;
    font-weight: 700; letter-spacing: 0.04em; margin-bottom: 0.3rem; }
.marec-title { color: #F8FAFC; font-size: 1.75rem; font-weight: 800; line-height: 1.2; margin: 0 0 0.35rem 0; }
.marec-sub { color: #E2E8F0; font-size: 0.96rem; line-height: 1.5; margin: 0; }
.contract-box { background: #0D1B38; border: 1px solid #1E3A6E; border-radius: 12px;
    padding: 1.15rem 1.35rem; margin: 0.75rem 0 1rem 0; }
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


def dl_button(label: str, data, file_name: str, mime: str, key: str) -> None:
    try:
        st.download_button(label, data=data, file_name=file_name, mime=mime, key=key, width="stretch")
    except Exception:
        st.download_button(label, data=data, file_name=file_name, mime=mime, key=key, use_container_width=True)


# ---------------------------------------------------------------------------
# Multi-Sheet Workbook Loader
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
        sheet_label = Path(uploaded_file.name).stem[:31] or "Sheet1"
        return {sheet_label: df}
    excel_book = pd.read_excel(io.BytesIO(raw_bytes), sheet_name=None)
    if isinstance(excel_book, dict) and excel_book:
        return {str(k)[:31]: v for k, v in excel_book.items()}
    return _sample_workbook_sheets()


# ---------------------------------------------------------------------------
# Audit-Grade Cleaning & 48-Bit Keyed Masking (Consistent Across All Tabs)
# ---------------------------------------------------------------------------
def get_mask_secret_key() -> bytes:
    try:
        sec = st.secrets.get("MASK_SECRET_KEY", "")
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


def mask_dataset_audit_grade(cleaned_df: pd.DataFrame, secret_key: bytes) -> Tuple[pd.DataFrame, Dict[str, object]]:
    out = cleaned_df.copy()
    ref_date = pd.Timestamp(date.today())
    log: Dict[str, object] = {"dropped": [], "banded": [], "tokenized": [], "small_group_pct": 0.0}

    for col in list(out.columns):
        if any(p in col.lower() for p in DROP_PATTERNS):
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
# Branded Proposal & Contract PDF (with Marec Insights logo)
# ---------------------------------------------------------------------------
def build_scope_contract_pdf(
    client_org: str,
    client_contact: str,
    offer_name: str,
    fee_amount: int,
    payment_terms: str,
    decision_text: str,
    scope_notes: str,
    active_sheets: List[str],
    valid_until: date,
) -> Optional[bytes]:
    if FPDF is None:
        return None
    try:
        pdf = FPDF(orientation="P", unit="mm", format="Letter")
        pdf.set_margins(14, 14, 14)
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()
        w = max(pdf.w - pdf.l_margin - pdf.r_margin, 60.0)
        s = lambda x: str(x).encode("latin-1", errors="replace").decode("latin-1")

        # Header banner + logo
        pdf.set_fill_color(9, 21, 46)
        pdf.rect(0, 0, pdf.w, 34, style="F")
        logo_bytes = _logo_resized(140)
        text_x = pdf.l_margin
        if logo_bytes and Image is not None:
            try:
                tmp_logo = APP_DIR / "_tmp_logo_scope.png"
                tmp_logo.write_bytes(logo_bytes)
                pdf.image(str(tmp_logo), x=pdf.l_margin, y=6, w=20, h=20)
                text_x = pdf.l_margin + 24.0
                tmp_logo.unlink(missing_ok=True)
            except Exception:
                pass

        pdf.set_xy(text_x, 7)
        pdf.set_text_color(34, 211, 238)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(w - 24, 4, s("MAREC INSIGHTS - SCOPE OF ENGAGEMENT & CONTRACT"), ln=1)
        pdf.set_xy(text_x, 12)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 12.5)
        pdf.cell(w - 24, 6, s(offer_name[:65]), ln=1)
        pdf.set_xy(text_x, 19)
        pdf.set_text_color(203, 213, 225)
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(w - 24, 4.5, s(f"{FOUNDER_NAME} | {CONTACT_EMAIL} | {CONTACT_PHONE} | {SITE_URL}"), ln=1)

        pdf.set_xy(pdf.l_margin, 40)
        pdf.set_text_color(15, 23, 42)
        pdf.set_font("Helvetica", "", 9.5)
        lines = [
            f"Client / Organization: {client_org or 'Prospective Client'}  |  Contact: {client_contact or 'TBD'}",
            f"Professional Fee: ${fee_amount:,.0f} USD  |  Terms: {payment_terms}  |  Valid Until: {valid_until:%B %d, %Y}",
            f"Uploaded Worksheet Tabs in Scope: {', '.join(active_sheets) if active_sheets else 'Sample HRIS & Timekeeping'}",
            f"Decision Supported: {decision_text}",
            f"Scope & Deliverables: {scope_notes}",
            "",
            "Contract & Data Governance Terms:",
            "1. Confidentiality & Masking: Direct identifiers use 48-bit keyed HMAC tokens; sensitive metadata is dropped; k-anonymity is checked before external sharing.",
            "2. Human-in-the-Loop: Client designates an approving stakeholder before any scheduling, staffing, or AI-assisted output is enacted.",
            "3. Billing & Revisions: Invoices follow the stated terms; up to two structured review rounds are included within the engagement fee.",
            "",
            f"Consultant Signature: {FOUNDER_NAME}, {FOUNDER_ROLE} ______________________   Date: ____________",
            f"Client Authorization: ___________________________   Title: _______________________   Date: ____________",
        ]
        for ln in lines:
            pdf.set_x(pdf.l_margin)
            if ln == "":
                pdf.ln(2.5)
            else:
                pdf.multi_cell(w, 5.2, s(ln))

        raw = pdf.output()
        return bytes(raw) if isinstance(raw, (bytes, bytearray)) else str(raw).encode("latin-1")
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Spreadsheet-Aware Code Generators (Python, R Programming, Power BI, SQL)
# ---------------------------------------------------------------------------
def build_spreadsheet_code_snippets(sheet_name: str, df: pd.DataFrame) -> Dict[str, str]:
    cols = list(df.columns)
    num_cols = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
    metric_col = num_cols[0] if num_cols else (cols[-1] if cols else "value")
    group_col = "Department" if "Department" in cols else (cols[0] if cols else "group_col")
    safe_sheet = re.sub(r"[^A-Za-z0-9_]+", "_", sheet_name).strip("_") or "Sheet1"

    python_code = f'''import pandas as pd

excel_path = "MAREC_Cleaned_And_Masked.xlsx"
sheets = pd.read_excel(excel_path, sheet_name=None)
df = sheets["{sheet_name}"]

print("Loaded tabs:", list(sheets.keys()))
summary = (
    df.groupby("{group_col}", dropna=False)["{metric_col}"]
    .agg(rows="count", mean="mean", total="sum")
    .reset_index()
)
print(summary)
'''

    r_code = f'''library(readxl)
library(dplyr)

path <- "MAREC_Cleaned_And_Masked.xlsx"
sheets <- excel_sheets(path)
print(sheets)

df <- read_excel(path, sheet = "{sheet_name}")
summary <- df %>%
  group_by(.data[["{group_col}"]]) %>%
  summarise(
    rows = n(),
    mean_val = mean(.data[["{metric_col}"]], na.rm = TRUE),
    total_val = sum(.data[["{metric_col}"]], na.rm = TRUE),
    .groups = "drop"
  )
print(summary)
'''

    power_bi_dax = f'''// Power BI DAX Measure (after loading "{sheet_name}" from Excel)
{safe_sheet}_Total_{re.sub(r"[^A-Za-z0-9]+", "_", metric_col)} =
CALCULATE(
    SUM('{sheet_name}'[{metric_col}])
)

// Power Query M (Advanced Editor) to load all tabs:
// let
//     Source = Excel.Workbook(File.Contents("MAREC_Cleaned_And_Masked.xlsx"), null, true),
//     TargetSheet = Source{{[Item="{sheet_name}",Kind="Sheet"]}}[Data]
// in
//     TargetSheet
'''

    sql_code = f'''-- SQLite / DuckDB / PostgreSQL query for imported tab "{safe_sheet}"
SELECT
    "{group_col}",
    COUNT(*) AS row_count,
    ROUND(AVG(CAST("{metric_col}" AS REAL)), 2) AS avg_value,
    ROUND(SUM(CAST("{metric_col}" AS REAL)), 2) AS total_value
FROM "{safe_sheet}"
GROUP BY "{group_col}"
ORDER BY total_value DESC;
'''

    return {
        "Python": python_code,
        "R Programming": r_code,
        "Power BI": power_bi_dax,
        "SQL": sql_code,
    }


# ---------------------------------------------------------------------------
# Hero & Sidebar
# ---------------------------------------------------------------------------
_logo_uri = logo_data_uri(240)
_logo_html = f'<img class="hero-logo" src="{_logo_uri}" alt="MAREC Insights logo"/>' if _logo_uri else ""

st.markdown(
    html_block(
        f"""
<div class="marec-hero">
  {_logo_html}
  <div>
    <div class="marec-kicker">POWER BI · PYTHON · R PROGRAMMING · TABLEAU · SQL · {TAGLINE.upper()}</div>
    <h1 class="marec-title">Marec Insights Studio</h1>
    <p class="marec-sub">Multi-tab workbook intake, audit-grade masking (48-bit keyed tokens, Tenure/Job/Pay/Age bands, k-anonymity check), Scope of Engagement &amp; Contract, and runnable spreadsheet code.</p>
  </div>
</div>
"""
    ),
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### Marec Insights Studio")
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

secret_key = get_mask_secret_key()
sheets_cleaned: Dict[str, pd.DataFrame] = {}
sheets_masked: Dict[str, pd.DataFrame] = {}
audit_by_sheet: Dict[str, Dict[str, object]] = {}

for s_name, s_df in sheets_raw.items():
    c_df = clean_before_masking(s_df)
    m_df, a_log = mask_dataset_audit_grade(c_df, secret_key)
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
        "🧹 Clean & mask data (All Tabs)",
        "📝 Scope of Engagement & Contract",
        "💻 Code (Python · R · Power BI · SQL)",
        "✅ Check an AI tool",
    ],
    horizontal=True,
    key="main_view",
)

if view == "🧹 Clean & mask data (All Tabs)":
    st.caption(f"Loaded {len(sheet_names)} worksheet tab(s): {', '.join(sheet_names)}")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Worksheet Tabs", len(sheet_names))
    m2.metric("Small Groups (k < 5)", f"{audit['small_group_pct']}%")
    m3.metric("Dropped Leak Cols", len(audit["dropped"]))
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
    _offer_weeks_val = int(selected_offer.get("weeks", 4)) if "selected_offer" in locals() and isinstance(selected_offer, dict) else 4
    _client_org_val = client_org if "client_org" in locals() else ""
    _client_contact_val = client_contact if "client_contact" in locals() else ""
    _offer_choice_val = offer_choice if "offer_choice" in locals() else "30-Day People Analytics & Strategy Diagnostic"
    _fee_val = int(fee_amount) if "fee_amount" in locals() else 5500
    _terms_val = payment_terms if "payment_terms" in locals() else "Net 15"
    _dec_val = decision_text if "decision_text" in locals() else "Reduce overtime and align staffing"
    _notes_val = scope_notes if "scope_notes" in locals() else "Multi-tab cleaning, masking, 5-phase diagnostic & readout"
    _sheets_val = sheet_names if "sheet_names" in locals() else ["HRIS", "Timekeeping"]
    _logo_val = _logo_resized(160) if "_logo_resized" in globals() else None
    render_scope_wbs_gantt_and_signatures(
        client_org=_client_org_val,
        client_contact=_client_contact_val,
        offer_name=_offer_choice_val,
        offer_weeks=_offer_weeks_val,
        fee_amount=_fee_val,
        payment_terms=_terms_val,
        decision_text=_dec_val,
        scope_notes=_notes_val,
        active_sheets=_sheets_val,
        logo_bytes=_logo_val,
    )
    st.subheader("Scope of Engagement & Contract")
    offer_names = [str(o["name"]) for o in OFFERS]
    c1, c2, c3 = st.columns(3)
    client_org = c1.text_input("Client / organization", value="", placeholder="e.g. Desert Horizon Resort", key="c_org")
    client_contact = c2.text_input("Client signatory / title", value="", placeholder="e.g. VP of Operations", key="c_contact")
    offer_choice = c3.selectbox("Engagement offer", offer_names, index=1, key="c_offer")

    selected_offer = next((o for o in OFFERS if str(o["name"]) == offer_choice), OFFERS[1])
    d1, d2 = st.columns(2)
    fee_amount = d1.number_input("Engagement fee (USD)", min_value=0, value=int(selected_offer["default_fee"]), step=500, key="c_fee")
    payment_terms = d2.selectbox("Payment terms", ["Net 15", "Net 30", "50% Deposit / 50% at Readout"], key="c_terms")

    decision_text = st.text_input(
        "Primary business decision supported",
        value="Reduce overtime and align staffing across departments while preserving data privacy",
        key="c_dec",
    )
    deliverables_default = "\n".join(f"- {item}" for item in selected_offer["deliverables"])  # type: ignore[union-attr]
    scope_notes = st.text_area("Deliverables & contract notes", value=deliverables_default, height=110, key="c_notes")

    st.markdown(
        html_block(
            f"""
<div class="contract-box">
  <strong>Contract Summary</strong><br>
  Provider: <strong>{FOUNDER_NAME}</strong> ({FOUNDER_ROLE}, MAREC Insights) · {CONTACT_EMAIL} · {CONTACT_PHONE}<br>
  Offer: <strong>{offer_choice}</strong> ({selected_offer["weeks"]} weeks) · Fee: <strong>${fee_amount:,.0f} USD</strong> · Terms: <strong>{payment_terms}</strong><br>
  Tabs Included: <strong>{", ".join(sheet_names)}</strong>
</div>
"""
        ),
        unsafe_allow_html=True,
    )

    st.markdown("#### 5-Phase Engagement × 4-Step Analytics Ladder")
    phase_df = pd.DataFrame([
        {"Phase": p, "Title": t, "Analytics Step": stp, "Key Outcome": out}
        for p, t, stp, out in ENGAGEMENT_PHASES
    ])
    show_df(phase_df)

    pdf_bytes = build_scope_contract_pdf(
        client_org=client_org,
        client_contact=client_contact,
        offer_name=offer_choice,
        fee_amount=int(fee_amount),
        payment_terms=payment_terms,
        decision_text=decision_text,
        scope_notes=scope_notes,
        active_sheets=sheet_names,
        valid_until=date.today() + timedelta(days=30),
    )
    if pdf_bytes:
        dl_button(
            "Download Scope of Engagement & Contract (PDF with Logo)",
            pdf_bytes,
            f"MAREC_Scope_and_Contract_{date.today().isoformat()}.pdf",
            "application/pdf",
            "dl_contract_pdf",
        )

elif view == "💻 Code (Python · R · Power BI · SQL)":
    st.subheader(f"Runnable Spreadsheet Code — Tab `{active_sheet}`")
    snippets = build_spreadsheet_code_snippets(active_sheet, masked_df)
    lang_tab = st.selectbox("Select language / platform", ["Python", "R Programming", "Power BI", "SQL"], key="code_lang")
    st.code(snippets[lang_tab], language="python" if lang_tab == "Python" else ("r" if lang_tab == "R Programming" else ("sql" if lang_tab == "SQL" else "dax")))

    if lang_tab == "Python":
        num_cols = [c for c in masked_df.columns if pd.api.types.is_numeric_dtype(masked_df[c])]
        grp_col = "Department" if "Department" in masked_df.columns else masked_df.columns[0]
        if num_cols and st.button("Run Python preview on active tab", key="run_py_btn"):
            preview = masked_df.groupby(grp_col, dropna=False)[num_cols[0]].agg(["count", "mean", "sum"]).reset_index()
            show_df(preview)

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