from io import BytesIO
import html
import pandas as pd
import streamlit as st
from marec_privacy_engine import (
    DEFAULT_ID_COLS,
    DEFAULT_ID_SUFFIX,
    DEFAULT_SENSITIVE_COLS,
    build_id_plus_mask_pair,
)

st.set_page_config(page_title="Marec Insights Studio — ID + Mask", layout="wide")
st.title("Marec Insights Studio")
st.caption("Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal.")

with st.sidebar:
    id_suffix = st.text_input("ID suffix", value=DEFAULT_ID_SUFFIX)
    salt = st.text_input("Local PII salt", value="MAREC-ID-MASK-2026", type="password")
    sensitive_mode = st.selectbox("Sensitive masking", ["alias", "redact"], index=0)
    rows_to_show = st.slider("Rows to inspect", 5, 50, 15)

uploaded = st.file_uploader("Upload HRIS CSV or Excel", type=["csv", "xlsx", "xls"])

if uploaded is not None:
    df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    cols = list(df.columns)
    id_cols = st.multiselect("ID columns (keep same + suffix)", cols, default=[c for c in DEFAULT_ID_COLS if c in cols])
    sens_cols = st.multiselect("Sensitive columns to mask", cols, default=[c for c in DEFAULT_SENSITIVE_COLS if c in cols])

    out = build_id_plus_mask_pair(
        df=df,
        id_cols=id_cols,
        id_suffix=id_suffix,
        sensitive_cols=sens_cols,
        salt=salt,
        sensitive_mode=sensitive_mode,
    )
    raw_ui, masked, proof = out["raw_ui"], out["masked"], out["proof"]

    preview_cols = [
        c for c in ["Record_UID", "Employee_ID", "Supervisor_ID", "First_Name", "Last_Name", "Department", "Pay_Rate"]
        if c in masked.columns
    ] or list(masked.columns[:7])

    left, right = st.columns(2)
    for pane, frame, title in [
        (left, raw_ui, "Cleaned Raw (Protected UI)"),
        (right, masked, f"Masked Data (ID + {id_suffix or DEFAULT_ID_SUFFIX})"),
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
                    if c in id_cols:
                        bg, fg = "#172554", "#bfdbfe"
                    elif c in sens_cols or txt == "[PROTECTED]":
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

    st.subheader("Match Proof")
    st.dataframe(proof, use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    st.download_button(
        "Download ID+Mask CSV",
        masked.to_csv(index=False).encode("utf-8"),
        f"{stem}_id_mask.csv",
        "text/csv",
    )

    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        masked.to_excel(writer, sheet_name="Masked_Data", index=False)
        proof.to_excel(writer, sheet_name="Match_Proof", index=False)
    st.download_button(
        "Download Workbook (.xlsx)",
        buf.getvalue(),
        f"{stem}_id_mask_proof.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
