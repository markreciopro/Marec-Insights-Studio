from io import BytesIO
import html
import pandas as pd
import streamlit as st
from marec_privacy_engine import DEFAULT_PII_COLS, HIGH_RISK_SUPPRESS_COLS, prepare_clean_and_masked_views
from marec_code_export import render_code_exporter

st.set_page_config(page_title="Marec Insights Studio", layout="wide")
st.title("Marec Insights Studio")
st.caption("Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal.")

with st.sidebar:
    st.markdown("**Mark Anthony Recio, MBA**")
    st.caption("mark.recio@marec.site · (702) 695-8470")
    st.divider()
    release_mode = st.radio("Audience mode", ["Public / AI-Chat Safe", "Local Restricted"], index=0)
    salt = st.text_input("Masking salt (local vault)", value="MAREC-LOCAL-SALT-2026", type="password")
    k_threshold = st.slider("k-anonymity threshold", 3, 15, 5)
    add_tenure_band = st.checkbox("Add Tenure_Band", value=True)
    inspect_rows = st.slider("Rows to inspect", 5, 40, 12)

is_public = release_mode.startswith("Public")
uploaded = st.file_uploader("Upload Excel (.xlsx/.xls) or CSV", type=["xlsx", "xls", "csv"])

if uploaded is not None:
    is_csv = uploaded.name.lower().endswith(".csv")
    raw_sheets = {uploaded.name[:31]: pd.read_csv(uploaded)} if is_csv else pd.read_excel(uploaded, sheet_name=None)
    all_cols = sorted({c for df in raw_sheets.values() for c in df.columns})
    selected_pii = st.multiselect("Columns to mask", all_cols, default=[c for c in DEFAULT_PII_COLS if c in all_cols])

    clean_sheets, masked_sheets, ledger_map, cohort_map, policy_map, bullets_map = {}, {}, {}, {}, {}, {}
    for tab, df in raw_sheets.items():
        c_df, m_df, l_df, _, _, coh_df, _, bullets, pol_df = prepare_clean_and_masked_views(
            df=df,
            salt=salt,
            pii_cols=selected_pii,
            add_tenure_band=add_tenure_band,
            k_threshold=k_threshold,
            public_safe=is_public,
        )
        clean_sheets[tab], masked_sheets[tab] = c_df, m_df
        ledger_map[tab], cohort_map[tab], policy_map[tab], bullets_map[tab] = l_df, coh_df, pol_df, bullets

    active_tab = st.selectbox("Active tab", list(masked_sheets.keys()))
    c_df = clean_sheets[active_tab].reset_index(drop=True).head(inspect_rows)
    m_df = masked_sheets[active_tab].reset_index(drop=True).head(inspect_rows)

    st.subheader("1. Effective & Protected Match Policy")
    for line in bullets_map[active_tab]:
        st.markdown(f"- {line}")
    st.dataframe(policy_map[active_tab], use_container_width=True)

    st.subheader("2. Side-by-Side Tiered Match View")
    cols = [c for c in c_df.columns if c in m_df.columns][:7]
    left, right = st.columns(2)

    def _render_side(frame: pd.DataFrame, title: str, is_clean: bool) -> None:
        hdr = "".join(
            f"<th style='padding:6px 8px;border:1px solid #334155;background:#0f172a;color:#00f5d4;text-align:left;'>{html.escape(str(c))}</th>"
            for c in cols
        )
        trs = []
        for r in range(len(frame)):
            tds = []
            for c in cols:
                val = frame.at[r, c]
                txt = "NULL" if pd.isna(val) else str(val)
                if is_clean and is_public and (c in selected_pii or c in HIGH_RISK_SUPPRESS_COLS):
                    txt = "[REDACTED]"
                    bg, fg = "#450a0a", "#fecaca"
                elif str(val).startswith("MASK_"):
                    bg, fg = "#172554", "#bfdbfe"
                elif txt == "SUPPRESSED":
                    bg, fg = "#451a03", "#fde68a"
                elif c in {"Department", "Property_Clean", "FTE_Status", "Union_Member", "Tenure_Band", "Pay_Band"}:
                    bg, fg = "#064e3b", "#a7f3d0"
                else:
                    bg, fg = "#0f172a", "#e2e8f0"
                tds.append(
                    f"<td style='padding:6px 8px;border:1px solid #334155;background:{bg};color:{fg};'>{html.escape(txt)}</td>"
                )
            trs.append(f"<tr>{''.join(tds)}</tr>")
        st.markdown(f"**{title}**")
        st.markdown(
            "<div style='overflow-x:auto;max-height:430px;border-radius:8px;border:1px solid #334155;'>"
            "<table style='border-collapse:collapse;width:100%;font-size:12px;'>"
            f"<thead><tr>{hdr}</tr></thead><tbody>{''.join(trs)}</tbody></table></div>",
            unsafe_allow_html=True,
        )

    with left:
        _render_side(c_df, "Cleaned Raw (Protected View)", is_clean=True)
    with right:
        _render_side(m_df, "Masked Copy (Analysis Ready)", is_clean=False)

    st.subheader("3. Repeat-Cohort Token Matches & Parity Ledger")
    if not cohort_map[active_tab].empty:
        st.dataframe(cohort_map[active_tab], use_container_width=True)
    st.dataframe(ledger_map[active_tab], use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    export_name = f"{stem}_Cleaned_Masked.{'csv' if is_csv else 'xlsx'}"
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for tab, mdf in masked_sheets.items():
            mdf.to_excel(writer, sheet_name=tab[:31], index=False)
        policy_map[active_tab].to_excel(writer, sheet_name="Protection_Policy", index=False)
        ledger_map[active_tab].to_excel(writer, sheet_name="Parity_Ledger", index=False)
    st.download_button("Download Protected Workbook (.xlsx)", buf.getvalue(), export_name, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    render_code_exporter(export_name, masked_sheets, st)
