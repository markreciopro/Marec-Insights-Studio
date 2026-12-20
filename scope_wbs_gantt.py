from __future__ import annotations

import io
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Optional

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
SIG_PATH = APP_DIR / "assets" / "signature.png"
FOUNDER_NAME = "Mark Anthony Recio, MBA"
FOUNDER_ROLE = "Founder & Principal Consultant"
CONTACT_EMAIL = "mark.recio@marec.site"
CONTACT_PHONE = "(702) 695-8470"
SITE_URL = "https://marec.site"


def build_wbs_dataframe(offer_weeks: int, active_sheets: List[str]) -> pd.DataFrame:
    """Builds a 5-phase Work Breakdown Structure scaled to the engagement duration."""
    total_days = max(int(offer_weeks) * 7, 14)
    slices = [
        ("1.0", "1.1 Scope & KPI Alignment", "Descriptive -> Diagnostic", "Power BI · Python", 0.00, 0.15, "Signed charter & KPI dictionary"),
        ("2.0", "2.1 Multi-Tab Cleaning & Masking", "Descriptive", "Python · SQL", 0.15, 0.38, f"Cleaned & masked tabs ({len(active_sheets)} sheets)"),
        ("3.0", "3.1 Root-Cause & Fairness Audit", "Diagnostic", "R Programming · Python", 0.38, 0.62, "Variance bridges, cohorts & k-anonymity check"),
        ("4.0", "4.1 Forecasting & RICE Prioritization", "Predictive & Prescriptive", "Python · R · Tableau", 0.62, 0.85, "Risk bounds & ranked action backlog"),
        ("5.0", "5.1 Rollout, Drift Plan & Readout", "Prescriptive", "Power BI · Tableau", 0.85, 1.00, "Executive scorecard, drift rules & sign-off"),
    ]
    start_dt = date.today()
    rows: List[Dict[str, object]] = []
    for wbs_id, work_pkg, step, tools, s_frac, e_frac, deliverable in slices:
        s_off = int(round(total_days * s_frac))
        e_off = max(s_off + 2, int(round(total_days * e_frac)))
        p_start = start_dt + timedelta(days=s_off)
        p_end = start_dt + timedelta(days=e_off)
        rows.append({
            "WBS": wbs_id,
            "Work Package": work_pkg,
            "Analytics Step": step,
            "Tools": tools,
            "Start": p_start.isoformat(),
            "Finish": p_end.isoformat(),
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
        height=310,
    )
    return fig


def build_gantt_png_bytes(wbs_df: pd.DataFrame) -> Optional[bytes]:
    """Renders a crisp Gantt chart PNG via matplotlib for embedding inside the PDF."""
    try:
        from matplotlib.figure import Figure
        import matplotlib.dates as mdates

        fig = Figure(figsize=(8.2, 2.8), dpi=150)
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
            dur = max(f_num - s_num, 1.0)
            ax.barh(i, dur, left=s_num, height=0.55, color="#0F2347", edgecolor="#22D3EE", linewidth=1.0)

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

        # Banner + Logo
        pdf.set_fill_color(9, 21, 46)
        pdf.rect(0, 0, pdf.w, 32, style="F")
        text_x = pdf.l_margin
        if logo_bytes and Image is not None:
            try:
                tmp_logo = APP_DIR / "_tmp_wbs_logo.png"
                tmp_logo.write_bytes(logo_bytes)
                pdf.image(str(tmp_logo), x=pdf.l_margin, y=6, w=19, h=19)
                text_x = pdf.l_margin + 23.0
                tmp_logo.unlink(missing_ok=True)
            except Exception:
                pass

        pdf.set_xy(text_x, 6.5)
        pdf.set_text_color(34, 211, 238)
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.cell(w - 23, 4, s("MAREC INSIGHTS - SCOPE OF ENGAGEMENT, WBS & CONTRACT"), ln=1)
        pdf.set_xy(text_x, 11.5)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(w - 23, 5.5, s(offer_name[:66]), ln=1)
        pdf.set_xy(text_x, 18)
        pdf.set_text_color(203, 213, 225)
        pdf.set_font("Helvetica", "", 8.2)
        pdf.cell(w - 23, 4.5, s(f"{FOUNDER_NAME} | {CONTACT_EMAIL} | {CONTACT_PHONE} | {SITE_URL}"), ln=1)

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

        # WBS Table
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

        # Gantt Chart Image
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

        # Signature & Authorization Blocks
        if pdf.get_y() > 218:
            pdf.add_page()
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_x(pdf.l_margin)
        pdf.cell(w, 6, s("Execution & Authorization Signatures"), ln=1)

        half_w = (w - 8.0) / 2.0
        y_sig = pdf.get_y() + 2

        # Left: Consultant Signature (Mark Anthony Recio)
        pdf.rect(pdf.l_margin, y_sig, half_w, 34)
        if sig_bytes and Image is not None:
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

        # Right: Client Authorization
        rx = pdf.l_margin + half_w + 8.0
        pdf.rect(rx, y_sig, half_w, 34)
        pdf.set_xy(rx + 3, y_sig + 6)
        pdf.set_font("Helvetica", "B", 8.8)
        pdf.cell(half_w - 6, 4.5, s(f"Client Signatory: {client_signed_name or '______________________'}"), ln=1)
        pdf.set_x(rx + 3)
        pdf.set_font("Helvetica", "", 8.2)
        pdf.cell(half_w - 6, 4.5, s(f"Organization: {client_org or '_______________________'}"), ln=1)
        pdf.set_x(rx + 3)
        pdf.cell(half_w - 6, 4.5, s(f"Title: {client_title or '_____________________________'}  Date: {client_sign_date or '________'}"), ln=1)

        raw = pdf.output()
        return bytes(raw) if isinstance(raw, (bytes, bytearray)) else str(raw).encode("latin-1")
    except Exception:
        return None


def render_scope_wbs_gantt_and_signatures(
    client_org: str,
    client_contact: str,
    offer_name: str,
    offer_weeks: int,
    fee_amount: int,
    payment_terms: str,
    decision_text: str,
    scope_notes: str,
    active_sheets: List[str],
    logo_bytes: Optional[bytes] = None,
) -> None:
    st.markdown("### Work Breakdown Structure (WBS)")
    wbs_df = build_wbs_dataframe(offer_weeks=offer_weeks, active_sheets=active_sheets)
    try:
        st.dataframe(wbs_df, width="stretch", hide_index=True)
    except Exception:
        st.dataframe(wbs_df, use_container_width=True, hide_index=True)

    st.markdown("### Gantt Chart")
    gantt_fig = build_gantt_figure(wbs_df)
    try:
        st.plotly_chart(gantt_fig, width="stretch", key="scope_gantt_chart")
    except Exception:
        st.plotly_chart(gantt_fig, use_container_width=True, key="scope_gantt_chart")

    st.markdown("### Signatures & Contract Authorization")
    sig_col_left, sig_col_right = st.columns(2)

    with sig_col_left:
        st.markdown("**Consultant Signature (MAREC Insights)**")
        consultant_name = st.text_input("Consultant name", value=FOUNDER_NAME, key="sig_consultant_name")
        consultant_date = st.text_input("Consultant date", value=date.today().isoformat(), key="sig_consultant_date")
        sig_bytes: Optional[bytes] = None
        if SIG_PATH.exists():
            try:
                sig_bytes = SIG_PATH.read_bytes()
                st.image(sig_bytes, caption="Saved Signature on File", width=220)
            except Exception:
                sig_bytes = None
        uploaded_sig = st.file_uploader("Upload / override signature PNG (optional)", type=["png", "jpg", "jpeg"], key="sig_upload")
        if uploaded_sig is not None:
            sig_bytes = uploaded_sig.getvalue()
            st.image(sig_bytes, caption="Uploaded Signature Preview", width=220)

    with sig_col_right:
        st.markdown("**Client Authorization Section**")
        client_signer = st.text_input("Client authorized signer", value=client_contact, placeholder="Full name", key="sig_client_name")
        client_title = st.text_input("Client signer title", value="", placeholder="e.g. Chief Operating Officer", key="sig_client_title")
        client_date = st.text_input("Client date signed", value="", placeholder="YYYY-MM-DD", key="sig_client_date")
        client_agree = st.checkbox("Client authorizes Scope of Engagement, WBS, Gantt schedule, and fee terms", key="sig_client_agree")

    pdf_bytes = build_signed_scope_contract_pdf(
        client_org=client_org,
        client_contact=client_contact,
        client_title=client_title,
        client_signed_name=client_signer,
        client_sign_date=client_date,
        consultant_signed_name=consultant_name,
        consultant_sign_date=consultant_date,
        offer_name=offer_name,
        fee_amount=int(fee_amount),
        payment_terms=payment_terms,
        decision_text=decision_text,
        scope_notes=scope_notes,
        wbs_df=wbs_df,
        valid_until=date.today() + timedelta(days=30),
        logo_bytes=logo_bytes,
        sig_bytes=sig_bytes,
    )
    if pdf_bytes:
        try:
            st.download_button(
                "Download Signed Scope, WBS, Gantt & Contract (PDF)",
                data=pdf_bytes,
                file_name=f"MAREC_Signed_Scope_Contract_{date.today().isoformat()}.pdf",
                mime="application/pdf",
                key="dl_signed_scope_pdf",
                width="stretch",
            )
        except Exception:
            st.download_button(
                "Download Signed Scope, WBS, Gantt & Contract (PDF)",
                data=pdf_bytes,
                file_name=f"MAREC_Signed_Scope_Contract_{date.today().isoformat()}.pdf",
                mime="application/pdf",
                key="dl_signed_scope_pdf",
                use_container_width=True,
            )