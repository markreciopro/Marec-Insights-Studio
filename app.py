from io import BytesIO
import pandas as pd
import streamlit as st
from marec_privacy_engine import DEFAULT_PII_COLS, prepare_clean_and_masked_views
from marec_code_export import render_code_exporter

st.set_page_config(page_title="Marec Insights Studio — Findings Bridge", layout="wide")

st.title("Marec Insights Studio")
st.caption("Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal.")

with st.sidebar:
    st.markdown("**Mark Anthony Recio, MBA**")
    st.markdown("mark.recio@marec.site · (702) 695-8470")
    st.divider()
    release_mode = st.radio("Audience mode", ["Public / AI-Chat Safe", "Local Restricted"], index=0)
    salt = st.text_input("Masking salt (local vault)", value="MAREC-LOCAL-SALT-2026", type="password")
    k_threshold = st.slider("k-anonymity threshold", 3, 15, 5)
    add_tenure_band = st.checkbox("Add Tenure_Band", value=True)

is_public = release_mode.startswith("Public")
uploaded = st.file_uploader("Upload Excel (.xlsx/.xls) or CSV", type=["xlsx", "xls", "csv"])


def build_key_bridge(clean_df: pd.DataFrame, masked_df: pd.DataFrame, pii_cols: list[str], allow_raw: bool) -> pd.DataFrame:
    id_col = "Employee_ID" if "Employee_ID" in masked_df.columns else (pii_cols[0] if pii_cols else None)
    rows = []
    for idx in masked_df.index:
        rec = {"Row_Idx": int(idx) if str(idx).isdigit() else str(idx)}
        if id_col:
            tok = masked_df.loc[idx, id_col]
            rec["Masked_Key"] = tok
            rec["Cohort_Size"] = int((masked_df[id_col] == tok).sum())
            rec["Raw_Key_Local_Only"] = clean_df.loc[idx, id_col] if (allow_raw and id_col in clean_df.columns) else "[LOCKED_FOR_PUBLIC]"
        for dim in ["Property_Clean", "Department", "FTE_Status", "Tenure_Band"]:
            if dim in masked_df.columns:
                rec[dim] = masked_df.loc[idx, dim]
        rows.append(rec)
    return pd.DataFrame(rows)


if uploaded is not None:
    is_csv = uploaded.name.lower().endswith(".csv")
    raw_sheets = {uploaded.name[:31]: pd.read_csv(uploaded)} if is_csv else pd.read_excel(uploaded, sheet_name=None)
    all_cols = sorted({c for df in raw_sheets.values() for c in df.columns})
    selected_pii = st.multiselect("Columns to mask", all_cols, default=[c for c in DEFAULT_PII_COLS if c in all_cols])

    clean_sheets, masked_sheets, ledger_sheets, cohort_sheets, bullets_map, summary_map = {}, {}, {}, {}, {}, {}
    for tab, df in raw_sheets.items():
        c_df, m_df, l_df, _, _, coh_df, _, bullets, match_tbl = prepare_clean_and_masked_views(
            df=df, salt=salt, pii_cols=selected_pii, add_tenure_band=add_tenure_band, k_threshold=k_threshold
        )
        clean_sheets[tab], masked_sheets[tab], ledger_sheets[tab] = c_df, m_df, l_df
        cohort_sheets[tab], bullets_map[tab], summary_map[tab] = coh_df, bullets, match_tbl

    active_tab = st.selectbox("Active tab", list(masked_sheets.keys()))

    st.subheader("1. How Cleaned Raw & Masked Match (Summary)")
    for line in bullets_map[active_tab]:
        st.markdown(f"- {line}")
    st.dataframe(summary_map[active_tab], use_container_width=True)

    st.subheader("2. Join Key Bridge (Masked Token ↔ Operational Dimensions)")
    bridge_df = build_key_bridge(
        clean_df=clean_sheets[active_tab],
        masked_df=masked_sheets[active_tab],
        pii_cols=selected_pii,
        allow_raw=not is_public,
    )
    st.dataframe(bridge_df.head(50), use_container_width=True)

    st.subheader("3. Findings-to-Client Recommendation Logger")
    c1, c2, c3 = st.columns([2, 3, 3])
    token_choices = bridge_df["Masked_Key"].dropna().unique().tolist() if "Masked_Key" in bridge_df.columns else []
    picked_token = c1.selectbox("Masked_Key from insight", token_choices if token_choices else ["N/A"])
    finding_txt = c2.text_input("Finding (from masked analysis)", placeholder="e.g., Repeat overtime cluster in Housekeeping")
    rec_txt = c3.text_input("Client recommendation", placeholder="e.g., Rebalance shift coverage & audit pay rules")

    if "findings_log" not in st.session_state:
        st.session_state.findings_log = []
    if st.button("Add finding to bridge"):
        raw_lookup = "[LOCKED_FOR_PUBLIC]"
        if not is_public and "Masked_Key" in bridge_df.columns:
            match_rows = bridge_df[bridge_df["Masked_Key"] == picked_token]
            if not match_rows.empty:
                raw_lookup = match_rows["Raw_Key_Local_Only"].iloc[0]
        st.session_state.findings_log.append({
            "Tab": active_tab,
            "Masked_Key": picked_token,
            "Raw_Key_Local_Only": raw_lookup,
            "Finding": finding_txt,
            "Recommendation": rec_txt,
        })

    if st.session_state.findings_log:
        findings_df = pd.DataFrame(st.session_state.findings_log)
        st.dataframe(findings_df, use_container_width=True)
        st.download_button(
            "Download Findings Bridge CSV",
            findings_df.to_csv(index=False).encode("utf-8"),
            f"{active_tab}_Findings_Bridge.csv",
            "text/csv",
        )

    st.subheader("4. Repeat-Cohort Token Matches")
    if not cohort_sheets[active_tab].empty:
        st.dataframe(cohort_sheets[active_tab], use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    export_name = f"{stem}_Cleaned_Masked.{'csv' if is_csv else 'xlsx'}"
    if is_csv:
        st.download_button("Download Masked CSV", masked_sheets[active_tab].to_csv(index=False).encode("utf-8"), export_name, "text/csv")
    else:
        buf = BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            for tab, mdf in masked_sheets.items():
                mdf.to_excel(writer, sheet_name=tab[:31], index=False)
            summary_map[active_tab].to_excel(writer, sheet_name="Match_Summary", index=False)
            bridge_df.to_excel(writer, sheet_name="Key_Bridge", index=False)
        st.download_button("Download Masked Workbook (.xlsx)", buf.getvalue(), export_name, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    render_code_exporter(export_name, masked_sheets, st)
