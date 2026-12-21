from io import BytesIO
import html
import pandas as pd
import streamlit as st
from marec_privacy_engine import DEFAULT_PII_COLS, HIGH_RISK_SUPPRESS_COLS, prepare_audit_views
from marec_code_export import render_code_exporter

st.set_page_config(page_title="Marec Insights Studio — Audit Grade", layout="wide")
st.title("Marec Insights Studio")
st.caption("Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal.")

with st.sidebar:
    st.markdown("**Mark Anthony Recio, MBA**")
    st.caption("mark.recio@marec.site · (702) 695-8470")
    st.divider()
    release_mode = st.radio("Audience mode", ["Public / AI-Chat Safe", "Local Restricted"], index=0)
    salt = st.text_input("Masking salt (local vault)", value="MAREC-LOCAL-SALT-2026", type="password")
    add_tenure_band = st.checkbox("Add Tenure_Band", value=True)
    inspect_rows = st.slider("Rows to inspect", 5, 40, 12)

is_public = release_mode.startswith("Public")
uploaded = st.file_uploader("Upload Excel (.xlsx/.xls) or CSV", type=["xlsx", "xls", "csv"])

if uploaded is not None:
    is_csv = uploaded.name.lower().endswith(".csv")
    raw_sheets = {uploaded.name[:31]: pd.read_csv(uploaded)} if is_csv else pd.read_excel(uploaded, sheet_name=None)
    all_cols = sorted({c for df in raw_sheets.values() for c in df.columns})
    selected_pii = st.multiselect("Columns to mask", all_cols, default=[c for c in DEFAULT_PII_COLS if c in all_cols])

    results = {}
    for tab, df in raw_sheets.items():
        results[tab] = prepare_audit_views(
            df=df,
            salt=salt,
            pii_cols=selected_pii,
            add_tenure_band=add_tenure_band,
            public_safe=is_public,
        )

    active_tab = st.selectbox("Active tab", list(results.keys()))
    res = results[active_tab]
    c_df = res["clean_raw"].head(inspect_rows)
    m_df = res["masked_df"].head(inspect_rows)

    st.subheader("1. Audit-Grade Match Summary")
    for line in res["bullets"]:
        st.markdown(f"- {line}")

    k1, k2, k3 = st.columns(3)
    k1.metric("Rows Locked by Record_UID", len(res["masked_df"]))
    k2.metric("Repeat Cohort Groups", len(res["cohort_df"]))
    k3.metric("Shared Columns", len([c for c in res["clean_raw"].columns if c in res["masked_df"].columns]))

    st.subheader("2. Pinned-Key Side-by-Side View (Record_UID + Record_Hash)")
    cols = ["Record_UID", "Record_Hash"] + [
        c for c in c_df.columns if c in m_df.columns and c not in {"Record_UID", "Record_Hash"}
    ][:6]

    def _render_table(frame: pd.DataFrame, title: str, is_clean: bool) -> None:
        hdr = "".join(
            f"<th style='padding:6px 8px;border:1px solid #334155;background:#0f172a;color:#00f5d4;text-align:left;'>{html.escape(str(c))}</th>"
            for c in cols
        )
        trs = []
        for r in range(len(frame)):
            tds = []
            for c in cols:
                val = frame.iat[r, frame.columns.get_loc(c)]
                txt = "NULL" if pd.isna(val) else str(val)
                if c in {"Record_UID", "Record_Hash"}:
                    bg, fg = "#0f172a", "#00f5d4"
                elif is_clean and is_public and (c in selected_pii or c in HIGH_RISK_SUPPRESS_COLS):
                    txt, bg, fg = "[REDACTED]", "#450a0a", "#fecaca"
                elif str(val).startswith("MASK_"):
                    bg, fg = "#172554", "#bfdbfe"
                elif txt == "SUPPRESSED":
                    bg, fg = "#451a03", "#fde68a"
                else:
                    bg, fg = "#064e3b", "#a7f3d0"
                tds.append(f"<td style='padding:6px 8px;border:1px solid #334155;background:{bg};color:{fg};'>{html.escape(txt)}</td>")
            trs.append(f"<tr>{''.join(tds)}</tr>")
        st.markdown(f"**{title}**")
        st.markdown(
            "<div style='overflow-x:auto;max-height:420px;border-radius:8px;border:1px solid #334155;'>"
            "<table style='border-collapse:collapse;width:100%;font-size:12px;'>"
            f"<thead><tr>{hdr}</tr></thead><tbody>{''.join(trs)}</tbody></table></div>",
            unsafe_allow_html=True,
        )

    left, right = st.columns(2)
    with left:
        _render_table(c_df, "Cleaned Raw (Audit Tracked)", is_clean=True)
    with right:
        _render_table(m_df, "Masked Copy (Audit Tracked)", is_clean=False)

    st.subheader("3. Column-by-Column Match Proof")
    st.dataframe(res["match_summary_df"], use_container_width=True)

    st.subheader("4. Repeat-Cohort Token Matches (Tracked by Record_UID)")
    if not res["cohort_df"].empty:
        st.dataframe(res["cohort_df"], use_container_width=True)

    st.subheader("5. Crosswalk Vault (Re-Identify Locally for Client Handoff)")
    st.dataframe(res["crosswalk_df"].head(inspect_rows), use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    export_name = f"{stem}_Audit_Masked.{'csv' if is_csv else 'xlsx'}"
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for tab, r_data in results.items():
            r_data["masked_df"].to_excel(writer, sheet_name=tab[:31], index=False)
        res["match_summary_df"].to_excel(writer, sheet_name="Match_Summary", index=False)
        res["cohort_df"].to_excel(writer, sheet_name="Cohort_Proof", index=False)
        if not is_public:
            res["crosswalk_df"].to_excel(writer, sheet_name="Local_Crosswalk_Vault", index=False)

    st.download_button(
        "Download Audit Workbook (.xlsx)",
        buf.getvalue(),
        export_name,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    masked_only = {tab: r_data["masked_df"] for tab, r_data in results.items()}
    render_code_exporter(export_name, masked_only, st)
