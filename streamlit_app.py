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


@lru_cache(maxsize=4)
def _logo_resized(max_px: int) -> Optional[bytes]:
    raw = _logo_bytes()
    if not raw or Image is None:
        return None
    try:
        with Image.open(io.BytesIO(raw)) as probe:
            probe.verify()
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


def logo_image(max_px: int = 256):
    data = _logo_resized(max_px)
    if data and Image is not None:
        try:
            img = Image.open(io.BytesIO(data)).convert("RGBA")
            img.load()
            return img
        except Exception:
            return None
    return None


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


def dl_button(label: str, data, file_name: str, mime: str, key: str) -> None:
    try:
        st.download_button(label, data=data, file_name=file_name, mime=mime, key=key, width="stretch")
    except Exception:
        st.download_button(label, data=data, file_name=file_name, mime=mime, key=key, use_container_width=True)


def build_excel_bytes(sheets: Dict[str, pd.DataFrame]) -> Optional[bytes]:
    buf = io.BytesIO()
    try:
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            for s_name, df in sheets.items():
                safe_name = re.sub(r"[\[\]:*?/\\]+", "_", str(s_name)).strip()[:31] or "Sheet"
                df.to_excel(writer, sheet_name=safe_name, index=False)
        return buf.getvalue()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Audit Fix 1: Secret-keyed 48-bit HMAC tokens (consistent across tabs)
# ---------------------------------------------------------------------------
def get_mask_secret_key() -> bytes:
    """Returns a secret key from st.secrets if configured, else a per-session secret kept out of exports."""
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
    """48-bit (12 hex chars) keyed HMAC-SHA256 token. Consistent for the same ID across all tabs."""
    msg = f"{namespace}|{str(value).strip().upper()}".encode("utf-8")
    digest = hmac.new(secret_key, msg, hashlib.sha256).hexdigest()[:12].upper()
    return f"MASK_{digest}"


