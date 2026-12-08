from __future__ import annotations

import base64
import hashlib
import io
import os
import re
import textwrap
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
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch

try:
    from fpdf import FPDF
except Exception:
    FPDF = None

try:
    from pypdf import PdfReader
except Exception:
    PdfReader = None

try:
    from PIL import Image
except Exception:
    Image = None


# ---------------------------------------------------------------------------
# Brand assets & contact constants
# ---------------------------------------------------------------------------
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
GUIDE_URL = "https://raw.githubusercontent.com/markreciopro/marec_insights/main/docs/app.pdf"
FOUNDER_NAME = "Mark Anthony Recio, MBA"
FOUNDER_ROLE = "Founder & Principal Consultant"
CONTACT_EMAIL = "mark.recio@marec.site"
CONTACT_PHONE = "(702) 695-8470"
ALT_PHONE = "(702) 763-2573"
TAGLINE = "Revenue up, labor down. This is the goal."

CORE_STACK_TOOLS: List[str] = ["Power BI", "Python", "R Programming", "Tableau"]
PROPOSAL_TOOLS: List[str] = ["Power BI", "Python", "R Programming", "Tableau", "Excel", "SQL"]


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
    """Renders the circular cyan-to-magenta parrot mark cleanly on a dark background."""
    size = max(int(max_px), 128)
    try:
        from PIL import ImageDraw
        scale = 4
        s = size * scale
        canvas = Image.new("RGBA", (s, s), (6, 17, 38, 255))

        # Build horizontal cyan -> blue -> purple -> magenta gradient mask
        grad_row = np.linspace(0.0, 1.0, s, dtype=np.float32)
        c1 = np.array([34, 211, 238], dtype=np.float32)   # cyan
        c2 = np.array([99, 102, 241], dtype=np.float32)   # indigo/violet
        c3 = np.array([236, 72, 153], dtype=np.float32)   # magenta/pink

        mid = 0.52
        rgb_line = np.zeros((s, 3), dtype=np.float32)
        left_mask = grad_row <= mid
        t_left = np.clip(grad_row[left_mask] / mid, 0.0, 1.0)[:, None]
        rgb_line[left_mask] = (1.0 - t_left) * c1 + t_left * c2

        right_mask = ~left_mask
        t_right = np.clip((grad_row[right_mask] - mid) / (1.0 - mid), 0.0, 1.0)[:, None]
        rgb_line[right_mask] = (1.0 - t_right) * c2 + t_right * c3

        grad_img = Image.fromarray(
            np.broadcast_to(rgb_line.astype(np.uint8)[None, :, :], (s, s, 3)),
            mode="RGB",
        ).convert("RGBA")

        # Draw parrot artwork onto an alpha mask
        mask = Image.new("L", (s, s), 0)
        dm = ImageDraw.Draw(mask)

        pad = int(0.06 * s)
        ring_w = int(0.055 * s)
        # Outer broken ring arc
        dm.arc([pad, pad, s - pad, s - pad], start=125, end=65, fill=255, width=ring_w)

        # Eye circle
        eye_cx, eye_cy = int(0.50 * s), int(0.35 * s)
        eye_r = int(0.068 * s)
        dm.ellipse([eye_cx - eye_r, eye_cy - eye_r, eye_cx + eye_r, eye_cy + eye_r], fill=255)

        # Curved beak on right
        dm.pieslice(
            [int(0.45 * s), int(0.28 * s), int(0.86 * s), int(0.68 * s)],
            start=-45,
            end=55,
            fill=255,
        )
        dm.chord(
            [int(0.50 * s), int(0.32 * s), int(0.82 * s), int(0.62 * s)],
            start=-35,
            end=45,
            fill=0,
        )

        # Wing / crest feathers on lower-left
        feather_boxes = [
            ([int(0.20 * s), int(0.48 * s), int(0.52 * s), int(0.60 * s)], 20, 75, int(0.042 * s)),
            ([int(0.24 * s), int(0.56 * s), int(0.54 * s), int(0.68 * s)], 15, 75, int(0.042 * s)),
            ([int(0.29 * s), int(0.64 * s), int(0.56 * s), int(0.76 * s)], 10, 75, int(0.040 * s)),
        ]
        for fbox, a0, a1, fw in feather_boxes:
            dm.arc(fbox, start=a0, end=a1, fill=255, width=fw)

        # Inner neck contour
        dm.arc(
            [int(0.18 * s), int(0.18 * s), int(0.82 * s), int(0.82 * s)],
            start=135,
            end=265,
            fill=255,
            width=int(0.036 * s),
        )

        parrot_rgba = Image.composite(grad_img, Image.new("RGBA", (s, s), (6, 17, 38, 0)), mask)
        canvas = Image.alpha_composite(canvas, parrot_rgba)
        final_img = canvas.resize((size, size), resample=Image.Resampling.LANCZOS)

        buf = io.BytesIO()
        final_img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return _logo_bytes()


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
    """Strip leading whitespace so Markdown never treats indented HTML as code."""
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
.hero-brand-col { display: flex; flex-direction: column; align-items: center; gap: 0.45rem; flex-shrink: 0; }
.hero-logo { width: 124px; height: 124px; border-radius: 50%; object-fit: cover; display: block; flex-shrink: 0;
    border: 2px solid #22D3EE; box-shadow: 0 0 28px rgba(34, 211, 238, 0.25); }
.hero-logo-caption { color: #F8FAFC; font-size: 0.92rem; font-weight: 700; letter-spacing: 0.03em; text-align: center; }
.marec-kicker { color: #22D3EE; font-family: monospace; font-size: 0.85rem;
    font-weight: 700; letter-spacing: 0.04em; margin-bottom: 0.3rem; }
.marec-title { color: #F8FAFC; font-size: 1.75rem; font-weight: 800; line-height: 1.2; margin: 0 0 0.4rem 0; }
.marec-sub { color: #E2E8F0; font-size: 0.97rem; line-height: 1.5; margin: 0 0 0.6rem 0; }
.chip { display: inline-block; background: #0D1B38; border: 1px solid #1E3A6E; color: #67E8F9;
    border-radius: 999px; padding: 0.15rem 0.7rem; margin: 0 0.4rem 0.3rem 0; font-size: 0.8rem; font-weight: 600; }
.phase-card { background-color: #0D1B38; border: 1px solid #1E3A6E; border-radius: 10px;
    padding: 0.85rem 1rem; margin-bottom: 0.65rem; }
.phase-badge { display: inline-block; background: #164E63; color: #67E8F9; font-family: monospace;
    font-weight: 700; border-radius: 6px; padding: 0.1rem 0.5rem; margin-right: 0.5rem; }
.phase-title { color: #F8FAFC; font-weight: 700; font-size: 1.02rem; margin-bottom: 0.45rem; }
.track-line { border-left: 3px solid #22D3EE; padding-left: 0.65rem; margin: 0.25rem 0;
    color: #CBD5E1; font-size: 0.88rem; }
.track-label { color: #F8FAFC; font-weight: 700; font-family: monospace; display: inline-block; min-width: 165px; }
.track-tools { color: #67E8F9; font-size: 0.84rem; margin-top: 0.35rem; font-weight: 600; }
.offer-card { background-color: #0D1B38; border: 1px solid #1E3A6E; border-radius: 10px;
    padding: 0.8rem 1rem; margin-bottom: 0.6rem; }
.offer-tag { color: #22D3EE; font-family: monospace; font-size: 0.78rem; font-weight: 700; }
.offer-name { color: #F8FAFC; font-weight: 700; font-size: 0.98rem; margin: 0.15rem 0; }
.offer-desc { color: #CBD5E1; font-size: 0.84rem; line-height: 1.4; }
.marec-footer { color: #94A3B8; font-size: 0.85rem; margin-top: 1.5rem; padding-top: 0.75rem;
    border-top: 1px solid #1E3A6E; }
@media (max-width: 768px) {
    .marec-hero { flex-direction: column; align-items: flex-start; gap: 0.9rem; padding: 1rem 1.1rem; }
    .hero-logo { width: 88px; height: 88px; }
    .marec-title { font-size: 1.45rem; }
}
</style>
"""
    ),
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Streamlit version-safe helpers & open-source exporters (.xlsx, .pdf)
# ---------------------------------------------------------------------------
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


def _excel_sheet_safe_name(raw_name: str) -> str:
    cleaned = re.sub(r"[\[\]:*?/\\]+", "_", str(raw_name)).strip()
    return (cleaned or "Sheet")[:31]


def build_excel_bytes(sheets: Dict[str, pd.DataFrame]) -> Optional[bytes]:
    """Builds a downloadable .xlsx workbook (via pandas + openpyxl) from {sheet_name: dataframe}."""
    buf = io.BytesIO()
    try:
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            for s_name, df in sheets.items():
                safe_name = _excel_sheet_safe_name(s_name)
                safe_df = df.copy()
                for col in safe_df.columns:
                    if pd.api.types.is_datetime64_any_dtype(safe_df[col]):
                        safe_df[col] = safe_df[col].dt.strftime("%Y-%m-%d %H:%M:%S")
                safe_df.to_excel(writer, sheet_name=safe_name, index=False)
        return buf.getvalue()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Branded PDF generation helpers (via open-source fpdf2)
# ---------------------------------------------------------------------------
def _latin1_safe(text: str) -> str:
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u00b7": "-",
        "\u25a0": "[#]",
        "\u2192": "->",
        "\u00b1": "+/-",
    }
    out = str(text)
    for k, v in replacements.items():
        out = out.replace(k, v)
    return out.encode("latin-1", errors="replace").decode("latin-1")


def _break_long_tokens(text: str, max_token_len: int = 38) -> str:
    parts = []
    for tok in str(text).split(" "):
        if len(tok) > max_token_len:
            parts.extend([tok[i : i + max_token_len] for i in range(0, len(tok), max_token_len)])
        else:
            parts.append(tok)
    return " ".join(parts)


class _MarecPDF(FPDF if FPDF is not None else object):
    def __init__(self, doc_kicker: str, doc_title: str) -> None:
        super().__init__(orientation="P", unit="mm", format="Letter")
        self.doc_kicker = doc_kicker
        self.doc_title = doc_title
        self.set_margins(left=14.0, top=14.0, right=14.0)
        self.set_auto_page_break(auto=True, margin=16.0)

    def _full_text_width(self) -> float:
        return max(self.w - self.l_margin - self.r_margin, 60.0)

    def add_branded_cover_header(self) -> None:
        self.add_page()
        self.set_fill_color(9, 21, 46)
        self.rect(0, 0, self.w, 36, style="F")

        logo_bytes = _logo_resized(160)
        text_x = self.l_margin
        if logo_bytes and Image is not None:
            try:
                tmp_logo = APP_DIR / "_tmp_pdf_logo.png"
                tmp_logo.write_bytes(logo_bytes)
                self.image(str(tmp_logo), x=self.l_margin, y=6, w=22, h=22)
                text_x = self.l_margin + 26.0
                try:
                    tmp_logo.unlink(missing_ok=True)
                except Exception:
                    pass
            except Exception:
                text_x = self.l_margin

        hdr_w = max(self.w - text_x - self.r_margin, 60.0)
        self.set_xy(text_x, 7)
        self.set_text_color(34, 211, 238)
        self.set_font("Helvetica", "B", 9)
        self.cell(hdr_w, 4, _latin1_safe(self.doc_kicker), ln=1)

        self.set_xy(text_x, 11.5)
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 13)
        self.cell(hdr_w, 6, _latin1_safe(self.doc_title[:68]), ln=1)

        self.set_xy(text_x, 18)
        self.set_text_color(203, 213, 225)
        self.set_font("Helvetica", "", 8.5)
        self.cell(
            hdr_w,
            4.5,
            _latin1_safe(f"Prepared by: {FOUNDER_NAME} ({FOUNDER_ROLE}) | Date: {date.today().isoformat()}"),
            ln=1,
        )
        self.set_xy(text_x, 22.8)
        self.cell(
            hdr_w,
            4.5,
            _latin1_safe(f"Email: {CONTACT_EMAIL} | Direct: {CONTACT_PHONE} | Web: marec.site | linkedin.com/in/marecio"),
            ln=1,
        )
        self.set_xy(self.l_margin, 42)
        self.set_text_color(15, 23, 42)

    def section_heading(self, title: str) -> None:
        if self.get_y() > 245:
            self.add_page()
        self.set_x(self.l_margin)
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(9, 35, 71)
        self.cell(self._full_text_width(), 7, _latin1_safe(title), ln=1)
        self.set_draw_color(34, 211, 238)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2.5)
        self.set_text_color(30, 41, 59)
        self.set_font("Helvetica", "", 9.2)

    def kv_row(self, label: str, value: str) -> None:
        self.set_x(self.l_margin)
        label_w = 50.0
        avail_w = max(self._full_text_width() - label_w, 40.0)
        y_start = self.get_y()
        self.set_font("Helvetica", "B", 9.2)
        self.cell(label_w, 5.2, _latin1_safe(f"{label}:"), ln=0)
        self.set_xy(self.l_margin + label_w, y_start)
        self.set_font("Helvetica", "", 9.2)
        safe_val = _break_long_tokens(_latin1_safe(value or "N/A"), max_token_len=36)
        self.multi_cell(avail_w, 5.2, safe_val, align="L")
        self.set_x(self.l_margin)

    def body_text(self, text: str) -> None:
        self.set_x(self.l_margin)
        self.set_font("Helvetica", "", 9.2)
        self.set_text_color(30, 41, 59)
        safe_txt = _break_long_tokens(_latin1_safe(text), max_token_len=45)
        self.multi_cell(self._full_text_width(), 5.0, safe_txt)
        self.ln(1.5)

    def bullet_list(self, items: List[str]) -> None:
        self.set_font("Helvetica", "", 9.0)
        self.set_text_color(30, 41, 59)
        w = self._full_text_width()
        for item in items:
            self.set_x(self.l_margin)
            safe_item = _break_long_tokens(_latin1_safe(f"* {item}"), max_token_len=45)
            self.multi_cell(w, 5.0, safe_item)
        self.ln(1.5)

    def render_table(self, df: pd.DataFrame, col_widths: Optional[List[float]] = None) -> None:
        if df is None or df.empty:
            self.body_text("No table rows available.")
            return
        cols = [str(c) for c in df.columns]
        n = len(cols)
        usable_w = self._full_text_width()
        if not col_widths or len(col_widths) != n:
            col_widths = [usable_w / n] * n
        else:
            scale = usable_w / max(sum(col_widths), 1.0)
            col_widths = [w * scale for w in col_widths]

        self.set_x(self.l_margin)
        self.set_font("Helvetica", "", 7.8)
        self.set_text_color(15, 23, 42)
        self.set_fill_color(226, 232, 240)
        self.set_draw_color(148, 163, 184)
        with self.table(col_widths=tuple(col_widths), width=usable_w, text_align="LEFT", line_height=4.2,
                        padding=1, cell_fill_mode="NONE") as table:
            table.row([_latin1_safe(h) for h in cols])
            for values in df.itertuples(index=False):
                table.row([_break_long_tokens(_latin1_safe(v), 24) for v in values])
        self.ln(2.5)

    def add_disclaimer_footer(self) -> None:
        self.set_x(self.l_margin)
        self.ln(2)
        self.set_font("Helvetica", "I", 8.2)
        self.set_text_color(71, 85, 105)
        self.multi_cell(
            self._full_text_width(),
            4.5,
            _latin1_safe(
                f"Prepared by {FOUNDER_NAME}, {FOUNDER_ROLE} - MAREC Insights | {CONTACT_EMAIL} | {CONTACT_PHONE} | marec.site. "
                "General guidance, not legal advice. Employment, privacy and labor rules vary; have counsel review policies."
            ),
        )

    def footer(self) -> None:
        self.set_y(-11)
        self.set_font("Helvetica", "", 7.5)
        self.set_text_color(100, 116, 139)
        self.cell(0, 4, _latin1_safe(f"MAREC Insights | marec.site | Page {self.page_no()} of {{nb}}"), align="C")

    def to_bytes(self) -> bytes:
        raw_out = self.output()
        if isinstance(raw_out, (bytes, bytearray)):
            return bytes(raw_out)
        return str(raw_out).encode("latin-1")


# ---------------------------------------------------------------------------
# 5 Engagement Phases × 4 Data Analytics Steps × Power BI / Python / R / Tableau
# ---------------------------------------------------------------------------
ENGAGEMENT_PHASES: List[Dict[str, str]] = [
    {
        "phase_num": "1",
        "analytics": "Descriptive → Diagnostic framing (Sets the question & analytics ladder depth)",
        "title": "Frame the decision",
        "hr_analytics": "Define each metric once (Descriptive & Diagnostic KPI alignment: headcount, turnover, overtime, labor cost).",
        "people_analytics": "Write questions as testable hypotheses across Descriptive, Diagnostic, Predictive & Prescriptive steps.",
        "consulting": "Agree the decision, owner, out-of-scope boundaries and success measures.",
        "tools": "Power BI (KPI definitions) · Tableau (metric specs) · Python (schema & rule checks) · R Programming (hypothesis design)",
        "tool_playbooks": {
            "Power BI": "Standardize metric definitions, DAX measure names, and KPI thresholds in the semantic model.",
            "Python": "Validate source schemas, data types, and testable hypothesis parameters programmatically.",
            "R Programming": "Specify statistical hypotheses, effect-size targets, and test plans before analysis.",
            "Tableau": "Align dimension hierarchies, parameter controls, and executive KPI views.",
        },
    },
    {
        "phase_num": "2",
        "analytics": "Descriptive: what happened? (Baseline, reconciliation & environment)",
        "title": "Baseline and environment",
        "hr_analytics": "Reconcile HRIS, payroll & scheduling data, set the baseline and build Descriptive KPI views.",
        "people_analytics": "Segment the workforce (department, shift, tenure cohort, role) to see where Descriptive patterns differ.",
        "consulting": "Run PESTEL, SWOT and Porter's Five Forces.",
        "tools": "Python (ETL & cleaning) · R Programming (Descriptive summaries & distributions) · Power BI (baseline KPIs) · Tableau (segment visuals)",
        "tool_playbooks": {
            "Power BI": "Build Descriptive baseline scorecards for headcount, turnover, overtime, absence, and labor cost.",
            "Python": "Run automated ETL, deduplication, PII/HIPAA/IP masking, and unstructured text parsing.",
            "R Programming": "Compute Descriptive summary tables, quantiles, normal/Z-score baselines, and variance checks.",
            "Tableau": "Visualize workforce segments, seasonal trends, and SWOT/PESTEL/Five Forces context.",
        },
    },
    {
        "phase_num": "3",
        "analytics": "Diagnostic: why did it happen? (Root causes, drivers & strategic positioning)",
        "title": "Diagnose",
        "hr_analytics": "Benchmark and trend Diagnostic metrics across departments, shifts, and cohorts.",
        "people_analytics": "Find Diagnostic root causes with segmentation, correlation/regression and hypothesis tests.",
        "consulting": "Apply VRIN, the BCG Matrix and Blue Ocean to the options.",
        "tools": "R Programming (hypothesis & statistical tests) · Python (drivers & BCG/VRIN/Blue Ocean modeling) · Power BI (variance drill-downs) · Tableau (cohort & trend comparisons)",
        "tool_playbooks": {
            "Power BI": "Drill into Diagnostic variance bridges, department benchmarks, and overtime/cost drivers.",
            "Python": "Run feature/driver analysis, anomaly detection, and BCG / VRIN / Blue Ocean quantitative scoring.",
            "R Programming": "Execute Diagnostic hypothesis tests (t-test, ANOVA, chi-square, regression) and confidence intervals.",
            "Tableau": "Compare cohort distributions, heatmaps, and strategic matrix positions interactively.",
        },
    },
    {
        "phase_num": "4",
        "analytics": "Predictive & Prescriptive: what is likely, and what should we do?",
        "title": "Decide",
        "hr_analytics": "Put a Prescriptive cost and benefit on each option.",
        "people_analytics": "Forecast Predictive demand/attrition where evidence supports it; model Prescriptive scenarios with fairness checks.",
        "consulting": "Rank options with RICE and write the Prescriptive plan.",
        "tools": "Python (Predictive forecasts, Monte Carlo & RICE) · R Programming (Predictive/Prescriptive risk & fairness tests) · Power BI (scenario scorecards) · Tableau (option trade-off views)",
        "tool_playbooks": {
            "Power BI": "Compare Prescriptive option costs, ROI/payback, and RICE trade-off scenarios for decision makers.",
            "Python": "Build Predictive forecasts, Monte Carlo simulations (P10/P50/P90), and RICE ranking models.",
            "R Programming": "Validate Predictive out-of-sample error, survival/risk curves, and Prescriptive fairness parity.",
            "Tableau": "Present Prescriptive scenario trade-offs, risk bounds, and recommended action plans.",
        },
    },
    {
        "phase_num": "5",
        "analytics": "Prescriptive: act, then keep measuring (Execution, governance & drift control)",
        "title": "Act and monitor",
        "hr_analytics": "Deliver a Prescriptive scorecard and live dashboard.",
        "people_analytics": "Monitor Predictive/Prescriptive accuracy and drift, with human approval.",
        "consulting": "Support change management and review results.",
        "tools": "Power BI (live scorecards) · Tableau (executive tracking) · Python (automated drift & alert scripts) · R Programming (statistical drift & control audits)",
        "tool_playbooks": {
            "Power BI": "Publish executive scorecards and Prescriptive KPI tracking against the Phase 2 baseline.",
            "Python": "Automate scheduled accuracy checks, data-drift alerts, and pipeline health logs.",
            "R Programming": "Run periodic statistical drift audits, control-chart checks, and retraining triggers.",
            "Tableau": "Track adoption, rollout milestones, and post-change performance reviews.",
        },
    },
]

OFFERS: List[Dict[str, object]] = [
    {
        "tag": "Offer 1 · Signature",
        "name": "Independent AI & Workforce Tool Validation",
        "desc": "Tests an automated scheduling, forecasting or HR AI tool on your own data and rules, then returns a go, fix or hold verdict with a monitoring plan.",
        "duration_weeks": 2,
        "steps": [
            "20-minute call: which tool, and which decision it supports",
            "Data & readiness audit: historical actuals, rules and access",
            "Validation report: backtest, rule check, fairness review, go / fix / hold verdict and monitoring plan",
        ],
        "deliverable": "Validation report with a go, fix or hold verdict and a monitoring plan",
        "success": "A documented decision on whether to trust the tool, with named reviewer and re-check cadence",
    },
    {
        "tag": "Offer 2",
        "name": "30-Day People Analytics & Strategy Diagnostic",
        "desc": "Measures where the workforce stands, tests the questions leadership is asking and leaves a ranked action plan.",
        "duration_weeks": 4,
        "duration_days": 30,
        "steps": [
            "20-minute alignment call",
            "Data & AI readiness audit",
            "30-day analysis and action plan built on your own data",
        ],
        "deliverable": "Ranked action plan with cost, impact and owners, plus KPI dashboard",
        "success": "Leadership approves a prioritized plan with owners and success measures",
    },
    {
        "tag": "Offer 3",
        "name": "Quarterly Workforce & Strategy Review",
        "desc": "Refreshed dashboards, a re-check of AI tool accuracy, new questions tested and a leadership readout.",
        "duration_weeks": 6,
        "steps": [
            "Refresh data and dashboards",
            "Re-check AI tool accuracy and drift",
            "Test new questions and present a leadership readout",
        ],
        "deliverable": "Quarterly readout, refreshed dashboards and drift re-check",
        "success": "KPI movement reviewed against the baseline, with actions assigned",
    },
]

SAFEGUARDS: List[Tuple[str, str]] = [
    ("Protect HR, HIPAA & IP data", "Mask names, IDs, health/HIPAA details, and proprietary IP while keeping numbers intact for public AI review."),
    ("Keep a person in charge", "A named reviewer approves outputs that affect people."),
    ("Verify outputs", "Check figures, sources and logic."),
    ("Test for bias", "Compare outcomes across groups."),
    ("Keep an audit trail", "Record versions, approvals and changes."),
    ("Monitor for drift", "Re-check accuracy, with a rollback plan."),
]

VENDOR_QUESTIONS: List[str] = [
    "Was it tested on data like mine?",
    "Can it follow our rules?",
    "Can outcomes be audited for fairness?",
    "Who approves before an output is used?",
    "How is accuracy monitored after go-live?",
    "Where does our data go?",
]

ORG_TYPES: List[str] = [
    "Small & mid-sized business (SMB / Mid-Market)",
    "Multi-property operator or management company",
    "Hospitality, resort or event operator",
    "Event, banquet & convention operator",
    "Unionized Las Vegas property",
    "Staffing or consulting firm",
    "Employer adopting AI in HR",
    "Independent or island resort",
    "Other",
]

DATA_SOURCES: List[str] = [
    "HRIS", "Payroll", "Timekeeping", "Schedules / scheduling tool export",
    "Turnover & exit / tenure logs", "Recruiting & onboarding logs",
    "Property management / revenue data", "Banquet event orders", "Other",
]

HOW_TO_STEPS: List[str] = [
    "**Add your data.** Drag in an Excel, CSV or PDF export (payroll, timekeeping, schedules, HRIS). No file? Sample data is already loaded so you can try everything.",
    "**Filter or pick your stack & task.** Use the **Power BI · Python · R Programming · Tableau** tool section filter or pick any task: clean & mask data, check an AI tool, run a 5-phase + 4-step diagnostic, check AI safety, build a full Scope of Engagement & Proposal, or view developer code.",
    "**Review the result.** Sensitive and private fields are masked while numeric values stay intact (0% noise by default). Only open “optional” boxes if you want custom rules or optional noise.",
    "**Export & download.** Download datasets as **Excel (`.xlsx`)**, and download validation reports, 5-phase + 4-step diagnostics, checklists, and Scope of Engagement & Proposal plans (with WBS, Gantt chart, terms & signature block) as **PDF**.",
    "**Public AI tip.** Use the Masked Data copy (sensitive/private data masked, numbers preserved) for public AI chat boxes, and keep unmasked real data local/restricted.",
]

VIEW_CLEAN = "🧹 Clean & mask data"
VIEW_VAL = "✅ Check an AI tool"
VIEW_DIAG = "📊 30-day diagnostic"
VIEW_SAFETY = "🛡️ AI safety checklist"
VIEW_SCOPE = "📝 Scope of Engagement & Proposal"
VIEW_DEV = "💻 Developer code"
VIEW_CHECK = "☑️ 5-phase checklist"

PII_PATTERNS: Dict[str, re.Pattern[str]] = {
    "email": re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"),
    "phone": re.compile(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
}

PII_HINTS: Tuple[str, ...] = (
    "name", "full_name", "first_name", "last_name", "employee_name", "guest_name",
    "email", "mail", "phone", "mobile", "ssn", "address", "dob", "birth",
    "employee_id", "emp_id", "customer_id", "guest_id",
)

HIPAA_HINTS: Tuple[str, ...] = (
    "hipaa", "medical", "health", "diagnosis", "icd", "cpt", "patient",
    "prescription", "rx", "injury", "workers_comp", "work_comp", "disability",
    "fmla", "leave_reason", "accommodation", "clinical", "provider",
)

PAYROLL_HINTS: Tuple[str, ...] = (
    "salary", "wage", "pay_rate", "hourly_rate", "compensation", "bonus",
    "commission", "deduction", "garnishment", "net_pay", "gross_pay",
)

IP_HINTS: Tuple[str, ...] = (
    "proprietary", "ip_", "trade_secret", "secret", "vendor", "client_name",
    "account_name", "property_name", "contract", "pricing_rule", "formula",
)

SENSITIVE_TEXT_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("EMAIL", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("PHONE", re.compile(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}")),
    ("MRN_ICD", re.compile(r"\b(?:MRN|ICD-?10|CPT)\s*[:#-]?\s*[A-Z0-9.-]+\b", re.IGNORECASE)),
    (
        "HIPAA_TERM",
        re.compile(
            r"\b(hipaa|diagnosis|medical|clinical|patient|prescription|injury|workers?\s*comp|disability|fmla|leave\s*reason|accommodation)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "IP_TERM",
        re.compile(
            r"\b(proprietary|trade\s*secret|confidential\s*ip|custom\s*formula|proprietary\s*algorithm|rate\s*card)\b",
            re.IGNORECASE,
        ),
    ),
]

DERIVED_SUFFIXES: Tuple[str, ...] = ("_char_len", "_has_alert")


@dataclass
class HealthScorecard:
    completeness_pct: float
    missing_values: int
    duplicate_rows: int
    pii_risk_columns: int
    pii_column_names: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Built-in sample data
# ---------------------------------------------------------------------------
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
        "Shift note: banquet labor variance observed | Status: Action",
    ]
    df = pd.DataFrame(
        {
            "date": dates,
            "revpar": revpar,
            "adr": adr,
            "trevpar": trevpar,
            "segment": rng.choice(["Transient", "Corporate", "Group_Convention", "Leisure"], size=60),
            "operational_notes": [notes[i % len(notes)] for i in range(60)],
        }
    )
    return pd.concat([df, df.iloc[[0, 1]]], ignore_index=True)


def _sample_workforce_labor() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "employee_id": ["E-101", "E-102", "E-103", "E-104", "E-105", "E-106"],
            "full_name": ["Elena Morales", "Marcus Vance", "Priya Nair", "Devon Brooks", "Hannah Kim", "Carlos Mendez"],
            "department": ["Banquets", "Housekeeping", "Front Desk", "Banquets", "Culinary", "Housekeeping"],
            "tenure_days": [85, 240, 410, 62, 520, 130],
            "overtime_hours": [6.5, 11.0, 2.0, 8.5, 4.0, 9.5],
            "labor_cost": [159.25, 231.0, 45.5, 212.5, 106.0, 204.25],
        }
    )


def _sample_tool_backtest() -> pd.DataFrame:
    """Synthetic scheduling-tool backtest: the tool under-forecasts Banquets labor."""
    rng = np.random.default_rng(7)
    dates = pd.date_range("2026-03-01", periods=60, freq="D")
    depts = {
        "Banquets": (320.0, -0.14),
        "Housekeeping": (410.0, 0.02),
        "Front Desk": (150.0, 0.01),
        "Culinary": (260.0, -0.03),
    }
    rows = []
    for d in dates:
        weekend = 1.25 if d.weekday() >= 4 else 1.0
        for dept, (base, bias) in depts.items():
            actual = base * weekend * rng.normal(1.0, 0.07)
            forecast = actual * (1.0 + bias) * rng.normal(1.0, 0.06)
            scheduled = forecast
            overtime = max(0.0, actual - scheduled)
            rows.append(
                {
                    "date": d.strftime("%Y-%m-%d"),
                    "department": dept,
                    "actual_labor_hours": round(actual, 1),
                    "tool_forecast_hours": round(forecast, 1),
                    "scheduled_hours": round(scheduled, 1),
                    "overtime_hours": round(overtime, 1),
                }
            )
    return pd.DataFrame(rows)


def load_sources_from_upload(uploaded_files: Optional[List[object]]) -> Tuple[Dict[str, pd.DataFrame], str]:
    sources: Dict[str, pd.DataFrame] = {}
    status_messages: List[str] = []

    if not uploaded_files:
        sources["AI_Tool_Backtest"] = _sample_tool_backtest()
        sources["Revenue_Management"] = _sample_revenue_management()
        sources["Workforce_Labor"] = _sample_workforce_labor()
        return sources, (
            "Loaded built-in synthetic sample workbook: 3 tabs ready "
            "(AI_Tool_Backtest, Revenue_Management, Workforce_Labor). Upload your own export to replace it."
        )

    for f in uploaded_files:
        fname = str(getattr(f, "name", "uploaded_file"))
        lower = fname.lower()
        data_bytes = f.getvalue() if hasattr(f, "getvalue") else f.read()

        if lower.endswith((".xlsx", ".xls")):
            excel_dict = pd.read_excel(io.BytesIO(data_bytes), sheet_name=None)
            for sheet_name, sheet_df in excel_dict.items():
                clean_key = re.sub(r"[^A-Za-z0-9_]+", "_", str(sheet_name)).strip("_") or "Sheet"
                if len(uploaded_files) > 1:
                    base_prefix = re.sub(r"[^A-Za-z0-9_]+", "_", fname.rsplit(".", 1)[0]).strip("_")
                    clean_key = f"{base_prefix}_{clean_key}"
                sources[clean_key] = sheet_df
            status_messages.append(f"Loaded Excel workbook '{fname}': {len(excel_dict)} tab(s) detected.")

        elif lower.endswith(".csv"):
            key = re.sub(r"[^A-Za-z0-9_]+", "_", fname.rsplit(".", 1)[0]).strip("_") or "CSV_Source"
            sources[key] = pd.read_csv(io.BytesIO(data_bytes))
            status_messages.append(f"Loaded CSV '{fname}'.")

        elif lower.endswith(".pdf"):
            key = re.sub(r"[^A-Za-z0-9_]+", "_", fname.rsplit(".", 1)[0]).strip("_") or "PDF_Source"
            lines: List[str] = []
            if PdfReader is not None:
                reader = PdfReader(io.BytesIO(data_bytes))
                for page in reader.pages:
                    txt = page.extract_text() or ""
                    for ln in txt.splitlines():
                        ln_s = ln.strip()
                        if ln_s:
                            lines.append(ln_s)
                if not lines:
                    lines = [f"PDF parsed ({len(reader.pages)} pages), no selectable text layers found."]
            else:
                lines = ["pypdf not installed; add pypdf to requirements.txt for PDF text extraction."]

            rows = []
            for i, line in enumerate(lines[:500], start=1):
                nums = re.findall(r"[-+]?\d[\d,]*\.?\d*", line)
                first_num: Optional[float] = None
                if nums:
                    try:
                        first_num = float(nums[0].replace(",", ""))
                    except ValueError:
                        first_num = None
                rows.append({"line_no": i, "extracted_text": line, "extracted_value": first_num})
            sources[key] = pd.DataFrame(rows)
            status_messages.append(f"Parsed PDF '{fname}' into {len(rows)} structured text row(s).")

    if not sources:
        sources["AI_Tool_Backtest"] = _sample_tool_backtest()
        status_messages.append("No readable tabs found; loaded the built-in sample instead.")
    return sources, " | ".join(status_messages)


# ---------------------------------------------------------------------------
# ETL, PII/HIPAA/IP detection and number-preserving masked twin
# ---------------------------------------------------------------------------
def parse_unstructured_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in list(out.select_dtypes(include=["object", "string"]).columns):
        sample = out[col].dropna().astype(str).head(40)
        if sample.empty:
            continue
        avg_len = float(sample.str.len().mean())
        has_delim = float(sample.str.contains(r"[:|;]", regex=True).mean())
        if avg_len >= 24 or has_delim >= 0.4:
            out[f"{col}_char_len"] = out[col].fillna("").astype(str).str.len()
            out[f"{col}_has_alert"] = (
                out[col]
                .fillna("")
                .astype(str)
                .str.contains(r"flag|alert|warn|error|action|overtime|leak", case=False, regex=True)
            )
    return out


def _compile_custom_patterns(custom_regex_text: str) -> List[Tuple[str, re.Pattern[str]]]:
    compiled: List[Tuple[str, re.Pattern[str]]] = []
    if not custom_regex_text.strip():
        return compiled
    for idx, line in enumerate(custom_regex_text.splitlines(), start=1):
        pat_str = line.strip()
        if not pat_str or pat_str.startswith("#"):
            continue
        try:
            compiled.append((f"CUSTOM_{idx}", re.compile(pat_str, re.IGNORECASE)))
        except re.error:
            continue
    return compiled


def detect_pii_columns(
    df: pd.DataFrame,
    extra_hints: Optional[List[str]] = None,
    extra_patterns: Optional[List[Tuple[str, re.Pattern[str]]]] = None,
) -> List[str]:
    flagged: List[str] = []
    all_hints = PII_HINTS + HIPAA_HINTS + PAYROLL_HINTS + IP_HINTS + tuple(
        h.strip().lower() for h in (extra_hints or []) if h.strip()
    )
    all_patterns = list(PII_PATTERNS.values()) + [p for _, p in (extra_patterns or [])]

    for col in df.columns:
        c_low = str(col).strip().lower()
        if c_low.endswith(DERIVED_SUFFIXES):
            continue
        if any(h in c_low for h in all_hints):
            flagged.append(col)
            continue
        s = df[col].dropna().astype(str).head(100)
        if s.empty:
            continue
        for pat in all_patterns:
            if float(s.str.contains(pat, regex=True).mean()) >= 0.25:
                flagged.append(col)
                break
    return flagged


def clean_and_score_table(
    df: pd.DataFrame,
    parse_text: bool = True,
    extra_hints: Optional[List[str]] = None,
    extra_patterns: Optional[List[Tuple[str, re.Pattern[str]]]] = None,
) -> Tuple[pd.DataFrame, HealthScorecard]:
    working = df.copy()
    working.columns = [str(c).strip() for c in working.columns]

    total_cells = max(working.shape[0] * working.shape[1], 1)
    missing_before = int(working.isna().sum().sum())
    dups_before = int(working.duplicated().sum())

    null_tokens = ["", "NA", "N/A", "na", "n/a", "NULL", "null", "None", "none", "-"]
    working = working.replace(null_tokens, np.nan)

    for col in working.select_dtypes(include=["object", "string"]).columns:
        working[col] = working[col].apply(
            lambda v: re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else v
        )

    if parse_text:
        working = parse_unstructured_columns(working)

    cleaned = working.drop_duplicates().reset_index(drop=True)
    missing_after = int(cleaned.isna().sum().sum())
    pii_cols = detect_pii_columns(cleaned, extra_hints=extra_hints, extra_patterns=extra_patterns)
    completeness = round(max(0.0, (1.0 - (missing_before / total_cells)) * 100.0), 1)

    scorecard = HealthScorecard(
        completeness_pct=completeness,
        missing_values=missing_after,
        duplicate_rows=dups_before,
        pii_risk_columns=len(pii_cols),
        pii_column_names=pii_cols,
    )
    return cleaned, scorecard


def _scrub_inline_sensitive_text(
    val: str,
    extra_patterns: Optional[List[Tuple[str, re.Pattern[str]]]] = None,
    hit_counts: Optional[Dict[str, int]] = None,
) -> str:
    txt = val
    for tag, pat in SENSITIVE_TEXT_PATTERNS + (extra_patterns or []):
        matches = pat.findall(txt)
        if matches and hit_counts is not None:
            hit_counts[tag] = hit_counts.get(tag, 0) + len(matches)
        txt = pat.sub(f"[{tag}_MASKED]", txt)
    return txt


def build_sanitized_fake_data(
    cleaned_df: pd.DataFrame,
    noise_pct: float,
    pii_cols: List[str],
    seed: int = 42,
    extra_patterns: Optional[List[Tuple[str, re.Pattern[str]]]] = None,
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Masks sensitive/private fields and inline patterns while keeping numbers unchanged
    unless noise_pct > 0 is explicitly selected."""
    sanitized = cleaned_df.copy()
    rng = np.random.default_rng(seed)
    noise_frac = max(0.0, float(noise_pct)) / 100.0
    inline_hits: Dict[str, int] = {}

    for col in pii_cols:
        if col in sanitized.columns:
            token_map: Dict[str, str] = {}
            masked_vals = []
            for v in sanitized[col]:
                if pd.isna(v):
                    masked_vals.append(np.nan)
                else:
                    s_val = str(v)
                    if s_val not in token_map:
                        digest = hashlib.sha256(f"{seed}|{col}|{s_val}".encode("utf-8")).hexdigest()[:6].upper()
                        token_map[s_val] = f"MASK_{digest}"
                    masked_vals.append(token_map[s_val])
            sanitized[col] = masked_vals

    for col in sanitized.select_dtypes(include=["object", "string"]).columns:
        if col in pii_cols or str(col).endswith(DERIVED_SUFFIXES):
            continue
        sanitized[col] = [
            _scrub_inline_sensitive_text(str(v), extra_patterns=extra_patterns, hit_counts=inline_hits)
            if pd.notna(v)
            else np.nan
            for v in sanitized[col]
        ]

    if noise_frac > 0:
        for col in sanitized.select_dtypes(include=["number"]).columns:
            if str(col).endswith(DERIVED_SUFFIXES):
                continue
            s_clean = sanitized[col].dropna()
            col_std = float(s_clean.std(ddof=1)) if s_clean.shape[0] > 1 else 0.0
            col_mean = float(s_clean.mean()) if not s_clean.empty else 1.0
            scale = max(abs(col_mean) * noise_frac, col_std * noise_frac, 1e-6)
            mask = sanitized[col].notna()
            cnt = int(mask.sum())
            if cnt > 0:
                lap_noise = rng.laplace(loc=0.0, scale=scale, size=cnt)
                vals = sanitized.loc[mask, col].astype(float) + lap_noise
                if pd.api.types.is_integer_dtype(cleaned_df[col]):
                    sanitized[col] = sanitized[col].astype(float)
                    sanitized.loc[mask, col] = np.rint(vals)
                else:
                    sanitized.loc[mask, col] = np.round(vals, 2)

    return sanitized, inline_hits


def build_public_ai_brief(table_name: str, masked_df: pd.DataFrame, noise_pct: float, pii_cols: List[str]) -> str:
    """Generates a safe, number-preserving masked summary + sample rows ready for public AI chat boxes."""
    col_types = ", ".join(f"{c} ({masked_df[c].dtype})" for c in masked_df.columns)
    sample_md = _df_to_md(masked_df.head(8))
    noise_note = (
        "Numeric values are preserved untouched (0% noise)."
        if noise_pct == 0
        else f"Numeric noise applied: {noise_pct:.0f}%."
    )
    return (
        f"Review this masked dataset (`{table_name}`, {len(masked_df)} rows). "
        f"Sensitive/private identifiers and inline sensitive patterns have been masked; {noise_note}\n\n"
        f"**Columns & types:** {col_types}\n"
        f"**Masked identifier columns:** {', '.join(pii_cols) if pii_cols else 'None'}\n\n"
        f"**Sample masked rows (first 8):**\n{sample_md}\n\n"
        f"**Task for AI:** Identify patterns, anomalies, metric relationships, and recommended analytical checks "
        f"without asking for or assuming any unmasked personal, HR, HIPAA, or proprietary data."
    )


def segment_candidates(df: pd.DataFrame, pii_cols: List[str]) -> List[str]:
    out: List[str] = []
    for c in df.columns:
        if c in pii_cols or str(c).endswith(DERIVED_SUFFIXES):
            continue
        if pd.api.types.is_numeric_dtype(df[c]) or pd.api.types.is_bool_dtype(df[c]):
            continue
        s = df[c].dropna().astype(str)
        if s.empty:
            continue
        nun = int(s.nunique())
        if nun < 2 or nun > 30:
            continue
        if len(s) > 10 and nun > 0.6 * len(s):
            continue
        if float(s.str.len().mean()) > 30:
            continue
        out.append(c)
    return out


def _df_to_md(df: pd.DataFrame) -> str:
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


def _guess(cols: List[str], keys: Tuple[str, ...], default: str = "(none)") -> str:
    for k in keys:
        for c in cols:
            if k in str(c).lower():
                return c
    return default


# ---------------------------------------------------------------------------
# MAREC Insights WBS, Gantt chart builder & proposal PDF generator
# ---------------------------------------------------------------------------
PHASE_CHECKLIST: Dict[str, List[Tuple[str, str, Tuple[int, ...]]]] = {
    "1": [
        ("Consulting", "Agree the decision, owner and success measures", (0, 1, 2)),
        ("HR Analytics", "Define each metric once", (0, 1)),
        ("People Analytics", "Write the questions as testable hypotheses", (1,)),
        ("Consulting", "Map stakeholders and approval steps", ()),
    ],
    "2": [
        ("HR Analytics", "Audit the data and set the baseline", (0, 1, 2)),
        ("People Analytics", "Segment the workforce to see where patterns differ", (1,)),
        ("HR Analytics", "Mask sensitive employee data", (0, 1)),
        ("Consulting", "SWOT review", (1,)),
        ("Consulting", "PESTEL review", ()),
        ("Consulting", "Porter's Five Forces review", ()),
        ("HR Analytics", "Reconcile payroll, scheduling and HRIS data", (1,)),
        ("HR Analytics", "KPI views: turnover, overtime, absence, labor cost", (1, 2)),
    ],
    "3": [
        ("HR Analytics", "Benchmark and trend the core metrics", (1, 2)),
        ("People Analytics", "Test likely causes to separate them from noise", (1,)),
        ("People Analytics", "Backtest the tool against actual results", (0, 2)),
        ("People Analytics", "Check the tool against your scheduling and labor rules", (0,)),
        ("Consulting", "VRIN review of options", ()),
        ("Consulting", "BCG Matrix and Blue Ocean review", ()),
        ("People Analytics", "Driver and root-cause analysis", ()),
    ],
    "4": [
        ("HR Analytics", "Put a cost and benefit on each option", (1,)),
        ("People Analytics", "Check outcomes for fairness across groups", (0,)),
        ("People Analytics", "Model scenarios and risk", (1,)),
        ("Consulting", "Rank options and write the action plan", (1, 2)),
        ("Consulting", "Give a go, fix or hold verdict", (0,)),
        ("People Analytics", "Forecast labor demand and staffing needs", ()),
        ("People Analytics", "Model attrition and absence risk", ()),
        ("People Analytics", "Test models on data they have not seen", ()),
        ("Consulting", "Optimize schedules and resources", ()),
    ],
    "5": [
        ("HR Analytics", "Deliver a scorecard and dashboard", (1, 2)),
        ("Consulting", "Present a leadership readout", (0, 1, 2)),
        ("People Analytics", "Provide an accuracy and drift monitoring plan", (0,)),
        ("People Analytics", "Re-check accuracy and drift, with human approval", (2,)),
        ("Consulting", "Support change management and review results", ()),
    ],
}

# Tuple: (category, method_name, brief_description, analytics_steps, tools, recommended_offer_indices)
ANALYTICS_METHOD_CATALOG: List[Tuple[str, str, str, Tuple[str, ...], Tuple[str, ...], Tuple[int, ...]]] = [
    # HR & Workforce KPIs
    ("HR & Workforce KPIs", "Headcount, Span of Control & Staffing Ratio KPIs", "Active headcount by dept/shift/role, manager span of control, and temp/contingent staffing share", ("Descriptive",), ("Power BI", "Tableau"), (1, 2)),
    ("HR & Workforce KPIs", "Turnover, Retention & Tenure Cohort KPIs", "Voluntary/involuntary/regrettable turnover, 30/60/90/180/365-day retention, and tenure cohorts", ("Descriptive", "Diagnostic"), ("Power BI", "Tableau", "R Programming"), (1, 2)),
    ("HR & Workforce KPIs", "Overtime, Wage & Labor Cost % KPIs", "Overtime hours share, labor cost per shift/unit/hour, labor % of revenue, and premium pay tracking", ("Descriptive", "Prescriptive"), ("Power BI", "Tableau", "Python"), (0, 1, 2)),
    ("HR & Workforce KPIs", "Absenteeism, Call-Out, Fill-Rate & Recruiting KPIs", "Unscheduled absences, call-outs, shift fill rates, schedule adherence, time-to-fill, and training completion", ("Descriptive", "Diagnostic"), ("Power BI", "Python", "Tableau"), (0, 1, 2)),

    # People Analytics & Statistical Methods
    ("People Analytics & Statistics", "Normal Distribution, Z-Score & Bell-Curve Modeling", "Mean, standard deviation, empirical rule (68-95-99.7%), Z-scores, and outlier detection", ("Descriptive", "Diagnostic"), ("R Programming", "Python"), (0, 1, 2)),
    ("People Analytics & Statistics", "Monte Carlo Simulation & Risk Bounds", "Stochastic multi-trial simulation (P10/P50/P90) for demand, overtime, and budget risk", ("Predictive", "Prescriptive"), ("Python", "R Programming"), (1, 2)),
    ("People Analytics & Statistics", "Hypothesis Testing, A/B & Significance Tests", "t-tests, ANOVA, chi-square, and confidence intervals to separate true drivers from noise", ("Diagnostic",), ("R Programming", "Python"), (1,)),
    ("People Analytics & Statistics", "Regression, Driver & Root-Cause Analysis", "Linear/logistic regression, correlation drivers, internal mobility/sentiment linkages, and root-cause decomposition", ("Diagnostic", "Predictive"), ("R Programming", "Python"), (1, 2)),
    ("People Analytics & Statistics", "Survival, Attrition & Drift Analysis", "Tenure survival curves, flight-risk indicators, forecasting accuracy, and model/metric drift monitoring", ("Predictive", "Prescriptive"), ("R Programming", "Python"), (1, 2)),
    ("People Analytics & Statistics", "Workforce Fairness & Parity Audits", "Adverse-impact ratios, cross-group error parity, and scheduling/pay/promotion equity checks", ("Diagnostic", "Prescriptive"), ("R Programming", "Python", "Power BI"), (0, 1, 2)),

    # Charts & Graphs
    ("Charts & Graphs", "Trend Lines, Run Charts & Time-Series Forecasts", "Multi-period actual vs. forecast trajectories, seasonality, and rolling averages", ("Descriptive", "Predictive"), ("Power BI", "Tableau", "Python"), (0, 1, 2)),
    ("Charts & Graphs", "Normal Distribution Bell Curves & Histograms", "Probability density/histogram curves with mean, +/-1/2/3 sigma bands, and tail risk shading", ("Descriptive", "Diagnostic"), ("R Programming", "Python"), (0, 1, 2)),
    ("Charts & Graphs", "Monte Carlo Fan / Percentile Charts", "Simulated outcome distributions showing P10-P90 confidence bands and probability of overrun", ("Predictive", "Prescriptive"), ("Python", "R Programming", "Tableau"), (1, 2)),
    ("Charts & Graphs", "Variance Bridges (Waterfall) & Pareto Charts", "Step-by-step variance bridges and 80/20 Pareto charts isolating top cost/error drivers", ("Diagnostic", "Prescriptive"), ("Power BI", "Tableau", "Python"), (0, 1, 2)),
    ("Charts & Graphs", "Box/Violin Plots, Heatmaps & Funnel/Cohort Charts", "Spread comparisons across shifts/departments, intensity heatmaps, and hiring/retention cohorts", ("Diagnostic",), ("Tableau", "R Programming", "Power BI"), (1, 2)),

    # Matrices & Strategy Frameworks
    ("Matrices & Strategy Frameworks", "BCG Growth-Share / Volume-Value Matrix", "Segment classification across volume/share and performance/margin (Stars, Cash Cows, Question Marks, Dogs)", ("Diagnostic", "Prescriptive"), ("Tableau", "Power BI", "Python"), (1, 2)),
    ("Matrices & Strategy Frameworks", "RICE Prioritization Matrix", "Option scoring by Reach, Impact, Confidence, and Effort to sequence initiatives", ("Prescriptive",), ("Power BI", "Python"), (1,)),
    ("Matrices & Strategy Frameworks", "2x2 Impact / Feasibility & Risk-Likelihood Matrix", "Prioritization grids for quick wins, strategic bets, and operational/compliance risks", ("Prescriptive",), ("Tableau", "Power BI"), (1, 2)),
    ("Matrices & Strategy Frameworks", "VRIN Capability & Blue Ocean (ERRC) Matrix", "Competitive advantage assessment and Eliminate-Reduce-Raise-Create service redesign", ("Diagnostic", "Prescriptive"), ("Tableau", "Python", "R Programming"), (1,)),
    ("Matrices & Strategy Frameworks", "SWOT, PESTEL & Porter's Five Forces Matrices", "Internal capability and external macro/market environment structured matrices", ("Descriptive", "Diagnostic"), ("Tableau", "Power BI"), (1, 2)),
]

LADDER_STEPS: Tuple[str, ...] = ("Descriptive", "Diagnostic", "Predictive", "Prescriptive")
ITEM_STEP: Dict[str, str] = {
    **dict.fromkeys(["Audit the data and set the baseline", "Reconcile payroll, scheduling and HRIS data",
                     "KPI views: turnover, overtime, absence, labor cost", "Benchmark and trend the core metrics",
                     "Deliver a scorecard and dashboard"], "Descriptive"),
    **dict.fromkeys(["Segment the workforce to see where patterns differ", "Test likely causes to separate them from noise",
                     "Driver and root-cause analysis", "Backtest the tool against actual results",
                     "Check outcomes for fairness across groups"], "Diagnostic"),
    **dict.fromkeys(["Forecast labor demand and staffing needs", "Model attrition and absence risk",
                     "Test models on data they have not seen"], "Predictive"),
    **dict.fromkeys(["Model scenarios and risk", "Optimize schedules and resources", "Put a cost and benefit on each option",
                     "Rank options and write the action plan", "Give a go, fix or hold verdict"], "Prescriptive"),
}

METHODS_NOTE = (
    "MAREC Insights selects methods and tools (Power BI, Python, R Programming, Tableau) based on the client's question and data. "
    "Methods not listed in this proposal are not separate deliverables."
)


def steps_for(items: List[str], extra_methods: Optional[List[str]] = None) -> List[str]:
    """Analytics ladder steps actually covered by ticked items and selected methods, in ladder order."""
    found = {ITEM_STEP.get(item) for item in items}
    if extra_methods:
        method_step_map = {m_name: m_steps for _, m_name, _, m_steps, _, _ in ANALYTICS_METHOD_CATALOG}
        for m in extra_methods:
            for stp in method_step_map.get(m, ()):
                found.add(stp)
    return [step for step in LADDER_STEPS if step in found]


def parse_added_items(text: str) -> Tuple[Dict[str, List[str]], List[str]]:
    """Reads lines such as '2: Review shift-bid rules'. Returns items by phase and unreadable lines."""
    items: Dict[str, List[str]] = {n: [] for n in PHASE_CHECKLIST}
    skipped: List[str] = []
    for raw in (text or "").splitlines():
        line = raw.strip().lstrip("-*• ").replace("**", "")
        if not line:
            continue
        match = re.match(r"^(?:phase\s*)?([1-5])\s*[:.)\-]\s*(.+)$", line, re.IGNORECASE)
        if match:
            items[match.group(1)].append(match.group(2).strip()[:90])
        else:
            skipped.append(line)
    return items, skipped


def build_ai_prompt(
    offer: Dict[str, object],
    org_type: str,
    decision: str,
    tool: str,
    data_choice: List[str],
    selected: Dict[str, List[str]],
    selected_methods: Optional[List[str]] = None,
    active_tools: Optional[List[str]] = None,
) -> str:
    current = "\n".join(
        f"Phase {p['phase_num']} ({p['title']}): {'; '.join(selected[p['phase_num']]) or 'nothing yet'}"
        for p in ENGAGEMENT_PHASES
    )
    methods_line = ", ".join(selected_methods) if selected_methods else "none selected yet"
    stack_line = ", ".join(active_tools) if active_tools else "Power BI, Python, R Programming, Tableau"
    return (
        "You are helping a management and people analytics consultant scope a client proposal.\n"
        f"Offer: {offer['name']}\nClient type: {org_type}\n"
        f"Decision supported: {decision or 'not yet defined'}\nTool in scope: {tool or 'none'}\n"
        f"Stack & analytics sections: {stack_line}\n"
        f"Data available: {', '.join(data_choice) or 'not yet confirmed'}\n"
        f"Selected HR & people analytics methods/KPIs/charts/matrices: {methods_line}\n\n"
        f"Current scope:\n{current}\n\n"
        "Suggest up to one more work item per phase, only where it clearly helps this decision and fits the offer. "
        "Use plain words, under 12 words each. Reply with lines only, in the form '2: item'."
    )


def build_marec_wbs_and_schedule(
    offer: Dict[str, object],
    decision_text: str,
    tool_text: str,
    data_choice: List[str],
    start_date: Optional[date] = None,
    selected: Optional[Dict[str, List[str]]] = None,
    selected_methods: Optional[List[str]] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (wbs_df, gantt_df). Both come from one calendar-day schedule so they always agree."""
    total_days = int(offer.get("duration_days", int(offer.get("duration_weeks", 4)) * 7))
    anchor = start_date or date.today()
    data_txt = ", ".join(data_choice) if data_choice else "client exports"
    tool_txt = tool_text or "the target workflow"
    methods_txt = ", ".join(selected_methods[:4]) if selected_methods else "selected analytics methods"

    plan = [
        ("Power BI + Python + R + Tableau", 0.15, f"Agreed scope for: {decision_text or offer['name']}"),
        ("Python + R + Power BI + Tableau", 0.25, f"Descriptive baseline from {data_txt}"),
        ("R + Python + Power BI + Tableau", 0.25, f"Diagnostic findings & models ({methods_txt}) for {tool_txt}"),
        ("Python + R + Power BI + Tableau", 0.20, "Predictive/Prescriptive scenarios, matrices & decision plan"),
        ("Power BI + Tableau + Python + R", 0.15, str(offer["deliverable"])),
    ]

    wbs_rows, gantt_rows = [], []
    done, cumulative = 0, 0.0
    for phase, (practice, weight, deliverable) in zip(ENGAGEMENT_PHASES, plan):
        wbs_id, package = f"{phase['phase_num']}.0", phase["title"]
        cumulative += weight
        end_day = min(total_days, max(done + 1, round(total_days * cumulative)))
        start, finish = anchor + timedelta(days=done), anchor + timedelta(days=end_day - 1)
        first_wk, last_wk = done // 7 + 1, (end_day - 1) // 7 + 1
        wbs_rows.append({
            "WBS": wbs_id,
            "Phase": package,
            "Analytics step": " + ".join(steps_for((selected or {}).get(phase["phase_num"], []), selected_methods)) or "-",
            "Included work": "\n".join((selected or {}).get(phase["phase_num"], [])),
            "Window": f"W{first_wk}" if first_wk == last_wk else f"W{first_wk}-W{last_wk}",
            "Deliverable": deliverable,
        })
        gantt_rows.append({
            "WBS": wbs_id,
            "Task": f"Phase {phase['phase_num']}: {package}",
            "Practice": practice,
            "Start": pd.Timestamp(start),
            "Finish": pd.Timestamp(finish) + pd.Timedelta(days=1),
            "Start Date": start.isoformat(),
            "Target End": finish.isoformat(),
            "Duration (Days)": end_day - done,
        })
        done = end_day
    return pd.DataFrame(wbs_rows), pd.DataFrame(gantt_rows)


def _fig_png(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=220, bbox_inches="tight", facecolor="white")
    return buf.getvalue()


def build_gantt_png(gantt_df: pd.DataFrame) -> bytes:
    fig = Figure(figsize=(10, 4.2))
    ax = fig.subplots()
    colors = ["#092347", "#0E5A8A", "#0891B2", "#14B8A6", "#64748B"]
    first = gantt_df["Start"].min()
    total = (gantt_df["Finish"].max() - first).days
    for i, row in enumerate(gantt_df.itertuples()):
        left = (row.Start - first).days
        width = (row.Finish - row.Start).days
        ax.barh(i, width, left=left, color=colors[i % len(colors)], height=0.55)
        ax.text(left + width + total * 0.008, i, f"{width}d", va="center", fontsize=8.5, color="#334155")
    ax.set_yticks(range(len(gantt_df)), list(gantt_df["Task"]), fontsize=9.5)
    ax.invert_yaxis()
    ticks = list(range(0, total, 7))
    ax.set_xticks(ticks, [f"W{i + 1}\n{(first + pd.Timedelta(days=d)):%b %d}" for i, d in enumerate(ticks)], fontsize=8.5)
    ax.set_xlim(0, total * 1.05)
    ax.grid(axis="x", color="#CBD5E1", linewidth=0.7)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0)
    last = gantt_df["Finish"].max() - pd.Timedelta(days=1)
    ax.set_title(f"Project schedule: {first:%b %d, %Y} to {last:%b %d, %Y} ({total} days)",
                 loc="left", fontsize=11.5, fontweight="bold", color="#092347")
    return _fig_png(fig)


def build_wbs_png(offer_name: str, wbs_df: pd.DataFrame) -> bytes:
    columns = []
    for row in wbs_df.to_dict("records"):
        number = row["WBS"].split(".")[0]
        items = [x for x in row["Included work"].split("\n") if x]
        columns.append([
            textwrap.wrap(f"{number}.{i}  {item}".replace("$", "\\$"), 22) for i, item in enumerate(items, 1)
        ])
    line_h, pad, gap = 2.1, 2.4, 1.8
    tallest = max([sum(len(t) * line_h + pad + gap for t in col) for col in columns] + [10])
    height = 33 + tallest

    fig = Figure(figsize=(10, height / 10))
    ax = fig.subplots()
    ax.set_xlim(0, 100)
    ax.set_ylim(0, height)
    ax.axis("off")

    def box(cx, cy, w, h, text, fill, color="white", size=8.5, bold=False):
        ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h, boxstyle="round,pad=0,rounding_size=1",
                                    facecolor=fill, edgecolor="#0891B2", linewidth=1))
        ax.text(cx, cy, text, ha="center", va="center", fontsize=size, color=color,
                fontweight="bold" if bold else "normal", linespacing=1.3)

    def line(xs, ys):
        ax.plot(xs, ys, color="#94A3B8", linewidth=1, zorder=0)

    centers = [10, 30, 50, 70, 90]
    box(50, height - 5, 66, 7, textwrap.fill(offer_name, 60), "#092347", size=11.5, bold=True)
    line([50, 50], [height - 8.5, height - 12])
    line([centers[0], centers[-1]], [height - 12, height - 12])
    for cx, row, col in zip(centers, wbs_df.to_dict("records"), columns):
        number = row["WBS"].split(".")[0]
        line([cx, cx], [height - 12, height - 16])
        box(cx, height - 21, 18.6, 10, f"PHASE {number}\n{textwrap.fill(row['Phase'], 17)}", "#0E5A8A", size=9, bold=True)
        step = row["Analytics step"] if row["Analytics step"] != "-" else ("Descriptive + Diagnostic" if number == "1" else "")
        ax.text(cx + 0.7, height - 28.8, step.replace(" + ", " +\n"), ha="center", va="center", fontsize=7.6,
                fontweight="bold", color="#0891B2", linespacing=1.2, bbox=dict(facecolor="white", edgecolor="none", pad=1))
        y = height - 31 - gap
        for task in col:
            h = len(task) * line_h + pad
            line([cx - 9.3, cx - 9.3], [height - 26, y - h / 2])
            line([cx - 9.3, cx - 8], [y - h / 2, y - h / 2])
            box(cx + 0.7, y - h / 2, 17.6, h, "\n".join(task), "#F1F5F9", color="#0F172A", size=7.4)
            y -= h + gap
    return _fig_png(fig)


@st.cache_data(show_spinner=False)
def load_signature_png() -> Optional[bytes]:
    """Founder signature, cropped to the ink so it sits on the signature line."""
    try:
        if SIGNATURE_PATH.exists():
            raw = SIGNATURE_PATH.read_bytes()
        else:
            with urlopen(Request(SIGNATURE_URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=8) as resp:
                raw = resp.read()
        img = Image.open(io.BytesIO(raw)).convert("RGBA")
        flat = Image.new("RGB", img.size, "white")
        flat.paste(img, mask=img.getchannel("A"))
        bbox = flat.convert("L").point(lambda p: 255 if p < 200 else 0).getbbox()
        out = io.BytesIO()
        (flat.crop(bbox) if bbox else flat).save(out, format="PNG")
        return out.getvalue()
    except Exception:
        return None


def default_terms(payment_terms: str, notice_days: int) -> List[Tuple[str, str]]:
    return [
        ("Payment", payment_terms),
        ("Changes", "Work outside this scope is agreed in writing, including fee and schedule, before it starts."),
        ("Confidentiality", "Each party keeps the other's non-public information confidential and uses it only for this engagement."),
        ("Ownership", "Client owns its data and, once paid in full, the final deliverables. MAREC Insights keeps its pre-existing methods, tools, templates and code."),
        ("Termination", f"Either party may end the engagement with {notice_days} days' written notice. Client pays for work performed and approved expenses through that date."),
        ("No guarantee", "Estimates and forecasts are not guarantees of savings or revenue. Employment decisions remain the Client's responsibility."),
        ("Liability", "Each party's total liability is limited to the fees paid under this proposal, and neither is liable for indirect or consequential damages."),
        ("Governing law", "State of Nevada. This proposal is the entire agreement for this scope unless a separate signed master agreement controls."),
    ]


def generate_proposal_pdf_bytes(
    offer: Dict[str, object],
    client: Dict[str, str],
    decision_text: str,
    tool_text: str,
    data_choice: List[str],
    fee_text: str,
    value_note: str,
    terms: List[Tuple[str, str]],
    valid_until: date,
    wbs_df: pd.DataFrame,
    gantt_df: pd.DataFrame,
    wbs_png: bytes,
    gantt_png: bytes,
    signature_png: Optional[bytes],
    tools: Optional[List[str]] = None,
    selected_methods: Optional[List[str]] = None,
    exclusions_note: str = "",
) -> Optional[bytes]:
    if FPDF is None:
        return None
    signed = signature_png is not None
    org = client.get("org") or "Prospective Client"

    pdf = _MarecPDF(
        doc_kicker="MAREC INSIGHTS | SCOPE OF ENGAGEMENT & PROPOSAL" + ("" if signed else " | DRAFT, UNSIGNED"),
        doc_title=str(offer["name"]),
    )

    def heading(title: str, need: float = 30) -> None:
        if pdf.get_y() + need > pdf.h - 18:
            pdf.add_page()
        pdf.section_heading(title)

    def table(rows: List[List[str]], widths: Tuple[int, ...]) -> None:
        pdf.set_font("Helvetica", "", 8.2)
        pdf.set_text_color(30, 41, 59)
        pdf.set_draw_color(203, 213, 225)
        pdf.set_fill_color(226, 232, 240)
        with pdf.table(col_widths=widths, text_align="LEFT", line_height=4.4, padding=1.2) as t:
            for r in rows:
                t.row([_latin1_safe(c) for c in r])
        pdf.ln(3)

    pdf.add_branded_cover_header()
    pdf.kv_row("Prepared for", org)
    pdf.kv_row("Attention", ", ".join(x for x in (client.get("contact"), client.get("title")) if x) or "To be confirmed")
    pdf.kv_row("Organization type", client.get("type", ""))
    pdf.kv_row("Proposal valid until", f"{valid_until:%B %d, %Y}")
    pdf.ln(2)

    heading("1. Objective & Scope of Engagement")
    pdf.body_text(str(offer["desc"]))
    pdf.kv_row("Decision supported", decision_text or "To be confirmed at kickoff")
    pdf.kv_row("Tool / system", tool_text or "Not applicable")
    pdf.kv_row("Data to be provided", ", ".join(data_choice) if data_choice else "To be confirmed")
    if selected_methods:
        pdf.kv_row("Selected methods & outputs", ", ".join(selected_methods))
    pdf.ln(2)

    heading("2. 5-Phase Approach & 4 Analytics Steps (Power BI, Python, R & Tableau)", need=75)
    pdf.body_text("Combines the 5 engagement phases with Descriptive, Diagnostic, Predictive, and Prescriptive analytics across Power BI, Python, R Programming, and Tableau.")
    rows = wbs_df.to_dict("records")
    table([["Phase", "Analytics step", "Included work"]] + [
        [f"{r['WBS'].split('.')[0]}. {r['Phase']}", "Descriptive + Diagnostic" if r["WBS"] == "1.0" and r["Analytics step"] == "-" else r["Analytics step"],
         "\n".join(f"- {x}" for x in r["Included work"].split("\n") if x) or "To be defined"]
        for r in rows
    ], (36, 28, 100))
    covered = steps_for([x for r in rows for x in r["Included work"].split("\n")], selected_methods)
    pdf.kv_row("Analytics steps covered", ", ".join(covered) or "To be defined")
    if selected_methods:
        pdf.kv_row("KPIs, methods, charts & matrices", ", ".join(selected_methods))
    _pdf_ladder_df = build_ladder_tool_breakdown(
        selected_methods=selected_methods or [],
        selected_items={r["WBS"].split(".")[0]: [x for x in r["Included work"].split("\n") if x] for r in rows},
        active_tools=tools or CORE_STACK_TOOLS,
        active_steps=covered or list(LADDER_STEPS),
    )
    if not _pdf_ladder_df.empty:
        table(
            [["Analytics step", "Selected methods / KPIs", "Tools & role"]] + [
                [str(r["Analytics Step"]), str(r["Selected Methods / KPIs"]), str(r["Tool Execution"])]
                for r in _pdf_ladder_df.to_dict("records")
            ],
            (32, 62, 70),
        )
    _pdf_ladder_df = build_ladder_tool_breakdown(
        selected_methods=selected_methods or [],
        selected_items={r["WBS"].split(".")[0]: [x for x in r["Included work"].split("\n") if x] for r in rows},
        active_tools=tools or CORE_STACK_TOOLS,
        active_steps=covered or list(LADDER_STEPS),
    )
    if not _pdf_ladder_df.empty:
        table(
            [["Analytics step", "Selected methods / KPIs", "Tools & role"]] + [
                [str(r["Analytics Step"]), str(r["Selected Methods / KPIs"]), str(r["Tool Execution"])]
                for r in _pdf_ladder_df.to_dict("records")
            ],
            (32, 62, 70),
        )
    if tools:
        pdf.kv_row("Tools", ", ".join(tools))
    pdf.kv_row("Final deliverable", str(offer["deliverable"]))
    pdf.kv_row("Measure of success", str(offer["success"]))
    pdf.ln(1.5)
    pdf.body_text(METHODS_NOTE)

    pdf.add_page()
    pdf.section_heading("3. Work Breakdown Structure by Phase")
    wbs_w, wbs_h = Image.open(io.BytesIO(wbs_png)).size
    draw_w = min(pdf.epw, 170.0 * wbs_w / wbs_h)
    pdf.image(io.BytesIO(wbs_png), x=pdf.l_margin + (pdf.epw - draw_w) / 2, w=draw_w)
    pdf.ln(3)
    table([["Phase", "Phase deliverable", "Weeks"]] + [
        [f"{r['WBS'].split('.')[0]}. {r['Phase']}", r["Deliverable"], r["Window"]] for r in wbs_df.to_dict("records")
    ], (40, 106, 18))

    heading("4. Project Timeline by Phase (Gantt Chart)", need=115)
    pdf.image(io.BytesIO(gantt_png), x=pdf.l_margin, w=pdf.epw)
    pdf.ln(3)
    sched = gantt_df[["Task", "Start Date", "Target End", "Duration (Days)"]].astype(str).values.tolist()
    table([["Phase", "Start", "End", "Days"]] + sched, (80, 30, 30, 15))

    heading("5. Client Responsibilities & Exclusions", need=40)
    exclusions = "Not included: legal advice, software licenses, system implementation or staffing placement."
    if "Quarterly" not in str(offer["name"]):
        exclusions += " Monitoring after the final readout is scoped separately."
    if exclusions_note.strip():
        exclusions += f" Additional notes: {exclusions_note.strip()}"
    pdf.bullet_list([
        "Name one decision owner and one data contact.",
        "Provide the data exports and access within 3 business days of the start date; later delivery moves the schedule.",
        "Review drafts within 3 business days.",
        exclusions,
    ])

    heading("6. Investment", need=35)
    pdf.kv_row("Professional fee", fee_text)
    if value_note:
        pdf.kv_row("Illustrative value", value_note)
    pdf.ln(2)

    heading("7. Terms")
    for label, text in terms:
        if pdf.get_y() > pdf.h - 32:
            pdf.add_page()
        pdf.kv_row(label, text)
        pdf.ln(0.8)
    pdf.ln(2)

    heading("8. Data Protection & Human Approval")
    pdf.body_text(
        "Sensitive identifiers are masked before any public AI review, and numeric values are preserved by default. "
        "Unmasked data stays restricted, and a named human reviewer approves outputs that affect people."
    )

    heading("9. Acceptance & Signatures", need=85)
    pdf.body_text(
        f"By signing, {org} accepts the scope, schedule, fee and terms of this proposal and authorizes MAREC Insights to begin."
    )
    top, gap = pdf.get_y() + 2, 10.0
    col_w = (pdf.epw - gap) / 2
    left, right = pdf.l_margin, pdf.l_margin + col_w + gap
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_text_color(9, 35, 71)
    pdf.set_xy(left, top)
    pdf.cell(col_w, 5, "MAREC Insights")
    pdf.set_xy(right, top)
    pdf.cell(col_w, 5, _latin1_safe(f"Client: {org}"[:48]))

    line_y = top + 28
    if signature_png:
        pdf.image(io.BytesIO(signature_png), x=left + 2, y=top + 6, h=22)
    pdf.set_draw_color(15, 23, 42)
    pdf.set_text_color(30, 41, 59)
    mine = [("Signature", ""), ("Name", FOUNDER_NAME), ("Title", FOUNDER_ROLE),
            ("Date", f"{date.today():%B %d, %Y}" if signed else "")]
    theirs = [("Signature", ""), ("Name", client.get("contact", "")), ("Title", client.get("title", "")), ("Date", "")]
    for x, rows in ((left, mine), (right, theirs)):
        for i, (label, value) in enumerate(rows):
            y = line_y + i * 11
            pdf.line(x, y, x + col_w, y)
            pdf.set_font("Helvetica", "", 7.5)
            pdf.set_xy(x, y + 0.5)
            pdf.cell(col_w, 3.5, label)
            if value:
                pdf.set_font("Helvetica", "", 9)
                pdf.set_xy(x, y - 5)
                pdf.cell(col_w, 4.5, _latin1_safe(value))
    return pdf.to_bytes()


# ---------------------------------------------------------------------------
# AI tool validation
# ---------------------------------------------------------------------------
@dataclass
class ValidationResult:
    n_rows: int
    mae: float
    wape: float
    mape: float
    bias_pct: float
    fairness_ratio: Optional[float]
    worst_group: str
    best_group: str
    rule_violation_pct: Optional[float]
    checks: List[Dict[str, str]]
    verdict: str
    group_df: pd.DataFrame


def run_tool_validation(
    df: pd.DataFrame,
    actual_col: str,
    pred_col: str,
    group_col: Optional[str],
    sched_col: Optional[str],
    ot_col: Optional[str],
    wape_max: float,
    bias_max: float,
    fairness_max: float,
    rule_cap_pct: float,
    rule_max_pct: float,
) -> Optional[ValidationResult]:
    cols = [actual_col, pred_col] + [c for c in (group_col, sched_col, ot_col) if c]
    data = df[list(dict.fromkeys(cols))].copy()
    data[actual_col] = pd.to_numeric(data[actual_col], errors="coerce")
    data[pred_col] = pd.to_numeric(data[pred_col], errors="coerce")
    data = data.dropna(subset=[actual_col, pred_col])
    if data.empty:
        return None

    actual = data[actual_col].astype(float)
    pred = data[pred_col].astype(float)
    err = pred - actual
    abs_err = err.abs()
    actual_total = float(actual.abs().sum())

    mae = round(float(abs_err.mean()), 2)
    wape = round(float(abs_err.sum()) / actual_total * 100.0, 2) if actual_total > 0 else float("nan")
    nonzero = actual != 0
    mape = round(float((abs_err[nonzero] / actual[nonzero].abs()).mean() * 100.0), 2) if nonzero.any() else float("nan")
    bias_pct = round(float(err.sum()) / float(actual.sum()) * 100.0, 2) if float(actual.sum()) != 0 else float("nan")

    group_df = pd.DataFrame()
    fairness_ratio: Optional[float] = None
    worst_group, best_group = "N/A", "N/A"
    if group_col:
        tmp = pd.DataFrame(
            {"grp": data[group_col].astype(str), "actual": actual, "err": err, "abs_err": abs_err}
        )
        grp = tmp.groupby("grp").agg(
            Rows=("actual", "size"),
            Actual=("actual", "sum"),
            AbsErr=("abs_err", "sum"),
            Err=("err", "sum"),
        )
        grp = grp[grp["Actual"] != 0]
        if not grp.empty:
            grp["WAPE %"] = (grp["AbsErr"] / grp["Actual"].abs() * 100.0).round(2)
            grp["Bias %"] = (grp["Err"] / grp["Actual"] * 100.0).round(2)
            group_df = grp[["Rows", "WAPE %", "Bias %"]].reset_index().rename(columns={"grp": str(group_col)})
            if len(group_df) >= 2:
                hi = group_df.loc[group_df["WAPE %"].idxmax()]
                lo = group_df.loc[group_df["WAPE %"].idxmin()]
                worst_group, best_group = str(hi[str(group_col)]), str(lo[str(group_col)])
                fairness_ratio = round(float(hi["WAPE %"]) / max(float(lo["WAPE %"]), 0.01), 2)

    rule_violation_pct: Optional[float] = None
    if sched_col and ot_col:
        sched = pd.to_numeric(data[sched_col], errors="coerce")
        ot = pd.to_numeric(data[ot_col], errors="coerce")
        share = (ot / sched.where(sched > 0)) * 100.0
        valid = share.dropna()
        if not valid.empty:
            rule_violation_pct = round(float((valid > rule_cap_pct).mean() * 100.0), 1)

    checks: List[Dict[str, str]] = []

    def add(name: str, ok: Optional[bool], detail: str) -> None:
        status = "Not tested" if ok is None else ("Pass" if ok else "Fail")
        checks.append({"Check": name, "Result": status, "Detail": detail})

    add("Backtest accuracy (WAPE)", None if np.isnan(wape) else wape <= wape_max,
        f"WAPE {wape}% vs limit {wape_max:.0f}%")
    add("Systematic bias", None if np.isnan(bias_pct) else abs(bias_pct) <= bias_max,
        f"Bias {bias_pct:+.1f}% (negative = under-forecast) vs +/-{bias_max:.0f}%")
    add("Fairness across groups", None if fairness_ratio is None else fairness_ratio <= fairness_max,
        "Select a group column with >= 2 groups" if fairness_ratio is None
        else f"Worst/best group error ratio {fairness_ratio}x ({worst_group} vs {best_group}) vs limit {fairness_max}x")
    add("Work-rule / overtime check", None if rule_violation_pct is None else rule_violation_pct <= rule_max_pct,
        "Select scheduled and overtime columns" if rule_violation_pct is None
        else f"{rule_violation_pct}% of rows exceed {rule_cap_pct:.0f}% overtime vs limit {rule_max_pct:.0f}%")

    fails = sum(1 for c in checks if c["Result"] == "Fail")
    if fails == 0:
        verdict = "GO"
    elif fails <= 2 and (np.isnan(wape) or wape <= 2 * wape_max):
        verdict = "FIX"
    else:
        verdict = "HOLD"

    return ValidationResult(
        n_rows=int(len(data)), mae=mae, wape=wape, mape=mape, bias_pct=bias_pct,
        fairness_ratio=fairness_ratio, worst_group=worst_group, best_group=best_group,
        rule_violation_pct=rule_violation_pct, checks=checks, verdict=verdict, group_df=group_df,
    )


def generate_validation_pdf_bytes(
    res: ValidationResult,
    tool_name: str,
    table_name: str,
    reviewer: str,
    lens: str,
) -> Optional[bytes]:
    if FPDF is None:
        return None

    verdict_text = {
        "GO": "GO - Output met every tested threshold. Proceed with the monitoring plan below.",
        "FIX": "FIX - One or two checks failed. Fix the flagged issues, then re-run before relying on the tool.",
        "HOLD": "HOLD - Multiple checks failed or accuracy is far outside tolerance. Do not rely on the tool yet.",
    }[res.verdict]
    untested = [c["Check"] for c in res.checks if c["Result"] == "Not tested"]

    pdf = _MarecPDF(
        doc_kicker="MAREC INSIGHTS | INDEPENDENT AI & WORKFORCE TOOL VALIDATION",
        doc_title=f"Validation Report: {tool_name}",
    )
    pdf.add_branded_cover_header()

    pdf.section_heading("1. Validation Summary & Verdict")
    pdf.kv_row("Tool Validated", tool_name)
    pdf.kv_row("Dataset & Lens", f"{table_name} ({lens}) - {res.n_rows} rows")
    pdf.kv_row("Named Reviewer", reviewer)
    pdf.kv_row("Overall Verdict", verdict_text)
    pdf.kv_row("Headline Metrics", f"WAPE: {res.wape}% | MAPE: {res.mape}% | MAE: {res.mae} | Bias: {res.bias_pct:+.2f}%")
    pdf.ln(1.5)

    pdf.section_heading("2. Threshold & Governance Checks")
    pdf.render_table(pd.DataFrame(res.checks), col_widths=[56, 26, 106])

    pdf.section_heading("3. Group-Level Error (Fairness Review)")
    if not res.group_df.empty:
        pdf.render_table(res.group_df, col_widths=[76, 36, 38, 38])
    else:
        pdf.body_text("No group column selected for fairness breakdown.")

    pdf.section_heading("4. Post-Validation Monitoring Plan")
    pdf.bullet_list(
        [
            "Re-run this backtest on each new schedule cycle and compare against this baseline.",
            "Re-check bias and group error ratio monthly; escalate if any check flips to Fail.",
            "Keep a rollback plan: revert to the prior scheduling method if drift exceeds tolerance.",
            "Record version, approver and date for every tool output used in a people decision.",
        ]
    )
    if untested:
        pdf.body_text(f"Note: Not tested in this run: {', '.join(untested)}. Treat the verdict as provisional.")

    pdf.add_disclaimer_footer()
    return pdf.to_bytes()


# ---------------------------------------------------------------------------
# Tab 4: AI Safety & Vendor Checklist PDF
# ---------------------------------------------------------------------------
def generate_safety_checklist_pdf_bytes(
    vendor_name: str,
    safeguard_checks: List[Tuple[str, bool]],
    vendor_checks: List[Tuple[str, bool]],
    vendor_notes: str,
) -> Optional[bytes]:
    if FPDF is None:
        return None

    total = len(safeguard_checks) + len(vendor_checks)
    done = sum(1 for _, ok in safeguard_checks + vendor_checks if ok)

    pdf = _MarecPDF(
        doc_kicker="MAREC INSIGHTS | AI READINESS & VENDOR GOVERNANCE CHECKLIST",
        doc_title=f"AI Safety Checklist: {vendor_name or 'Unnamed Tool'}",
    )
    pdf.add_branded_cover_header()

    pdf.section_heading("1. Readiness Summary")
    pdf.kv_row("Vendor / Tool", vendor_name or "Unnamed tool")
    pdf.kv_row("Confirmed Items", f"{done} of {total} items confirmed")
    pdf.body_text("Open items should be resolved before any AI output is used in a people or operational decision.")

    pdf.section_heading("2. Safeguards in Every Engagement")
    sg_df = pd.DataFrame(
        [{"Status": "Confirmed" if ok else "Open", "Safeguard": t} for t, ok in safeguard_checks]
    )
    pdf.render_table(sg_df, col_widths=[28, 160])

    pdf.section_heading("3. Vendor Due-Diligence Questions")
    vq_df = pd.DataFrame(
        [{"Status": "Confirmed" if ok else "Open", "Question": q} for q, ok in vendor_checks]
    )
    pdf.render_table(vq_df, col_widths=[28, 160])

    pdf.section_heading("4. Vendor Answers & Evidence Notes")
    pdf.body_text(vendor_notes.strip() if vendor_notes.strip() else "None recorded.")

    pdf.add_disclaimer_footer()
    return pdf.to_bytes()


# ---------------------------------------------------------------------------
# Developer artifacts and 5-phase + 4-analytics-step diagnostic pack + PDF
# ---------------------------------------------------------------------------
def generate_dev_artifacts(
    table_name: str,
    sql_prefix: str,
    noise_pct: float,
    num_col: Optional[str],
    cat_col: Optional[str],
    columns: List[str],
) -> Dict[str, str]:
    safe_table = f"{sql_prefix}{table_name}" if sql_prefix else table_name
    safe_num = num_col or (columns[0] if columns else "metric_value")
    safe_cat = cat_col or (columns[0] if columns else "segment")
    cols_preview = ", ".join(columns[:8]) if columns else "*"

    schema_brief = (
        f"Dataset table: `{safe_table}` | Noise level: {noise_pct:.0f}% | Key columns: {cols_preview}. "
        f"Evaluates `{safe_num}` across `{safe_cat}` across 5 Engagement Phases × 4 Analytics Steps "
        f"(Descriptive, Diagnostic, Predictive, Prescriptive) using Power BI, Python, R Programming, and Tableau."
    )

    python_code = f"""import numpy as np
import pandas as pd

real_df = pd.read_excel("{table_name}_Workbook.xlsx", sheet_name="Cleaned_Real")
masked_df = pd.read_excel("{table_name}_Workbook.xlsx", sheet_name="Masked_Safe")

print("Cleaned Real shape:", real_df.shape)
print("Masked Safe shape:", masked_df.shape)

if "{safe_cat}" in masked_df.columns and "{safe_num}" in masked_df.columns:
    # Descriptive & Diagnostic summary
    summary = (
        masked_df.groupby("{safe_cat}", dropna=False)["{safe_num}"]
        .agg(count="count", mean="mean", std="std", median="median", total="sum")
        .round(2)
    )
    print(summary)

    # Predictive / Prescriptive Monte Carlo simulation (P10 / P50 / P90)
    vals = pd.to_numeric(masked_df["{safe_num}"], errors="coerce").dropna().to_numpy(dtype=float)
    if len(vals) > 0:
        rng = np.random.default_rng(42)
        draws = rng.choice(vals, size=(2000, max(len(vals), 10)), replace=True).mean(axis=1)
        p10, p50, p90 = np.percentile(draws, [10, 50, 90]).round(2)
        print(f"Monte Carlo mean P10/P50/P90: {{p10}} / {{p50}} / {{p90}}")
"""

    r_code = f"""library(dplyr)
library(readxl)

real_df <- read_excel("{table_name}_Workbook.xlsx", sheet = "Cleaned_Real")
masked_df <- read_excel("{table_name}_Workbook.xlsx", sheet = "Masked_Safe")

if (all(c("{safe_cat}", "{safe_num}") %in% names(masked_df))) {{
  # Descriptive & Normal / Z-score check
  summary_tbl <- masked_df %>%
    mutate(num_val = as.numeric(.data[["{safe_num}"]])) %>%
    group_by(.data[["{safe_cat}"]]) %>%
    summarise(
      n = n(),
      mean_val = round(mean(num_val, na.rm = TRUE), 2),
      sd_val = round(sd(num_val, na.rm = TRUE), 2),
      total_val = round(sum(num_val, na.rm = TRUE), 2),
      .groups = "drop"
    ) %>%
    arrange(desc(total_val))

  print(summary_tbl)

  # Diagnostic ANOVA across segments
  fit <- aov(as.numeric(masked_df[["{safe_num}"]]) ~ as.factor(masked_df[["{safe_cat}"]]))
  print(summary(fit))
}}
"""

    pg_ddl = f"""CREATE TABLE IF NOT EXISTS {safe_table} (
    record_id SERIAL PRIMARY KEY,
    "{safe_cat}" VARCHAR(120),
    "{safe_num}" NUMERIC(14, 2),
    privacy_noise_pct NUMERIC(5, 2) DEFAULT {noise_pct:.2f},
    ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_{safe_table}_{safe_cat}
    ON {safe_table} ("{safe_cat}");
"""

    power_bi_dax = f"""// MAREC Insights Power BI Measures for '{safe_table}'
Total {safe_num} = SUM('{safe_table}'[{safe_num}])

Avg {safe_num} = AVERAGE('{safe_table}'[{safe_num}])

{safe_cat} Share % =
DIVIDE(
    SUM('{safe_table}'[{safe_num}]),
    CALCULATE(SUM('{safe_table}'[{safe_num}]), ALL('{safe_table}'[{safe_cat}]))
)
"""

    tableau_spec = f"""# MAREC Insights Tableau Specification for '{safe_table}'
# Columns & Shelves:
#   Columns : {safe_cat}
#   Rows    : AVG({safe_num}), SUM({safe_num})
#   Color   : {safe_cat} (Segment / BCG / RICE Tier)
#   Tooltip : Include sample count, mean, and variance vs. Phase 2 baseline
"""

    return {
        "Schema Brief": schema_brief,
        "Python": python_code,
        "R Programming": r_code,
        "Power BI": power_bi_dax,
        "Tableau": tableau_spec,
        "PostgreSQL DDL": pg_ddl,
    }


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
            {"Track": "HR Analytics (What)", "Analytics Step": "Descriptive + Diagnostic", "Tools": "Power BI · Python · R · Tableau", "Applied to Active Source": f"Primary KPI = `{metric}` (Mean={overall_mean}, Total={overall_sum}) across {len(df)} records."},
            {"Track": "People Analytics (Why)", "Analytics Step": "Diagnostic + Predictive", "Tools": "Python · R Programming · Power BI", "Applied to Active Source": hypothesis_text},
            {"Track": "Management Consulting (Decision)", "Analytics Step": "Prescriptive Alignment", "Tools": "Power BI · Tableau · Python · R", "Applied to Active Source": f"Owner: {decision_owner} | Target: Improve `{metric}` across `{segment}` with privacy-safe governance."},
        ]
    )

    phase_2_df = pd.DataFrame(
        [
            {"Framework": "PESTEL", "Analytics Step": "Descriptive", "Tools": "Python · R · Power BI · Tableau", "Diagnostic Note": f"[{dataset_label}] Govern PII/HIPAA/IP ({noise_pct:.0f}% optional noise), labor/operating cost pressure, and repeatable ETL automation."},
            {"Framework": "SWOT", "Analytics Step": "Descriptive", "Tools": "Python · Tableau · Power BI · R", "Diagnostic Note": f"[{dataset_label}] Strength: clean multi-tab audit; Weakness: manual handoffs; Opportunity: cross-segment balancing; Threat: unmasked leaks."},
            {"Framework": "Porter's Five Forces", "Analytics Step": "Descriptive", "Tools": "Power BI · Tableau · R · Python", "Diagnostic Note": f"[{dataset_label}] Strengthen bargaining leverage and switching resilience through BI/Tableau/Python/R workforce intelligence."},
        ]
    )

    phase_3_df = pd.DataFrame(
        [
            {"Lens": "HR Analytics — Benchmark & Trend", "Analytics Step": "Diagnostic", "Tools": "Power BI · Tableau · R · Python", "Finding": f"`{top_seg}` leads `{metric}` at {top_mean} vs `{low_seg}` at {low_mean} ({spread_ratio}x spread)."},
            {"Lens": "People Analytics — Separate Causes from Noise", "Analytics Step": "Diagnostic", "Tools": "R Programming · Python · Power BI", "Finding": f"Compare `{dataset_label}` ({noise_pct:.0f}% noise) against Cleaned Real baseline before attributing variance."},
            {"Lens": "Consulting — VRIN & Blue Ocean (ERRC)", "Analytics Step": "Diagnostic → Prescriptive", "Tools": "Python · R · Tableau · Power BI", "Finding": "Eliminate manual spreadsheet patching; Reduce unbudgeted spikes; Raise cross-trained coverage; Create repeatable decision pipelines."},
        ]
    )

    phase_4_df = pd.DataFrame(
        [
            {"Lens": "HR Analytics — Cost & Benefit", "Analytics Step": "Prescriptive", "Tools": "Power BI · Python · R · Tableau", "Action": f"Quantify unit cost vs revenue/output impact on `{metric}` before scaling changes."},
            {"Lens": "Predictive: Forecast & Monte Carlo", "Analytics Step": "Predictive", "Tools": "Python · R Programming · Tableau", "Action": "Forecast demand, attrition or absence where history supports it, and test on unseen data."},
            {"Lens": "People Analytics — Scenario, Risk & Fairness", "Analytics Step": "Predictive + Prescriptive", "Tools": "R Programming · Python · Power BI", "Action": "Check group parity across segments so schedule or policy shifts do not create unfair burden."},
            {"Lens": "Consulting — RICE Ranking & Plan", "Analytics Step": "Prescriptive", "Tools": "Power BI · Tableau · Python · R", "Action": f"Calculated RICE Score = {rice_score} (Reach={reach}, Impact={impact}, Confidence={confidence_pct}%, Effort={effort_weeks} wks)."},
        ]
    )

    phase_5_df = pd.DataFrame(
        [
            {"Lens": "HR Analytics — Scorecard & Dashboard", "Analytics Step": "Prescriptive", "Tools": "Power BI · Tableau", "Deliverable": f"Publish Power BI DAX, Tableau views & PostgreSQL tables for `{table_name}`."},
            {"Lens": "People Analytics — Accuracy, Drift & Human Approval", "Analytics Step": "Prescriptive + Diagnostic", "Tools": "Python · R Programming · Power BI", "Deliverable": "Keep human-in-the-loop sign-off on all model outputs and monitor metric drift."},
            {"Lens": "Consulting — Change Management & Review", "Analytics Step": "Prescriptive", "Tools": "Power BI · Tableau · Python · R", "Deliverable": "30-day diagnostic checkpoint reviewing KPI movement against Phase 1 baseline."},
        ]
    )

    blueprint_df = pd.DataFrame(
        [
            {
                "Phase": f"{p['phase_num']}. {p['title']}",
                "Analytics Step": p["analytics"],
                "HR Analytics": p["hr_analytics"],
                "People Analytics": p["people_analytics"],
                "Consulting": p["consulting"],
                "Power BI · Python · R · Tableau": p["tools"],
            }
            for p in ENGAGEMENT_PHASES
        ]
    )

    bcg_df = pd.DataFrame(bcg_rows)

    pdf_bytes: Optional[bytes] = None
    if FPDF is not None:
        pdf = _MarecPDF(
            doc_kicker="MAREC INSIGHTS | 5-PHASE + 4-STEP ANALYTICS DIAGNOSTIC",
            doc_title=f"Diagnostic Report: {table_name}",
        )
        pdf.add_branded_cover_header()

        pdf.section_heading("Executive Summary")
        pdf.kv_row("Active Dataset", f"{table_name} ({dataset_label}, Noise: {noise_pct:.0f}%)")
        pdf.kv_row("Decision Owner", decision_owner)
        pdf.kv_row("Testable Hypothesis", hypothesis_text)
        pdf.kv_row("Leading Segment", f"{top_seg} (Mean: {top_mean}, Spread: {spread_ratio}x)")
        pdf.kv_row("RICE Priority Score", str(rice_score))
        pdf.ln(1.5)

        pdf.section_heading("5-Phase + 4-Step Blueprint (Power BI, Python, R Programming & Tableau)")
        pdf.render_table(blueprint_df, col_widths=[28, 36, 30, 32, 32, 40])

        pdf.section_heading("Phase 1: Frame the Decision")
        pdf.render_table(phase_1_df, col_widths=[40, 38, 34, 76])

        pdf.section_heading("Phase 2: Baseline & Environment (PESTEL, SWOT, Porter's Five Forces)")
        pdf.render_table(phase_2_df, col_widths=[32, 34, 42, 80])

        pdf.section_heading("Phase 3: Diagnose (Benchmarks, Hypothesis Testing, VRIN & Blue Ocean)")
        pdf.render_table(phase_3_df, col_widths=[46, 34, 108])

        if not bcg_df.empty:
            pdf.section_heading("Phase 3B: BCG Matrix Positioning")
            pdf.render_table(bcg_df, col_widths=[32, 18, 26, 26, 42, 44])

        pdf.section_heading("Phase 4: Decide (Cost/Benefit, Fairness Check & RICE Plan)")
        pdf.render_table(phase_4_df, col_widths=[46, 34, 108])

        pdf.section_heading("Phase 5: Act & Monitor (Scorecard, Drift & Human Approval)")
        pdf.render_table(phase_5_df, col_widths=[46, 34, 108])

        pdf.add_disclaimer_footer()
        pdf_bytes = pdf.to_bytes()

    return {
        "rice_score": rice_score,
        "top_seg": top_seg,
        "top_mean": top_mean,
        "spread_ratio": spread_ratio,
        "overall_mean": overall_mean,
        "blueprint_df": blueprint_df,
        "phase_1_df": phase_1_df,
        "phase_2_df": phase_2_df,
        "phase_3_df": phase_3_df,
        "bcg_df": bcg_df,
        "phase_4_df": phase_4_df,
        "phase_5_df": phase_5_df,
        "pdf_bytes": pdf_bytes,
    }


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("🦜 Marec Insights Studio")
    st.subheader("🛠️ Tool & Analytics Sections")
    selected_stack_sections = st.multiselect(
        "Highlight / filter by platform:",
        options=CORE_STACK_TOOLS,
        default=CORE_STACK_TOOLS,
        key="sidebar_stack_filter",
    )
    selected_ladder_sections = st.multiselect(
        "Highlight / filter by analytics step:",
        options=list(LADDER_STEPS),
        default=list(LADDER_STEPS),
        key="sidebar_ladder_filter",
    )
    with st.expander("⚙️ Advanced settings (optional)", expanded=False):
        noise_pct = st.slider("Optional numeric noise on masked copy (%)", min_value=0, max_value=50, value=0, step=1)
        sql_prefix = st.text_input("SQL table prefix", value="safe_table_")
        parse_text_cols = st.checkbox("Parse unstructured text columns", value=True)
        if st.button("Reset session state", key="reset_session_btn"):
            st.session_state.clear()
            st.rerun()

    st.divider()
    st.subheader("🔒 Privacy & Open-Source Exports")
    st.markdown(f"**Numeric noise:** `{noise_pct}%` *(0% = numbers preserved)*")
    st.caption(
        "Open-source stack: pandas + openpyxl (.xlsx), fpdf2 (.pdf), and plotly (Gantt & charts)."
    )

    st.divider()
    st.subheader("🧰 MAREC Offers")
    for o in OFFERS:
        st.markdown(
            html_block(
                f"""
<div class="offer-card">
<div class="offer-tag">{o['tag']}</div>
<div class="offer-name">{o['name']}</div>
<div class="offer-desc">{o['desc']}</div>
</div>
"""
            ),
            unsafe_allow_html=True,
        )
    st.markdown(f"[🌐 marec.site]({SITE_URL}) · [💼 LinkedIn]({LINKEDIN_URL}) · [📄 Dataset & guide (PDF)]({GUIDE_URL})")
    st.caption(f"{CONTACT_EMAIL} · Direct: {CONTACT_PHONE} · Alt: {ALT_PHONE}")


# ---------------------------------------------------------------------------
# Hero banner
# ---------------------------------------------------------------------------
_logo_uri = logo_data_uri(260)
_logo_html = (
    f'<div class="hero-brand-col">'
    f'<img class="hero-logo" src="{_logo_uri}" alt="Marec Insights parrot"/>'
    f'<div class="hero-logo-caption">Marec Insights</div>'
    f'</div>'
    if _logo_uri
    else '<div class="hero-brand-col"><div class="hero-logo-caption">Marec Insights</div></div>'
)
st.markdown(
    html_block(
        f"""
<div class="marec-hero">
{_logo_html}
<div>
<div class="marec-kicker">POWER BI · PYTHON · R PROGRAMMING · TABLEAU · 5 PHASES × 4 ANALYTICS STEPS · {TAGLINE.upper()}</div>
<div class="marec-title">Marec Insights Studio</div>
<p class="marec-sub">
<strong>People analytics</strong> explains what drives outcomes, <strong>HR &amp; data analytics</strong> measures and forecasts across
<strong>Descriptive, Diagnostic, Predictive, and Prescriptive</strong> steps, and <strong>management consulting</strong> turns the answer into a plan across
five phases using <strong>Power BI, Python, R Programming, and Tableau</strong>.
</p>
<span class="chip">Power BI · Python · R Programming · Tableau</span>
<span class="chip">5 Phases × 4 Analytics Steps</span>
<span class="chip">Scope of Engagement &amp; signed PDF proposals</span>
</div>
</div>
"""
    ),
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Shared data intake
# ---------------------------------------------------------------------------
with st.expander("📖 How to use this app (5 quick steps)", expanded=True):
    for _i, _step in enumerate(HOW_TO_STEPS, start=1):
        st.markdown(f"{_i}. {_step}")

st.markdown("### Step 1 · Add your data")
uploaded_files = st.file_uploader(
    "Drag in an Excel, CSV or PDF file (or skip to use the sample data)",
    type=["xlsx", "xls", "csv", "pdf"],
    accept_multiple_files=True,
)

sources_map, load_msg = load_sources_from_upload(uploaded_files)
st.success(load_msg)

_table_names = list(sources_map.keys())
if len(_table_names) > 1:
    selected_table = st.selectbox(
        "Which sheet or file do you want to work with?",
        options=_table_names,
        format_func=lambda name: f"{name} ({sources_map[name].shape[0]} rows × {sources_map[name].shape[1]} cols)",
    )
else:
    selected_table = _table_names[0]
    st.caption(f"Working with: `{selected_table}` ({sources_map[selected_table].shape[0]} rows × {sources_map[selected_table].shape[1]} cols)")

raw_table_df = sources_map[selected_table]

st.markdown("### Step 2 · What do you want to do?")


view = st.radio(
    "Choose a task",
    [VIEW_CLEAN, VIEW_VAL, VIEW_DIAG, VIEW_SAFETY, VIEW_SCOPE, VIEW_CHECK, VIEW_DEV],
    horizontal=True,
    label_visibility="collapsed",
    key="task_view",
)

custom_hints_list: List[str] = []
custom_regex_patterns: List[Tuple[str, re.Pattern[str]]] = []

if view == VIEW_CLEAN:
    with st.expander("🧩 Custom masking rules for HIPAA, payroll & IP (optional)", expanded=False):
        c_hints_raw = st.text_input(
            "Extra sensitive column name keywords (comma-separated)",
            value="badge_id, pt_code, cap_rate, room_block_rule",
            key=f"c_hints_{selected_table}",
        )
        c_regex_raw = st.text_area(
            "Extra regex patterns to redact inside text columns (one regex per line)",
            value="\\bBADGE-?\\d+\\b\n\\bCASE-?\\d+\\b",
            height=75,
            key=f"c_regex_{selected_table}",
        )
        custom_hints_list = [x.strip() for x in c_hints_raw.split(",") if x.strip()]
        custom_regex_patterns = _compile_custom_patterns(c_regex_raw)

cleaned_df, scorecard = clean_and_score_table(
    raw_table_df,
    parse_text=parse_text_cols,
    extra_hints=custom_hints_list,
    extra_patterns=custom_regex_patterns,
)
sanitized_df, inline_mask_hits = build_sanitized_fake_data(
    cleaned_df=cleaned_df,
    noise_pct=float(noise_pct),
    pii_cols=scorecard.pii_column_names,
    seed=42,
    extra_patterns=custom_regex_patterns,
)

sig = hashlib.md5(
    f"{selected_table}|{noise_pct}|{parse_text_cols}|{len(cleaned_df)}|{','.join(custom_hints_list)}|{len(custom_regex_patterns)}".encode("utf-8")
).hexdigest()[:8]

numeric_cols = [c for c in cleaned_df.select_dtypes(include=["number"]).columns if not str(c).endswith(DERIVED_SUFFIXES)]
cat_cols = segment_candidates(cleaned_df, scorecard.pii_column_names)


# ---------------------------------------------------------------------------
# Tab 1: intake, masking & Excel exports
# ---------------------------------------------------------------------------
if view == VIEW_CLEAN:
    st.info(
        "**What to do:** download **Excel (`.xlsx`)** with zero setup. "
        "Keep Cleaned Real restricted for internal/local use, and use **Masked Data (Numbers Preserved)** for public AI chat boxes."
    )
    st.markdown(f"### 📋 Data Health Scorecard: `{selected_table}`")
    h1, h2, h3, h4 = st.columns(4)
    h1.metric("Completeness", f"{scorecard.completeness_pct}%")
    h2.metric("Missing Values", scorecard.missing_values)
    h3.metric("Duplicate Rows", scorecard.duplicate_rows)
    h4.metric("PII / Sensitive Columns", scorecard.pii_risk_columns)

    with st.expander("🔎 Masking Audit Summary (verify what was protected)", expanded=False):
        st.write(
            f"- **Pseudonymized columns (`MASK_XXXXXX`):** "
            f"{', '.join(scorecard.pii_column_names) if scorecard.pii_column_names else 'None detected'}"
        )
        if inline_mask_hits:
            hits_str = ", ".join(f"{k}: {v}" for k, v in sorted(inline_mask_hits.items()))
            st.write(f"- **Inline redactions (`[TAG_MASKED]`):** {hits_str}")
        else:
            st.write("- **Inline redactions (`[TAG_MASKED]`):** None triggered in remaining text cells")
        if noise_pct == 0:
            st.write("- **Numeric values:** Preserved unchanged (`0%` noise) so metric figures stay intact for public AI chat")
        else:
            st.write(f"- **Numeric Laplace noise:** `{noise_pct}%` across {len(numeric_cols)} numeric feature column(s)")

    combined_xlsx = build_excel_bytes({"Cleaned_Real": cleaned_df, "Masked_Safe": sanitized_df})
    if combined_xlsx is not None:
        dl_button(
            "📊 Download Combined Excel Workbook (.xlsx — Cleaned_Real + Masked_Safe tabs)",
            combined_xlsx,
            f"{selected_table}_Workbook_{date.today().isoformat()}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"dl_xlsx_both_{sig}",
        )

    st.markdown(f"### Comparative Review ({len(cleaned_df)} rows, {len(cleaned_df.columns)} cols — structure preserved)")
    comp_l, comp_r = st.columns(2)
    with comp_l:
        st.markdown("#### 🧹 Cleaned & Structured Real Data (keep restricted)")
        real_xlsx = build_excel_bytes({"Cleaned_Real": cleaned_df})
        if real_xlsx is not None:
            dl_button(
                "📥 Download Cleaned Real (.xlsx)",
                real_xlsx,
                f"{selected_table}_Cleaned_Real.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                f"dl_xlsx_real_{sig}",
            )
        show_df(cleaned_df)

    with comp_r:
        masked_hdr_note = "numbers preserved" if noise_pct == 0 else f"{noise_pct}% noise"
        st.markdown(f"#### 🔒 Masked Data — {masked_hdr_note} (safe for public AI chat)")
        masked_xlsx = build_excel_bytes({"Masked_Safe": sanitized_df})
        if masked_xlsx is not None:
            dl_button(
                f"📥 Download Masked Safe (.xlsx — {masked_hdr_note})",
                masked_xlsx,
                f"{selected_table}_Masked_Safe_{noise_pct}pctNoise.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                f"dl_xlsx_fake_{sig}",
            )
        show_df(sanitized_df)

    with st.expander("🤖 Copy-paste prompt for public AI chat boxes (masked data only)", expanded=False):
        ai_brief = build_public_ai_brief(selected_table, sanitized_df, float(noise_pct), scorecard.pii_column_names)
        st.code(ai_brief, language="markdown")

    st.markdown("### Visual Comparative Distributions")
    if numeric_cols:
        num_choice = st.selectbox("Numeric feature to compare:", options=numeric_cols, key=f"dist_num_{sig}")
        v_left, v_right = st.columns(2)
        with v_left:
            st.markdown(f"**Cleaned Real Data:** `{num_choice}`")
            fig_real = px.bar(cleaned_df.reset_index(), x="index", y=num_choice, template="plotly_dark")
            fig_real.update_layout(xaxis_title="Row Index", yaxis_title=num_choice, showlegend=False)
            show_plot(fig_real, key=f"fig_real_{sig}")
        with v_right:
            st.markdown(f"**Masked Data ({noise_pct}% noise):** `{num_choice}`")
            fig_fake = px.bar(sanitized_df.reset_index(), x="index", y=num_choice, template="plotly_dark")
            fig_fake.update_layout(xaxis_title="Row Index", yaxis_title=num_choice, showlegend=False)
            show_plot(fig_fake, key=f"fig_fake_{sig}")
    else:
        st.info("No numeric columns detected in this source for distribution comparison.")

    with st.expander("🛡️ How MAREC protects HR, HIPAA & IP data before public AI review"):
        st.markdown(
            "1. **Mask sensitive & private fields while keeping numbers intact.** PII, HR/payroll fields, HIPAA/medical terms, IP terms, and inline patterns are masked (`MASK_XXXXXX` / `[TAG_MASKED]`) while preserving numbers (`0%` noise by default).\n"
            "2. **Review safely in public AI chat boxes.** Share the masked Excel sheet or brief with public AI tools without exposing personal, HR, HIPAA, or proprietary identifiers.\n"
            "3. **Keep unmasked real data restricted.** Share unmasked files or run scripts only where authorized."
        )
        st.write(f"- **Detected sensitive / PII columns:** {', '.join(scorecard.pii_column_names) if scorecard.pii_column_names else 'None detected'}")
        st.write(f"- **Numeric noise:** {noise_pct}% ({'numbers unchanged' if noise_pct == 0 else 'noise applied'}).")
        st.write(f"- **Unstructured text parsing:** {'Enabled' if parse_text_cols else 'Disabled'}.")
        st.write("- **Human in the loop:** monitor accuracy and drift, with human approval before operational changes.")
        st.caption("General guidance, not legal advice. HR, HIPAA, privacy, and IP rules vary—verify policies with qualified counsel.")


# ---------------------------------------------------------------------------
# Tab 2: Offer 1 validation (PDF report)
# ---------------------------------------------------------------------------
if view == VIEW_VAL:
    st.info("**What to do:** the app auto-detects your actuals and the tool's forecast. Read the verdict (GO, FIX or HOLD), then download the **PDF** report. Try the built-in AI_Tool_Backtest sample first.")
    st.markdown("### Independent AI & Workforce Tool Validation")
    st.caption(
        "Tests a scheduling, forecasting or HR AI tool on your own actuals and work rules, then returns a "
        "go, fix or hold verdict. MAREC sells no software, so the check is independent of any vendor."
    )

    _auto_ok = (
        _guess(numeric_cols, ("actual",)) != "(none)"
        and _guess(numeric_cols, ("forecast", "pred", "tool")) != "(none)"
    )
    _map_box = st.expander("Column matching (auto-detected; change only if wrong)", expanded=not _auto_ok)
    _det = st.expander("Report details and data version (optional)", expanded=False)
    lens = _det.radio(
        "Dataset lens",
        ["Cleaned Real Data (run locally)", "Masked Data (safe for public AI)"],
        horizontal=True,
        key=f"val_lens_{sig}",
    )
    val_df = cleaned_df if lens.startswith("Cleaned") else sanitized_df

    num_opts = ["(none)"] + numeric_cols
    grp_opts = ["(none)"] + cat_cols

    m1, m2, m3 = _map_box.columns(3)
    actual_choice = m1.selectbox("Actuals column", num_opts, index=num_opts.index(_guess(numeric_cols, ("actual",))), key=f"v_act_{sig}")
    pred_choice = m2.selectbox("Tool forecast / output column", num_opts, index=num_opts.index(_guess(numeric_cols, ("forecast", "pred", "tool"))), key=f"v_pred_{sig}")
    group_choice = m3.selectbox("Group column (fairness)", grp_opts, index=grp_opts.index(_guess(cat_cols, ("department", "dept", "segment", "group", "shift"))), key=f"v_grp_{sig}")
    m4, m5 = _map_box.columns(2)
    sched_choice = m4.selectbox("Scheduled hours column (optional)", num_opts, index=num_opts.index(_guess(numeric_cols, ("sched",))), key=f"v_sch_{sig}")
    ot_choice = m5.selectbox("Overtime hours column (optional)", num_opts, index=num_opts.index(_guess(numeric_cols, ("overtime", "ot_"))), key=f"v_ot_{sig}")

    with st.expander("Acceptance thresholds (set on the scoping call)", expanded=False):
        t1, t2, t3 = st.columns(3)
        wape_max = t1.slider("Max WAPE (%)", 1, 50, 15, key=f"t_wape_{sig}")
        bias_max = t2.slider("Max absolute bias (%)", 1, 25, 5, key=f"t_bias_{sig}")
        fairness_max = t3.slider("Max worst/best group error ratio (x)", 1.0, 4.0, 1.5, 0.1, key=f"t_fair_{sig}")
        t4, t5 = st.columns(2)
        rule_cap = t4.slider("Overtime cap (% of scheduled hours)", 1, 50, 10, key=f"t_cap_{sig}")
        rule_max = t5.slider("Max share of rows over the cap (%)", 0, 50, 5, key=f"t_rule_{sig}")

    r1, r2 = _det.columns(2)
    tool_name = r1.text_input("Tool being validated", value="Scheduling / forecasting tool", key=f"v_tool_{sig}")
    reviewer = r2.text_input("Named reviewer (human approval)", value="To be assigned", key=f"v_rev_{sig}")

    if actual_choice == "(none)" or pred_choice == "(none)" or actual_choice == pred_choice:
        st.info("Select two different numeric columns: the actuals and the tool's forecast. The built-in AI_Tool_Backtest tab is pre-mapped.")
    else:
        res = run_tool_validation(
            val_df,
            actual_col=actual_choice,
            pred_col=pred_choice,
            group_col=None if group_choice == "(none)" else group_choice,
            sched_col=None if sched_choice == "(none)" else sched_choice,
            ot_col=None if ot_choice == "(none)" else ot_choice,
            wape_max=float(wape_max),
            bias_max=float(bias_max),
            fairness_max=float(fairness_max),
            rule_cap_pct=float(rule_cap),
            rule_max_pct=float(rule_max),
        )
        if res is None:
            st.warning("No usable numeric rows after cleaning. Check the selected columns.")
        else:
            msg = {
                "GO": "✅ GO: the tool passed every check. You can rely on it, with the monitoring plan in the report.",
                "FIX": "🟡 FIX: the tool is close but failed one or two checks. Ask the vendor to fix them, then re-run this check.",
                "HOLD": "🔴 HOLD: do not rely on the tool yet. Several checks failed or accuracy is far off.",
            }[res.verdict]
            if res.verdict == "GO":
                st.success(msg)
            elif res.verdict == "FIX":
                st.warning(msg)
            else:
                st.error(msg)

            k1, k2, k3, k4 = st.columns(4)
            k1.metric("WAPE", f"{res.wape}%")
            k2.metric("Bias", f"{res.bias_pct:+.1f}%")
            k3.metric("Fairness ratio", f"{res.fairness_ratio}x" if res.fairness_ratio is not None else "n/a")
            k4.metric("Rows over OT cap", f"{res.rule_violation_pct}%" if res.rule_violation_pct is not None else "n/a")

            show_df(pd.DataFrame(res.checks))

            if not res.group_df.empty:
                st.markdown("#### Group-level error (fairness review)")
                gcol = str(group_choice)
                g_left, g_right = st.columns([1, 1])
                with g_left:
                    show_df(res.group_df)
                with g_right:
                    melt = res.group_df.melt(id_vars=gcol, value_vars=["WAPE %", "Bias %"], var_name="Metric", value_name="Value")
                    fig_g = px.bar(melt, x=gcol, y="Value", color="Metric", barmode="group", template="plotly_dark")
                    show_plot(fig_g, key=f"fig_val_{sig}")

            val_pdf = generate_validation_pdf_bytes(res, tool_name, selected_table, reviewer, lens)
            if val_pdf is not None:
                dl_button(
                    "📄 Download Validation Report (.pdf)",
                    val_pdf,
                    f"marec_tool_validation_{selected_table}.pdf",
                    "application/pdf",
                    f"dl_val_pdf_{sig}",
                )
            else:
                st.warning("Install `fpdf2` (`pip install fpdf2`) to enable PDF report download.")

            st.caption(
                "Method: backtest compares the tool's forecast with historical actuals; the rule check compares overtime "
                "with scheduled hours; the fairness review compares error across groups. Verdict: no failures = GO; "
                "one or two failures with WAPE within 2x of the limit = FIX; otherwise HOLD. A person approves before any output is used."
            )


# ---------------------------------------------------------------------------
# Tab 3: Offer 2 diagnostic — 5 Phases × 4 Analytics Steps × Power BI/Python/R/Tableau
# ---------------------------------------------------------------------------
if view == VIEW_DIAG:
    st.info("**What to do:** review the 5 engagement phases paired with the 4 data analytics steps (**Descriptive, Diagnostic, Predictive, Prescriptive**) and **Power BI, Python, R Programming, Tableau**, then download the **PDF** report.")
    st.markdown("### 30-Day People Analytics & Strategy Diagnostic (5 Phases × 4 Analytics Steps)")
    st.caption("HR analytics measures what is happening, people analytics explains why, and management consulting turns both into a decision across Descriptive, Diagnostic, Predictive, and Prescriptive steps using Power BI, Python, R Programming, and Tableau.")

    _cust = st.expander("Customize the diagnostic (optional)", expanded=False)
    m_col1, m_col2, m_col3 = _cust.columns(3)
    c_ds_choice = m_col1.selectbox("Active Dataset Lens:", ["Masked Data (Numbers Preserved)", "Cleaned Real Data"], key=f"c_ds_{sig}")
    active_metric = m_col2.selectbox("Primary KPI Metric (Define Once):", options=numeric_cols if numeric_cols else [None], key=f"m_kpi_{sig}")
    active_segment = m_col3.selectbox("Workforce / Business Segment:", options=cat_cols if cat_cols else [None], key=f"m_seg_{sig}")

    active_ins_df = sanitized_df if c_ds_choice.startswith("Masked") else cleaned_df

    f_col1, f_col2 = _cust.columns([1, 2])
    decision_owner = f_col1.text_input("Decision Owner (Phase 1)", value="Operations & People Leadership", key=f"own_{sig}")
    hypothesis_input = f_col2.text_input(
        "Testable Hypothesis (Phase 1)",
        value=f"Differences in {active_metric or 'performance'} across {active_segment or 'segments'} reflect operational bottlenecks rather than random noise.",
        key=f"hyp_{sig}",
    )

    r_col1, r_col2, r_col3, r_col4 = _cust.columns(4)
    r_reach = r_col1.number_input("Phase 4 RICE Reach", min_value=1, value=max(len(active_ins_df), 10), key=f"r_reach_{sig}")
    r_impact = r_col2.selectbox("Phase 4 RICE Impact", [0.25, 0.5, 1.0, 2.0, 3.0], index=3, key=f"r_imp_{sig}")
    r_conf = r_col3.slider("Phase 4 RICE Confidence (%)", min_value=10, max_value=100, value=80, step=5, key=f"r_conf_{sig}")
    r_eff = r_col4.number_input("Phase 4 RICE Effort (wks)", min_value=0.25, value=2.0, step=0.25, key=f"r_eff_{sig}")

    exec_pack = build_five_phase_execution_pack(
        df=active_ins_df,
        dataset_label=c_ds_choice,
        table_name=selected_table,
        noise_pct=float(noise_pct),
        num_col=active_metric,
        cat_col=active_segment,
        decision_owner=decision_owner,
        hypothesis_text=hypothesis_input,
        reach=int(r_reach),
        impact=float(r_impact),
        confidence_pct=int(r_conf),
        effort_weeks=float(r_eff),
    )

    s1, s2, s3, s4 = st.columns(4)
    s1.metric("RICE Priority Score", exec_pack["rice_score"])
    s2.metric("Top Segment", exec_pack["top_seg"])
    s3.metric("Segment Spread", f"{exec_pack['spread_ratio']}x")
    s4.metric("Records Evaluated", len(active_ins_df))

    tab_phases, tab_p12, tab_p3, tab_p45 = st.tabs(
        [
            "🧭 5-Phase + 4-Step Blueprint",
            "1–2: Frame & Baseline (Descriptive)",
            "3: Diagnose (Diagnostic · BCG/VRIN/Blue Ocean)",
            "4–5: Decide & Act (Predictive & Prescriptive)",
        ]
    )

    with tab_phases:
        if exec_pack["pdf_bytes"] is not None:
            dl_button(
                "📄 Download Complete 5-Phase + 4-Step Diagnostic Report (.pdf)",
                exec_pack["pdf_bytes"],
                f"marec_5phase_diagnostic_{selected_table}.pdf",
                "application/pdf",
                f"dl_5p_pdf_{sig}",
            )
        else:
            st.warning("Install `fpdf2` (`pip install fpdf2`) to enable PDF report download.")

        st.markdown("#### 5-Phase × 4-Step Analytics Matrix (Power BI, Python, R Programming, Tableau)")
        show_df(exec_pack["blueprint_df"])
        for p in ENGAGEMENT_PHASES:
            if selected_ladder_sections and not any(step.lower() in p["analytics"].lower() for step in selected_ladder_sections):
                continue
            if selected_stack_sections and not any(tool.lower() in p["tools"].lower() for tool in selected_stack_sections):
                continue
            tool_breakdown = " · ".join(
                f"<strong>{t}:</strong> {p['tool_playbooks'][t]}"
                for t in CORE_STACK_TOOLS
                if not selected_stack_sections or t in selected_stack_sections
            )
            st.markdown(
                html_block(
                    f"""
<div class="phase-card">
<div class="phase-title"><span class="phase-badge">{p['phase_num']}</span>{p['title']}</div>
<div class="track-line"><span class="track-label">4 Analytics Steps</span>{p['analytics']}</div>
<div class="track-line"><span class="track-label">HR Analytics</span>{p['hr_analytics']}</div>
<div class="track-line"><span class="track-label">People Analytics</span>{p['people_analytics']}</div>
<div class="track-line"><span class="track-label">Consulting</span>{p['consulting']}</div>
<div class="track-tools">Stack (Power BI · Python · R Programming · Tableau): {p['tools']}</div>
<div class="track-line" style="margin-top:0.35rem;">{tool_breakdown}</div>
</div>
"""
                ),
                unsafe_allow_html=True,
            )

    with tab_p12:
        st.markdown("#### Phase 1: Frame the Decision (Descriptive + Diagnostic Framing)")
        show_df(exec_pack["phase_1_df"])
        st.markdown("#### Phase 2: Baseline & Environment (Descriptive — PESTEL, SWOT & Porter's Five Forces)")
        show_df(exec_pack["phase_2_df"])

    with tab_p3:
        st.markdown("#### Phase 3: Diagnose (Diagnostic — Benchmarks, Hypothesis Testing, VRIN & Blue Ocean)")
        show_df(exec_pack["phase_3_df"])
        st.markdown("#### BCG Matrix Positioning")
        if not exec_pack["bcg_df"].empty:
            show_df(exec_pack["bcg_df"])
        else:
            st.caption("Select both a segment and numeric KPI above to populate the BCG Matrix.")

    with tab_p45:
        p_m1, p_m2, p_m3 = st.columns(3)
        p_m1.metric("Phase 4 RICE Score", exec_pack["rice_score"])
        p_m2.metric("Leading Segment", exec_pack["top_seg"])
        p_m3.metric("High-to-Low Spread", f"{exec_pack['spread_ratio']}x")
        st.markdown("#### Phase 4: Decide (Predictive + Prescriptive — Cost/Benefit, Fairness Check & RICE Plan)")
        show_df(exec_pack["phase_4_df"])
        st.markdown("#### Phase 5: Act & Monitor (Prescriptive — Scorecard, Accuracy/Drift & Human Approval)")
        show_df(exec_pack["phase_5_df"])


# ---------------------------------------------------------------------------
# Tab 4: generative AI safety + vendor checklist (PDF download)
# ---------------------------------------------------------------------------
if view == VIEW_SAFETY:
    st.info("**What to do:** tick each item you have confirmed with the vendor, add notes, and download the **PDF** checklist.")
    st.markdown("### Use generative AI safely")
    st.caption("In HR, HIPAA, and IP-sensitive work, AI touches protected records and decisions about people, so masking and governance come first.")

    s_left, s_right = st.columns(2)
    safeguard_checks: List[Tuple[str, bool]] = []
    with s_left:
        st.markdown("#### Safeguards in every engagement")
        for i, (title, desc) in enumerate(SAFEGUARDS):
            ok = st.checkbox(f"**{title}.** {desc}", key=f"sg_{i}")
            safeguard_checks.append((f"{title}. {desc}", ok))

    vendor_checks: List[Tuple[str, bool]] = []
    with s_right:
        st.markdown("#### Questions to ask any AI vendor")
        for i, q in enumerate(VENDOR_QUESTIONS):
            ok = st.checkbox(f"**{i + 1}.** {q}", key=f"vq_{i}")
            vendor_checks.append((q, ok))

    vendor_name = st.text_input("Vendor / tool being reviewed", value="", key="vendor_name")
    vendor_notes = st.text_area("Vendor answers and evidence (kept only in this session)", value="", key="vendor_notes", height=110)

    total = len(safeguard_checks) + len(vendor_checks)
    done = sum(1 for _, ok in safeguard_checks + vendor_checks if ok)
    st.progress(done / total if total else 0.0, text=f"Readiness checklist: {done} of {total} items confirmed")

    checklist_pdf = generate_safety_checklist_pdf_bytes(vendor_name, safeguard_checks, vendor_checks, vendor_notes)
    if checklist_pdf is not None:
        dl_button(
            "📄 Download AI Readiness & Vendor Checklist (.pdf)",
            checklist_pdf,
            "marec_ai_vendor_checklist.pdf",
            "application/pdf",
            "dl_checklist_pdf",
        )
    else:
        st.warning("Install `fpdf2` (`pip install fpdf2`) to enable PDF checklist download.")


# ---------------------------------------------------------------------------
# Tab 5: Scope of Engagement & Proposal (5 Phases × 4 Steps + Power BI/Python/R/Tableau + WBS & Gantt)
# ---------------------------------------------------------------------------
if view == VIEW_SCOPE:
    st.info("**What to do:** fill in the client, objective, and fee, select the **Power BI, Python, R Programming, and Tableau** sections and **5 Phases × 4 Analytics Steps** methods/KPIs/charts/matrices, review the WBS and Gantt chart, then download the **Scope of Engagement & Proposal PDF**.")
    st.markdown("### Scope of Engagement & Client Proposal")

    st.markdown("#### A. Client & Engagement Details")
    sc1, sc2, sc3 = st.columns(3)
    client_org = sc1.text_input("Client / organization", key="sc_org")
    client_contact = sc2.text_input("Client signer name", key="sc_contact")
    client_title = sc3.text_input("Client signer title", key="sc_title")
    sc4, sc5, sc6 = st.columns(3)
    client_type = sc4.selectbox("Organization type", ORG_TYPES, key="sc_type")
    kickoff_date = sc5.date_input("Project start date", value=date.today() + timedelta(days=14), key="sc_start_date")
    valid_days = sc6.number_input("Proposal valid for (days)", 7, 90, 30, key="sc_valid")

    offer_choice = st.selectbox("Offer", [str(o["name"]) for o in OFFERS], key="sc_offer")
    offer = next(o for o in OFFERS if o["name"] == offer_choice)
    position = [str(o["name"]) for o in OFFERS].index(offer_choice)

    st.markdown(
        f"**Offer summary:** {offer['desc']}  \n"
        f"**Primary deliverable:** `{offer['deliverable']}` · **Success measure:** `{offer['success']}`"
    )

    sc7, sc8 = st.columns(2)
    decision_text = sc7.text_input("Decision this scope supports", key="sc_decision", placeholder="e.g. Go live with automated banquet scheduling?")
    tool_text = sc8.text_input("Tool or system in scope (if any)", key="sc_tool")
    data_choice = st.multiselect("Data sources the client will provide", DATA_SOURCES, default=["HRIS", "Payroll", "Timekeeping"], key="sc_data")
    exclusions_note = st.text_input("Custom scope exclusions or assumptions (optional)", key="sc_excl", placeholder="e.g. Multi-property rollout beyond Las Vegas is Phase 2")

    st.markdown("#### B. Platform & Analytics Step Sections (Power BI · Python · R Programming · Tableau × 5 Phases & 4 Analytics Steps)")
    _safe_default_stack = [t for t in (selected_stack_sections or CORE_STACK_TOOLS) if t in CORE_STACK_TOOLS] or list(CORE_STACK_TOOLS)
    _safe_default_ladder = [s for s in (selected_ladder_sections or list(LADDER_STEPS)) if s in LADDER_STEPS] or list(LADDER_STEPS)
    _stack_key = f"sc_stack_sec_{position}"
    _ladder_key = f"sc_ladder_sec_{position}"
    if _stack_key not in st.session_state:
        st.session_state[_stack_key] = _safe_default_stack
    else:
        st.session_state[_stack_key] = [t for t in st.session_state[_stack_key] if t in CORE_STACK_TOOLS]
    if _ladder_key not in st.session_state:
        st.session_state[_ladder_key] = _safe_default_ladder
    else:
        st.session_state[_ladder_key] = [s for s in st.session_state[_ladder_key] if s in LADDER_STEPS]

    sec_c1, sec_c2 = st.columns(2)
    proposal_stack_sections = sec_c1.multiselect(
        "Platform sections to include in scope & proposal:",
        options=CORE_STACK_TOOLS,
        key=_stack_key,
    )
    proposal_ladder_sections = sec_c2.multiselect(
        "4 Analytics steps to emphasize across the 5 phases:",
        options=list(LADDER_STEPS),
        key=_ladder_key,
    )

    st.markdown("#### C. HR Analytics & People Analytics Selections: KPIs, Methods, Charts, Graphs & Matrices")
    st.caption(
        "⭐ = recommended for this offer (pre-selected). Choose any HR & People Analytics items—including "
        "Normal Distribution / Z-score modeling, Monte Carlo simulation, KPIs, charts/graphs, and matrices—"
        "filtered by your selected Power BI, Python, R Programming, and Tableau sections."
    )

    m_act1, m_act2, m_act3 = st.columns(3)
    with m_act1:
        if st.button("⭐ Apply recommended for offer", key="mth_apply_rec"):
            for idx, (_, _, _, _, _, rec_offers) in enumerate(ANALYTICS_METHOD_CATALOG):
                st.session_state[f"mth_{position}_{idx}"] = position in rec_offers
            st.rerun()
    with m_act2:
        if st.button("☑️ Select all methods & outputs", key="mth_select_all"):
            for idx in range(len(ANALYTICS_METHOD_CATALOG)):
                st.session_state[f"mth_{position}_{idx}"] = True
            st.rerun()
    with m_act3:
        if st.button("⬜ Clear all selections", key="mth_clear_all"):
            for idx in range(len(ANALYTICS_METHOD_CATALOG)):
                st.session_state[f"mth_{position}_{idx}"] = False
            st.rerun()

    selected_methods: List[str] = []
    categories = ["HR & Workforce KPIs", "People Analytics & Statistics", "Charts & Graphs", "Matrices & Strategy Frameworks"]
    cat_cols_ui = st.columns(2)
    for c_idx, cat_name in enumerate(categories):
        with cat_cols_ui[c_idx % 2]:
            with st.expander(f"📌 {cat_name}", expanded=True):
                for idx, (m_cat, m_name, m_desc, m_steps, m_tools, rec_offers) in enumerate(ANALYTICS_METHOD_CATALOG):
                    if m_cat != cat_name:
                        continue
                    if proposal_stack_sections and not any(t in proposal_stack_sections for t in m_tools):
                        continue
                    if proposal_ladder_sections and not any(s in proposal_ladder_sections for s in m_steps):
                        continue
                    m_key = f"mth_{position}_{idx}"
                    st.session_state.setdefault(m_key, position in rec_offers)
                    star = "⭐ " if position in rec_offers else ""
                    meta_tag = f"{'/'.join(m_steps)} · {', '.join(m_tools)}"
                    if st.checkbox(f"{star}**{m_name}** — _{m_desc}_ `[{meta_tag}]`", key=m_key):
                        selected_methods.append(m_name)

    custom_methods_raw = st.text_input(
        "Custom KPIs, statistical methods, charts or matrices to include (comma-separated, optional)",
        value="",
        placeholder="e.g. Normal Q-Q Plot, Monte Carlo 10,000-run Labor Cost Simulation, Shift Fairness Matrix",
        key=f"mth_custom_{position}",
    )
    if custom_methods_raw.strip():
        for extra_m in [x.strip() for x in custom_methods_raw.split(",") if x.strip()]:
            if extra_m not in selected_methods:
                selected_methods.append(extra_m)

    if selected_methods:
        st.markdown(
            f"**Selected for scope & proposal ({len(selected_methods)}):** " + " · ".join(f"`{m}`" for m in selected_methods)
        )
    else:
        st.info("No analytics methods, KPIs, charts, or matrices ticked yet—use the buttons above or tick items in any category.")

    _live_ladder_df = build_ladder_tool_breakdown(
        selected_methods=selected_methods,
        selected_items={},
        active_tools=proposal_stack_sections,
        active_steps=proposal_ladder_sections,
    )
    if not _live_ladder_df.empty:
        st.markdown("##### Live Analytics Ladder Update (Descriptive · Diagnostic · Predictive · Prescriptive)")
        show_df(_live_ladder_df)

    _live_ladder_df = build_ladder_tool_breakdown(
        selected_methods=selected_methods,
        selected_items={},
        active_tools=proposal_stack_sections,
        active_steps=proposal_ladder_sections,
    )
    if not _live_ladder_df.empty:
        st.markdown("##### Live Analytics Ladder Update (Descriptive · Diagnostic · Predictive · Prescriptive)")
        show_df(_live_ladder_df)

    st.markdown("#### D. Investment, Value Case & Terms")
    f1, f2, f3 = st.columns(3)
    fee_amount = f1.number_input("Professional fee (USD)", min_value=0, value=0, step=500, key="sc_fee")
    payment_terms = f2.text_input("Payment terms", value="50% on signature, 50% on delivery of the final readout. Invoices due in 15 days.", key="sc_pay")
    notice_days = f3.number_input("Termination notice (days)", 0, 60, 14, key="sc_notice")
    fee_note = st.text_input("Fee note (optional)", key="sc_fee_note", placeholder="e.g. Travel billed at cost with prior approval")

    with st.expander("💰 Value case: what overtime or labor reduction could be worth (optional)"):
        v1, v2 = st.columns(2)
        ot_spend = v1.number_input("Client's annual overtime or target labor spend (USD)", min_value=0, value=0, step=10000, key="sc_ot")
        ot_cut = v2.slider("Target reduction (%)", 1, 30, 8, key="sc_otcut")
        value_note = ""
        if ot_spend:
            saving = ot_spend * ot_cut / 100
            value_note = f"Reducing ${ot_spend:,.0f} of annual spend by {ot_cut}% is worth about ${saving:,.0f} a year. A planning estimate, not a guarantee."
            m1, m2 = st.columns(2)
            m1.metric("Estimated annual value", f"${saving:,.0f}")
            if fee_amount:
                m2.metric("Value ÷ fee", f"{saving / fee_amount:.1f}x")

    st.markdown("#### E. 5-Phase Scope Checklist: Tick Work Included in the Proposal")
    st.caption("⭐ = recommended for this offer (already ticked). Only ticked and added items appear in the proposal.")
    if st.button("↺ Reset to recommended", key="reset_checklist"):
        for num, options in PHASE_CHECKLIST.items():
            for i, (_, _, rec) in enumerate(options):
                st.session_state[f"chk_{position}_{num}_{i}"] = position in rec

    selected: Dict[str, List[str]] = {}
    for phase in ENGAGEMENT_PHASES:
        num = phase["phase_num"]
        selected[num] = []
        with st.expander(f"Phase {num}: {phase['title']} · _{phase['analytics']}_", expanded=True):
            for i, (track, label, rec) in enumerate(PHASE_CHECKLIST[num]):
                key = f"chk_{position}_{num}_{i}"
                st.session_state.setdefault(key, position in rec)
                star = "⭐ " if position in rec else ""
                tag = f" · {ITEM_STEP[label]}" if label in ITEM_STEP else ""
                if st.checkbox(f"{star}{label}  ·  _{track}{tag}_", key=key):
                    selected[num].append(label)

    with st.expander("🤖 AI scope suggestions (optional)"):
        st.markdown("**1.** Copy this prompt into your AI chat. It leaves out the client's name, but check the decision and tool text first.")
        st.code(
            build_ai_prompt(offer, client_type, decision_text, tool_text, data_choice, selected, selected_methods, proposal_stack_sections),
            language="text",
        )
        st.markdown("**2.** Paste the suggestions you want to keep below, one per line, starting with the phase number.")
        added_text = st.text_area("Items to add", key=f"cust_{position}", placeholder="2: Review shift-bid and seniority rules")
    added, skipped = parse_added_items(added_text)
    for num, extra in added.items():
        selected[num] += extra
    if skipped:
        st.warning("Not added (start each line with a phase number 1-5): " + "; ".join(skipped))

    total_items = sum(len(v) for v in selected.values())
    limit = 12 if position == 0 else 16
    empty = [n for n, v in selected.items() if not v]
    m_sum1, m_sum2 = st.columns(2)
    m_sum1.metric("Work items in this proposal", total_items)
    m_sum2.metric("Selected analytics methods / outputs", len(selected_methods))
    if total_items > limit:
        st.warning(f"That is a lot to commit to for this offer. Consider keeping it to {limit} or fewer.")
    covered = steps_for([x for v in selected.values() for x in v], selected_methods)
    st.markdown("**4 Analytics steps covered:** " + " · ".join(f"{'✅' if x in covered else '⬜'} {x}" for x in LADDER_STEPS))
    heavy = "Predictive" in covered or "Optimize schedules and resources" in selected["4"]
    if heavy and position != 2:
        st.warning("Forecasting and optimization need enough clean history and usually more time. Check the schedule and fee.")
    if empty:
        st.warning(f"Phase {', '.join(empty)} has nothing ticked.")
    tools_choice = st.multiselect(
        "Platform & analytics tools to name in the proposal (optional)",
        PROPOSAL_TOOLS,
        default=proposal_stack_sections or CORE_STACK_TOOLS,
        key="sc_tools",
    )

    wbs_df, gantt_df = build_marec_wbs_and_schedule(
        offer, decision_text, tool_text, data_choice, kickoff_date, selected, selected_methods
    )
    wbs_png = build_wbs_png(offer_choice, wbs_df)
    gantt_png = build_gantt_png(gantt_df)

    st.markdown("#### F. Work Breakdown Structure (WBS) & Gantt Schedule")
    st.image(wbs_png)
    st.image(gantt_png)
    with st.expander("WBS and schedule tables"):
        show_df(wbs_df)
        show_df(gantt_df[["Task", "Practice", "Start Date", "Target End", "Duration (Days)"]])

    st.markdown("#### G. Sign & Download Scope of Engagement & Proposal")
    try:
        passcode = str(st.secrets.get("SIGNER_PASSCODE", ""))
    except Exception:
        passcode = ""
    apply_signature = st.checkbox("Apply my signature (Mark Anthony Recio)", value=False, key="sc_sign")
    unlocked = True
    if apply_signature and passcode:
        unlocked = st.text_input("Signer passcode", type="password", key="sc_pass") == passcode

    missing = [label for label, ok in (("client name", bool(client_org.strip())), ("fee", fee_amount > 0), ("work items for every phase", not empty)) if not ok]
    signature_png = None
    if apply_signature:
        if missing:
            st.warning(f"Add the {' and '.join(missing)} before signing. The PDF stays an unsigned draft until then.")
        elif not unlocked:
            st.warning("Enter the signer passcode to apply the signature.")
        else:
            signature_png = load_signature_png()
            if signature_png is None:
                st.error("Signature image could not be loaded. Check assets/signature.png.")

    fee_text = f"${fee_amount:,.0f} USD, fixed fee" if fee_amount else "To be confirmed"
    if fee_note:
        fee_text += f". {fee_note}"
    pdf_bytes = generate_proposal_pdf_bytes(
        offer=offer,
        client={"org": client_org.strip(), "contact": client_contact, "title": client_title, "type": client_type},
        decision_text=decision_text,
        tool_text=tool_text,
        data_choice=data_choice,
        fee_text=fee_text,
        value_note=value_note,
        terms=default_terms(payment_terms, int(notice_days)),
        valid_until=date.today() + timedelta(days=int(valid_days)),
        wbs_df=wbs_df,
        gantt_df=gantt_df,
        wbs_png=wbs_png,
        gantt_png=gantt_png,
        signature_png=signature_png,
        tools=tools_choice,
        selected_methods=selected_methods,
        exclusions_note=exclusions_note,
    )

    slug = re.sub(r"[^A-Za-z0-9]+", "_", client_org).strip("_") or "Client"
    d1, d2, d3 = st.columns(3)
    with d1:
        if pdf_bytes is not None:
            state = "Signed" if signature_png else "Draft"
            dl_button(f"📄 Download {state} Scope & Proposal (.pdf)", pdf_bytes, f"MAREC_Scope_Proposal_{slug}_{state}.pdf", "application/pdf", "dl_scope_pdf")
        else:
            st.warning("Install `fpdf2` to enable PDF proposals.")
    with d2:
        dl_button("🖼️ Download WBS image (.png)", wbs_png, f"MAREC_WBS_{slug}.png", "image/png", "dl_wbs_png")
    with d3:
        dl_button("🖼️ Download Gantt image (.png)", gantt_png, f"MAREC_Gantt_{slug}.png", "image/png", "dl_gantt_png")


# ---------------------------------------------------------------------------
# Internal 5-phase consultant checklist (not part of the client proposal)
# ---------------------------------------------------------------------------
CONSULTANT_CHECKLIST: List[Dict[str, object]] = [
    {
        "items": ["Decision to be made, in one sentence", "Decision owner and approver named",
                  "2-3 success measures with one definition each", "Hypotheses written so data can disprove them",
                  "Out-of-scope items agreed"],
        "tip": "Settle the decision before asking for data. If no one owns the decision, pause here.",
        "prompt": "Turn this decision into a one-page charter: decision statement, 2-3 success measures with definitions, "
                  "3 testable hypotheses, out-of-scope items and the questions I should ask the decision owner.",
    },
    {
        "items": ["Data exports received", "Missing values, duplicates and date gaps checked",
                  "Sensitive fields masked", "Descriptive: KPI views built from reconciled data", "Baseline recorded for each success measure",
                  "Segments chosen (department, shift, tenure)", "External factors noted (events, season, labor market, union rules)"],
        "tip": "Use SWOT by default. Add PESTEL or Five Forces only if outside forces affect the decision.",
        "prompt": "List the data checks and workforce segments I should use to set a baseline, then draft a short SWOT "
                  "with the evidence I would need to support each point.",
    },
    {
        "items": ["Measures trended against the baseline", "Segments compared", "Each hypothesis tested", "Diagnostic: drivers and root causes written down",
                  "Sample sizes large enough to trust", "Root cause confirmed with an operator, not data alone"],
        "tip": "Lead with trends and segment gaps. Use VRIN, BCG or Blue Ocean only for a strategy question.",
        "prompt": "For each hypothesis, recommend a suitable statistical test, the minimum data it needs, "
                  "other explanations to rule out and how to say the result in plain language.",
    },
    {
        "items": ["Predictive (if in scope): forecast tested on unseen data", "At least 2 options plus 'do nothing'", "Cost, benefit and risk for each option",
                  "Fairness check across groups", "Options ranked with RICE", "Owner and approval gate for the chosen option"],
        "tip": "Show assumptions beside every dollar figure and give a low, expected and high case.",
        "prompt": "Build a table comparing the options, including doing nothing, on cost, benefit, risk, fairness and RICE score. "
                  "Mark every assumption and tell me which one changes the ranking most.",
    },
    {
        "items": ["Scorecard or dashboard delivered", "Actions have owners and due dates",
                  "Change and communication plan agreed", "Drift or accuracy re-check date set",
                  "Results compared with the baseline", "Next engagement or review discussed"],
        "tip": "Hand over one page leaders will actually read, and book the review date before you leave.",
        "prompt": "Draft a 30-60-90 day action plan with owners, a change communication outline, "
                  "a scorecard of no more than 6 measures and rules for when to revisit the decision.",
    },
]


def build_phase_prompt(phase: Dict[str, str], extra: Dict[str, object], decision: str, open_items: List[str]) -> str:
    lines = [
        "Act as a hospitality management consultant and people analytics advisor.",
        f"Phase {phase['phase_num']} of 5: {phase['title']}.",
        f"Analytics steps: {phase['analytics']}",
        f"Stack: Power BI, Python, R Programming, Tableau.",
        f"Decision: {decision.strip() or '[describe the decision, with no client or employee names]'}",
        f"Task: {extra['prompt']}",
    ]
    if open_items:
        lines.append("Still open on my checklist: " + "; ".join(open_items) + ".")
    lines.append("Do not invent data. Say what is missing, state your assumptions and keep it concise.")
    return "\n".join(lines)


if view == VIEW_CHECK:
    st.info("**For you, not the client:** tick items as you go, then copy a prompt into your AI chat box. "
            "Never paste client names or unmasked data.")
    st.markdown("### 5-Phase Consultant Checklist (with 4 Analytics Steps & Power BI · Python · R · Tableau)")
    done = st.session_state.setdefault("ck_done", {})
    decision = st.text_input("Decision being worked on (no names)", value=st.session_state.get("ck_decision", ""),
                             placeholder="e.g. Go live with automated banquet scheduling?")
    st.session_state["ck_decision"] = decision
    progress_slot = st.empty()
    rows = []
    tabs = st.tabs([f"{p['phase_num']}. {p['title']}" for p in ENGAGEMENT_PHASES])
    for tab, phase, extra in zip(tabs, ENGAGEMENT_PHASES, CONSULTANT_CHECKLIST):
        with tab:
            st.caption(f"Analytics steps: {phase['analytics']} | Tools: {phase['tools']}")
            open_items = []
            for i, item in enumerate(extra["items"]):
                key = f"ck_{phase['phase_num']}_{i}"
                if key not in st.session_state:
                    st.session_state[key] = done.get(key, False)
                done[key] = st.checkbox(item, key=key)
                if not done[key]:
                    open_items.append(item)
                rows.append({"Phase": f"{phase['phase_num']}. {phase['title']}", "Item": item,
                             "Done": "Yes" if done[key] else "No"})
            st.markdown(f"**Recommendation:** {extra['tip']}")
            st.markdown("**AI chat prompt** (use the copy icon)")
            st.code(build_phase_prompt(phase, extra, decision, open_items), language=None, wrap_lines=True)
    completed = sum(r["Done"] == "Yes" for r in rows)
    progress_slot.progress(completed / len(rows), text=f"{completed} of {len(rows)} items done")
    checklist_xlsx = build_excel_bytes({"Phase_Checklist": pd.DataFrame(rows)})
    if checklist_xlsx is not None:
        dl_button("📊 Save checklist progress (.xlsx)", checklist_xlsx, "MAREC_5_Phase_Checklist.xlsx",
                  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "dl_checklist")
    st.caption("Ticks last only for this browser session. Save the file to keep a record. Check AI output before using it.")


# ---------------------------------------------------------------------------
# Tab 6: developer studio
# ---------------------------------------------------------------------------
if view == VIEW_DEV:
    st.info("**Optional:** only needed if you are handing code to a developer.")
    st.markdown("### Developer Integration Studio (Power BI · Python · R Programming · Tableau)")
    dev_tab1, dev_tab2, dev_tab3, dev_tab4, dev_tab5, dev_tab6 = st.tabs(
        ["📄 Schema Brief", "📈 Power BI", "🐍 Python", "📊 R Programming", "📉 Tableau", "🐘 PostgreSQL DDL"]
    )
    artifacts = generate_dev_artifacts(
        table_name=selected_table,
        sql_prefix=sql_prefix,
        noise_pct=float(noise_pct),
        num_col=numeric_cols[0] if numeric_cols else None,
        cat_col=cat_cols[0] if cat_cols else None,
        columns=list(cleaned_df.columns),
    )
    with dev_tab1:
        st.code(artifacts["Schema Brief"], language="text")
    with dev_tab2:
        st.code(artifacts["Power BI"], language="dax")
    with dev_tab3:
        st.code(artifacts["Python"], language="python")
    with dev_tab4:
        st.code(artifacts["R Programming"], language="r")
    with dev_tab5:
        st.code(artifacts["Tableau"], language="text")
    with dev_tab6:
        st.code(artifacts["PostgreSQL DDL"], language="sql")


st.markdown(
    f'<div class="marec-footer">Marec Insights Studio · {TAGLINE} · Power BI · Python · R Programming · Tableau · Las Vegas, NV · '
    f'Founded by {FOUNDER_NAME} · {CONTACT_EMAIL} · {CONTACT_PHONE} · '
    f'<a href="{SITE_URL}" style="color:#67E8F9;">marec.site</a></div>',
    unsafe_allow_html=True,
)

    if "_live_ladder_df" in locals() and _live_ladder_df is not None:
        st.download_button(
            "Download Printable Proposal (HTML / Print)",
            data=build_printable_proposal_html(
                client_org=locals().get("client_org", ""),
                offer_name=locals().get("offer_name", ""),
                decision_text=locals().get("decision_text", ""),
                tools_list=locals().get("proposal_stack_sections", ["Power BI", "Python", "R Programming", "Tableau"]),
                steps_list=locals().get("proposal_ladder_sections", ["Descriptive", "Diagnostic", "Predictive", "Prescriptive"]),
                methods_list=locals().get("selected_methods", []),
                ladder_df=_live_ladder_df,
            ),
            file_name="MAREC_Scope_and_Proposal_Printable.html",
            mime="text/html",
            key="dl_printable_proposal_html",
        )