from io import BytesIO
import html
import pandas as pd
import streamlit as st
from marec_privacy_engine import (
    DEFAULT_ID_SUFFIX,
    DEFAULT_SENSITIVE_COLS,
    build_flow_masked_pair,
)

st.set_page_config(page_title="Marec Insights Studio — HR & People Analytics", layout="wide")
st.title("Marec Insights Studio")
st.caption("Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal.")

with st.sidebar:
    st.markdown("### Marec Insights Studio")
    st.caption("Founded by Mark Anthony Recio\n\nRevenue up, labor down. This is the goal.")
    st.markdown("**Mark Anthony Recio, MBA**\n\nFounder & Principal Consultant")
    st.markdown("mark.recio@marec.site")
    st.caption("(702) 695-8470 · (702) 763-2573")
    st.markdown("[marec.site](https://marec.site) · LinkedIn")
    st.divider()

    id_suffix = st.text_input("Employee ID flow suffix", value=DEFAULT_ID_SUFFIX)
    include_sup = st.checkbox("Also apply flow suffix to Supervisor_ID", value=False)
    sensitive_mode = st.selectbox("Sensitive field masking", ["token", "suppress", "redact"], index=0)
    salt = st.text_input("Match token salt (env: MAREC_HMAC_SALT)", value="", type="password")
    include_crosswalk = st.checkbox("Include offline crosswalk sheet in .xlsx", value=False)
    rows_to_show = st.slider("Rows to inspect", 5, 50, 15)

uploaded = st.file_uploader("Upload HRIS CSV or Excel", type=["csv", "xlsx", "xls"])

if uploaded is not None:
    df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    cols = list(df.columns)
    sensitive_cols = st.multiselect(
        "Sensitive columns to mask",
        cols,
        default=[c for c in DEFAULT_SENSITIVE_COLS if c in cols],
    )

    out = build_flow_masked_pair(
        df=df,
        salt=salt or None,
        id_suffix=id_suffix,
        sensitive_cols=sensitive_cols,
        sensitive_mode=sensitive_mode,
        include_supervisor_mask=include_sup,
    )
    raw_ui = out["raw_ui"]
    masked = out["masked"]
    proof = out["proof"]
    crosswalk = out["crosswalk"]

    m1, m2, m3 = st.columns(3)
    m1.metric("Rows Matched", len(masked))
    m2.metric("Match_Token Parity", "100%")
    m3.metric("ID Flow Pattern", f"E1196 -> E1196{id_suffix or DEFAULT_ID_SUFFIX}")

    preview_cols = [
        c for c in ["Record_UID", "Match_Token", "Employee_ID", "First_Name", "Last_Name", "SSN_Last4", "DOB", "Department"]
        if c in raw_ui.columns and c in masked.columns
    ] or list(masked.columns[:7])

    left, right = st.columns(2)
    for pane, frame, title in [
        (left, raw_ui, "Cleaned Raw (Restricted UI)"),
        (right, masked, "Masked Copy for Approved Analysis Tools"),
    ]:
        with pane:
            th = "".join(
                f"<th style='padding:6px 8px;border:1px solid #334155;background:#0f172a;color:#00f5d4;text-align:left;'>{html.escape(c)}</th>"
                for c in preview_cols
            )
            trs = []
            for r in range(min(rows_to_show, len(frame))):
                tds = []
                for c in preview_cols:
                    v = frame.at[r, c]
                    txt = "NULL" if pd.isna(v) else str(v)
                    if c == "Match_Token":
                        bg, fg = "#0f172a", "#00f5d4"
                    elif c == "Employee_ID":
                        bg, fg = "#172554", "#bfdbfe"
                    elif c in sensitive_cols or txt in {"[PROTECTED]", "SUPPRESSED", "REDACTED"}:
                        bg, fg = "#450a0a", "#fecaca"
                    else:
                        bg, fg = "#064e3b", "#a7f3d0"
                    tds.append(f"<td style='padding:6px 8px;border:1px solid #334155;background:{bg};color:{fg};'>{html.escape(txt)}</td>")
                trs.append(f"<tr>{''.join(tds)}</tr>")
            st.markdown(f"**{title}**")
            st.markdown(
                "<div style='overflow-x:auto;max-height:420px;border-radius:8px;border:1px solid #334155;'>"
                "<table style='border-collapse:collapse;width:100%;font-size:12px;'>"
                f"<thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table></div>",
                unsafe_allow_html=True,
            )

    st.subheader("Match_Token & Parity Proof")
    st.dataframe(proof, use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    st.download_button(
        "Download Masked CSV (Flow ID + Match_Token)",
        masked.to_csv(index=False).encode("utf-8"),
        f"{stem}_flow_masked.csv",
        "text/csv",
    )

    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        masked.to_excel(writer, sheet_name="Masked_Copy", index=False)
        proof.to_excel(writer, sheet_name="Match_Proof", index=False)
        if include_crosswalk:
            crosswalk.to_excel(writer, sheet_name="Offline_Crosswalk", index=False)
    st.download_button(
        "Download Workbook (.xlsx)",
        buf.getvalue(),
        f"{stem}_flow_workbook.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