# ---------------------------------------------------------------------------
# Audit Fix 5: Clean & standardize BEFORE masking (property, dept, dates)
# ---------------------------------------------------------------------------
_DEPT_MAP = {
    "banq": "Banquets", "banquet": "Banquets", "banquets": "Banquets", "bnq": "Banquets",
    "hsk": "Housekeeping", "hskp": "Housekeeping", "house keeping": "Housekeeping", "housekeeping": "Housekeeping",
    "fd": "Front Desk", "frontdesk": "Front Desk", "front desk": "Front Desk", "front office": "Front Desk",
    "cul": "Culinary", "kitchen": "Culinary", "culinary": "Culinary", "f&b kitchen": "Culinary",
    "f&b": "Food & Beverage", "fb": "Food & Beverage", "food and beverage": "Food & Beverage",
    "eng": "Engineering", "maint": "Engineering", "maintenance": "Engineering", "engineering": "Engineering",
    "sec": "Security", "security": "Security",
    "hr": "Human Resources", "human resources": "Human Resources",
    "fin": "Finance", "accounting": "Finance", "finance": "Finance",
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


def _standardize_date_series(series: pd.Series) -> pd.Series:
    parsed = pd.to_datetime(series, errors="coerce", format="mixed")
    return parsed.dt.strftime("%Y-%m-%d").where(parsed.notna(), np.nan)


def clean_before_masking(df: pd.DataFrame) -> pd.DataFrame:
    """Standardizes spellings (property, department) and date formats (YYYY-MM-DD)
    on BOTH the Cleaned Raw and Masked datasets so they match 1-to-1."""
    out = df.copy()
    out.columns = [str(c).strip() for c in out.columns]
    out = out.replace(["", "NA", "N/A", "na", "n/a", "NULL", "null", "None", "none", "-"], np.nan)

    for col in out.columns:
        low = col.lower()
        if "dept" in low or "department" in low:
            out[col] = out[col].apply(lambda v: _standardize_label(v, "department"))
        elif "prop" in low or "property" in low or "location" in low or "site" in low:
            out[col] = out[col].apply(lambda v: _standardize_label(v, "property"))
        elif "date" in low or "dob" in low or "birth" in low or "hire" in low:
            out[col] = _standardize_date_series(out[col])
        elif pd.api.types.is_object_dtype(out[col]) or pd.api.types.is_string_dtype(out[col]):
            out[col] = out[col].apply(lambda v: re.sub(r"\s+", " ", str(v)).strip() if isinstance(v, str) else v)

    return out.drop_duplicates().reset_index(drop=True)


# ---------------------------------------------------------------------------
# Audit Fixes 2, 3, 4: Bands (Tenure, Job Family, Pay, Age) & Leak Dropping
# ---------------------------------------------------------------------------
def _to_tenure_band(hire_date_val: object, ref_date: pd.Timestamp) -> object:
    dt = pd.to_datetime(hire_date_val, errors="coerce")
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


def _to_age_band(dob_val: object, ref_date: pd.Timestamp) -> object:
    dt = pd.to_datetime(dob_val, errors="coerce")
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


def _to_pay_band(rate_val: object) -> object:
    num = pd.to_numeric(rate_val, errors="coerce")
    if pd.isna(num):
        return np.nan
    r = float(num)
    if r >= 250:  # likely annual salary
        if r < 45000:
            return "< $45k"
        if r < 65000:
            return "$45k-$64.9k"
        if r < 90000:
            return "$65k-$89.9k"
        if r < 120000:
            return "$90k-$119.9k"
        return "$120k+"
    if r < 15:
        return "< $15/hr"
    if r < 20:
        return "$15-$19.99/hr"
    if r < 25:
        return "$20-$24.99/hr"
    if r < 30:
        return "$25-$29.99/hr"
    if r < 40:
        return "$30-$39.99/hr"
    return "$40+/hr"


def _to_job_family(title_val: object) -> object:
    if pd.isna(title_val):
        return np.nan
    t = str(title_val).lower()
    if any(k in t for k in ("manager", "director", "vp", "chief", "supervisor", "lead", "head")):
        return "Management / Leadership"
    if any(k in t for k in ("banquet", "server", "bartender", "cook", "chef", "steward", "food", "beverage", "busser")):
        return "F&B / Banquets / Culinary"
    if any(k in t for k in ("housekeep", "room attendant", "custod", "janitor", "laundry", "engineer", "maint")):
        return "Housekeeping / Facilities"
    if any(k in t for k in ("front desk", "guest", "concierge", "bell", "valet", "reception")):
        return "Guest Services / Front Desk"
    if any(k in t for k in ("hr", "human resource", "recruit", "payroll", "admin", "account", "finance", "analyst")):
        return "HR / Finance / Admin"
    return "Operations / General Staff"


DROP_SENSITIVE_PATTERNS = ("union_member", "union", "_char_len", "_has_alert", "email_char_len", "email_has_alert")
DIRECT_ID_HINTS = ("employee_id", "emp_id", "employee_code", "full_name", "first_name", "last_name", "name", "email", "mail", "phone", "mobile", "ssn", "address")


def mask_dataset_audit_grade(cleaned_df: pd.DataFrame, secret_key: bytes) -> Tuple[pd.DataFrame, Dict[str, object]]:
    """Applies all 6 audit fixes to produce a high-utility, k-anonymity-checked masked copy."""
    out = cleaned_df.copy()
    ref_date = pd.Timestamp(date.today())
    audit_log: Dict[str, object] = {
        "tokenized_cols": [],
        "dropped_cols": [],
        "generalized_cols": [],
        "token_bits": "48-bit keyed HMAC-SHA256",
    }

    # 1. Drop metadata & sensitive status leaks (Email_char_len, Email_has_alert, Union_Member)
    for col in list(out.columns):
        low = col.lower()
        if any(p in low for p in DROP_SENSITIVE_PATTERNS):
            out = out.drop(columns=[col])
            audit_log["dropped_cols"].append(col)

    # 2. Generalize quasi-identifiers & convert pay/DOB to analytical bands
    for col in list(out.columns):
        low = col.lower()
        if "hire" in low and "date" in low:
            out["Tenure_Band"] = out[col].apply(lambda v: _to_tenure_band(v, ref_date))
            out = out.drop(columns=[col])
            audit_log["generalized_cols"].append(f"{col} -> Tenure_Band")
        elif "dob" in low or "birth" in low:
            out["Age_Band"] = out[col].apply(lambda v: _to_age_band(v, ref_date))
            out = out.drop(columns=[col])
            audit_log["generalized_cols"].append(f"{col} -> Age_Band")
        elif "job_title" in low or low == "title":
            out["Job_Family"] = out[col].apply(_to_job_family)
            out = out.drop(columns=[col])
            audit_log["generalized_cols"].append(f"{col} -> Job_Family")
        elif "pay_rate" in low or "hourly_rate" in low or low == "salary" or low == "wage":
            out["Pay_Band"] = out[col].apply(_to_pay_band)
            out = out.drop(columns=[col])
            audit_log["generalized_cols"].append(f"{col} -> Pay_Band")

    # 3. Tokenize direct identifiers with 48-bit keyed HMAC (consistent across tabs)
    for col in list(out.columns):
        low = col.lower()
        if any(h in low for h in DIRECT_ID_HINTS) and col not in ("Tenure_Band", "Age_Band", "Job_Family", "Pay_Band"):
            ns = "EMP_ID" if ("emp" in low or "employee" in low) else low
            out[col] = [
                np.nan if pd.isna(v) else keyed_token_48bit(str(v), ns, secret_key)
                for v in out[col]
            ]
            audit_log["tokenized_cols"].append(col)

    # 4. Re-identification check (k < 5 on Tenure_Band + Property + Department)
    qi_cols = [c for c in out.columns if c in ("Tenure_Band", "Property", "property", "Department", "department")]
    small_group_pct = 0.0
    if qi_cols and len(out) > 0:
        grp_sizes = out.groupby(qi_cols, dropna=False)[qi_cols[0]].transform("size")
        small_group_pct = round(float((grp_sizes < 5).mean() * 100.0), 1)
    audit_log["qi_cols"] = qi_cols
    audit_log["small_group_pct"] = small_group_pct
    audit_log["reid_passed"] = small_group_pct <= 15.0

    return out, audit_log


def _sample_hris_df() -> pd.DataFrame:
    rng = np.random.default_rng(2026)
    props = ["Palms Resort", "palms resort ", "Downtown Hotel", "downtown hotel"]
    depts = ["banq", "Banquets", "hskp", "Housekeeping", "front desk", "Front Desk", "cul", "Culinary"]
    titles = ["Banquet Server", "Banquet Manager", "Room Attendant", "Housekeeping Supervisor", "Front Desk Agent", "Sous Chef"]
    rows = []
    for i in range(60):
        hire = (date.today() - timedelta(days=int(rng.integers(30, 2200)))).strftime("%m/%d/%Y" if i % 2 == 0 else "%Y-%m-%d")
        dob = (date.today() - timedelta(days=int(rng.integers(21 * 365, 62 * 365)))).strftime("%Y-%m-%d")
        rows.append({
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
            "Actual_Hours": round(float(rng.normal(160, 14)), 1),
            "Overtime_Hours": round(float(rng.uniform(0, 12)), 1),
            "Gross_Pay": round(float(rng.uniform(2800, 6200)), 2),
        })
    return pd.DataFrame(rows)


def build_proposal_pdf_bytes(client_org: str, offer_name: str, decision_text: str, fee_amount: int) -> Optional[bytes]:
    if FPDF is None:
        return None
    try:
        pdf = FPDF(orientation="P", unit="mm", format="Letter")
        pdf.set_margins(14, 14, 14)
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()
        w = max(pdf.w - pdf.l_margin - pdf.r_margin, 60.0)
        s = lambda x: str(x).encode("latin-1", errors="replace").decode("latin-1")

        pdf.set_font("Helvetica", "B", 14)
        pdf.set_text_color(9, 35, 71)
        pdf.set_x(pdf.l_margin)
        pdf.cell(w, 8, s("MAREC Insights - Scope of Engagement & Proposal"), ln=1)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(30, 41, 59)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(w, 5, s(f"Client: {client_org or 'Prospective Client'} | Offer: {offer_name} | Fee: ${fee_amount:,.0f} USD"))
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(w, 5, s(f"Prepared by: {FOUNDER_NAME} ({FOUNDER_ROLE}) | {CONTACT_EMAIL} | {CONTACT_PHONE}"))
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(w, 5, s(f"Decision: {decision_text or 'Workforce & analytics alignment'}"))
        raw = pdf.output()
        return bytes(raw) if isinstance(raw, (bytes, bytearray)) else str(raw).encode("latin-1")
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Hero & Sidebar
# ---------------------------------------------------------------------------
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
    <p class="marec-sub">Audit-upgraded HR &amp; People Analytics masking (48-bit keyed tokens, Tenure/Job/Pay/Age bands, clean-before-mask standardization, and k-anonymity check) plus AI validation &amp; proposals.</p>
  </div>
</div>
"""
    ),
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### Marec Insights Studio")
    st.caption(TAGLINE)
    st.divider()
    st.markdown(f"**{FOUNDER_NAME}**")
    st.caption(FOUNDER_ROLE)
    st.caption(CONTACT_EMAIL)
    st.caption(f"{CONTACT_PHONE} · {ALT_PHONE}")
    st.markdown(f"[marec.site]({SITE_URL}) · [LinkedIn]({LINKEDIN_URL})")

uploaded = st.file_uploader("Upload CSV or Excel (optional — sample HRIS data loaded by default)", type=["csv", "xlsx"])
if uploaded is not None:
    try:
        raw_input_df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    except Exception as exc:
        st.warning(f"Could not read file ({exc}); using sample HRIS data.")
        raw_input_df = _sample_hris_df()
else:
    raw_input_df = _sample_hris_df()

# Step 1: Clean BEFORE masking so Cleaned Raw and Masked match 1-to-1
cleaned_raw_df = clean_before_masking(raw_input_df)
secret_key = get_mask_secret_key()
masked_df, audit = mask_dataset_audit_grade(cleaned_raw_df, secret_key)

view = st.radio(
    "Workspace view",
    [
        "🧹 Clean & mask data (Audit A-)",
        "📝 Scope of Engagement & Proposal",
        "✅ Check an AI tool",
    ],
    horizontal=True,
    key="main_view",
)

if view == "🧹 Clean & mask data (Audit A-)":
    reid_ok = bool(audit["reid_passed"])
    label_status = (
        "PASS — masked copy for approved analysis tools"
        if reid_ok
        else f"REVIEW — {audit['small_group_pct']}% in small groups (k < 5); masked copy for approved analysis tools only"
    )
    if reid_ok:
        st.success(f"**Re-identification Check:** {label_status}")
    else:
        st.warning(f"**Re-identification Check:** {label_status}")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Token Strength", "48-bit keyed")
    m2.metric("Small Groups (k < 5)", f"{audit['small_group_pct']}%")
    m3.metric("Leaked / Dropped Cols", len(audit["dropped_cols"]))
    m4.metric("Generalized / Banded", len(audit["generalized_cols"]))

    with st.expander("Audit Compliance Log (all 6 fixes applied)", expanded=True):
        st.write(f"- **Token design:** {audit['token_bits']} (secret kept outside export; consistent across tabs).")
        st.write(f"- **Tokenized direct IDs:** {', '.join(audit['tokenized_cols']) or 'None'}")
        st.write(f"- **Generalized / banded columns:** {', '.join(audit['generalized_cols']) or 'None'}")
        st.write(f"- **Dropped metadata/sensitive columns:** {', '.join(audit['dropped_cols']) or 'None'}")
        st.write(f"- **Quasi-identifiers tested for k < 5:** {', '.join(audit['qi_cols']) or 'None'}")

    xlsx_bytes = build_excel_bytes({
        "Cleaned_Raw": cleaned_raw_df,
        "Masked_Approved_Tools": masked_df,
    })
    if xlsx_bytes:
        dl_button(
            "Download Combined Workbook (.xlsx — Cleaned_Raw + Masked_Approved_Tools)",
            xlsx_bytes,
            f"MAREC_Cleaned_And_Masked_{date.today().isoformat()}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "dl_audit_xlsx",
        )

    c_left, c_right = st.columns(2)
    with c_left:
        st.markdown("#### Cleaned Raw Data (Restricted — Standardized First)")
        show_df(cleaned_raw_df)
    with c_right:
        st.markdown("#### Masked Copy for Approved Analysis Tools")
        show_df(masked_df)

elif view == "📝 Scope of Engagement & Proposal":
    st.subheader("Scope of Engagement & Proposal")
    c1, c2, c3 = st.columns(3)
    client_org = c1.text_input("Client / organization", value="", key="p_org")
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
    decision_text = st.text_input("Decision supported", value="Reduce overtime and align staffing", key="p_dec")
    pdf_data = build_proposal_pdf_bytes(client_org, offer_name, decision_text, int(fee_amount))
    if pdf_data:
        dl_button("Download Proposal PDF", pdf_data, "MAREC_Scope_and_Proposal.pdf", "application/pdf", "dl_prop_pdf")

elif view == "✅ Check an AI tool":
    st.subheader("Independent AI & Workforce Tool Validation")
    st.info("Upload your scheduling/forecasting tab or use the built-in hours and overtime metrics.")
    show_df(masked_df.head(15))

st.markdown(
    html_block(
        f'<div class="marec-footer">{FOUNDER_NAME} · {FOUNDER_ROLE} · {CONTACT_EMAIL} · {CONTACT_PHONE} · <a href="{SITE_URL}" style="color:#22D3EE;">marec.site</a></div>'
    ),
    unsafe_allow_html=True,
)