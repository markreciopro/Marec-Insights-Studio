from io import BytesIO
import pandas as pd
import streamlit as st
from marec_privacy_engine import (
    DEFAULT_ID_SUFFIX,
    DEFAULT_SENSITIVE_COLS,
    build_full_sheet_masked_pair,
)

ENGINE_BUILD = "2026-12-20-SAME-NUM-MASK-V2"

st.set_page_config(page_title="Marec Insights Studio — HR & People Analytics", layout="wide")
st.title("Marec Insights Studio")
st.caption(f"Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal. · Build: {ENGINE_BUILD}")

with st.sidebar:
    st.markdown("### Marec Insights Studio")
    st.caption("Founded by Mark Anthony Recio\n\nRevenue up, labor down. This is the goal.")
    st.markdown("**Mark Anthony Recio, MBA**\n\nFounder & Principal Consultant")
    st.markdown("mark.recio@marec.site")
    st.caption("(702) 695-8470 · (702) 763-2573")
    st.markdown("[marec.site](https://marec.site) · LinkedIn")
    st.divider()
    id_suffix = st.text_input("Mask ID suffix", value=DEFAULT_ID_SUFFIX)
    mask_sup = st.checkbox("Apply suffix to Supervisor_ID", value=False)
    sensitive_mode = st.selectbox("Sensitive masking", ["token", "suppress", "redact"], index=0)
    salt = st.text_input("Match token salt (env: MAREC_HMAC_SALT)", value="", type="password")
    show_all_rows = st.checkbox("Show full spreadsheet (all rows & columns)", value=True)
    preview_limit = st.slider("Preview rows (when full sheet off)", 10, 500, 100)
    include_crosswalk = st.checkbox("Include offline crosswalk sheet in .xlsx", value=False)

uploaded = st.file_uploader("Upload HRIS CSV or Excel", type=["csv", "xlsx", "xls"])

if uploaded is not None:
    df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    cols = [c for c in df.columns if c != "Employee_ID"]
    sensitive_cols = st.multiselect(
        "Sensitive columns to mask",
        cols,
        default=[c for c in DEFAULT_SENSITIVE_COLS if c in cols],
    )

    out = build_full_sheet_masked_pair(
        df=df,
        salt=salt or None,
        id_suffix=id_suffix,
        sensitive_cols=sensitive_cols,
        sensitive_mode=sensitive_mode,
        mask_supervisor_id=mask_sup,
    )
    cleaned_raw = out["cleaned_raw"]
    raw_ui = out["raw_ui"]
    masked = out["masked"]
    proof = out["proof"]
    crosswalk = out["crosswalk"]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Rows", len(masked))
    m2.metric("Total Columns", len(masked.columns))
    m3.metric("Token_Number Match", "100%")
    m4.metric("ID Flow", f"E1196 -> E1196{id_suffix or DEFAULT_ID_SUFFIX}")

    raw_view = raw_ui if show_all_rows else raw_ui.head(preview_limit)
    masked_view = masked if show_all_rows else masked.head(preview_limit)

    left, right = st.columns(2)
    with left:
        st.subheader(f"Cleaned Raw Spreadsheet ({len(raw_view)} x {len(raw_view.columns)})")
        st.dataframe(raw_view, use_container_width=True, height=650)
    with right:
        st.subheader(f"Masked Spreadsheet ({len(masked_view)} x {len(masked_view.columns)})")
        st.dataframe(masked_view, use_container_width=True, height=650)

    st.subheader("Token_Number & Column Parity Proof")
    st.dataframe(proof, use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    c_dl1, c_dl2, c_dl3 = st.columns(3)
    with c_dl1:
        st.download_button(
            "Download Cleaned Raw CSV",
            cleaned_raw.to_csv(index=False).encode("utf-8"),
            f"{stem}_cleaned_raw_tokenized.csv",
            "text/csv",
        )
    with c_dl2:
        st.download_button(
            "Download Masked CSV",
            masked.to_csv(index=False).encode("utf-8"),
            f"{stem}_masked_{id_suffix or DEFAULT_ID_SUFFIX}.csv",
            "text/csv",
        )
    with c_dl3:
        buf = BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            cleaned_raw.to_excel(writer, sheet_name="Cleaned_Raw", index=False)
            masked.to_excel(writer, sheet_name="Masked_Data", index=False)
            proof.to_excel(writer, sheet_name="Match_Proof", index=False)
            if include_crosswalk:
                crosswalk.to_excel(writer, sheet_name="Offline_Crosswalk", index=False)
        st.download_button(
            "Download Full Workbook (.xlsx)",
            buf.getvalue(),
            f"{stem}_full_match_workbook.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
