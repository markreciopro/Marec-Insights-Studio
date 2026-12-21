from io import BytesIO
import html
import pandas as pd
import streamlit as st
from marec_privacy_engine import DEFAULT_ID_COLS, DEFAULT_SENSITIVE_COLS, apply_enriched_id_mask

st.set_page_config(page_title="Marec Insights Studio — ID Enriched Mask", layout="wide")
st.title("Marec Insights Studio")
st.caption("Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal.")

with st.sidebar:
    salt = st.text_input("Salt (local)", value="MAREC-ID-ENRICH-2026", type="password")
    extra_digits = st.slider("Extra digits added to IDs", 3, 10, 6)
    sensitive_mode = st.selectbox("Sensitive field protection", ["alias", "redact"], index=0)
    rows_to_show = st.slider("Rows to inspect", 5, 50, 15)

uploaded = st.file_uploader("Upload HRIS CSV or Excel", type=["csv", "xlsx", "xls"])

if uploaded is not None:
    df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    cols = list(df.columns)
    id_cols = st.multiselect("ID columns (keep similar + add numbers)", cols, default=[c for c in DEFAULT_ID_COLS if c in cols])
    sens_cols = st.multiselect("Sensitive columns to protect", cols, default=[c for c in DEFAULT_SENSITIVE_COLS if c in cols])

    out = apply_enriched_id_mask(
        df,
        salt=salt,
        id_cols=id_cols,
        sensitive_cols=sens_cols,
        extra_digits=extra_digits,
        sensitive_mode=sensitive_mode,
    )
    raw_ui, masked, proof = out["raw_ui"], out["masked"], out["proof"]

    preview_cols = [c for c in ["Record_UID", "Employee_ID", "Supervisor_ID", "First_Name", "Last_Name", "Department", "Pay_Rate"] if c in masked.columns]
    if not preview_cols:
        preview_cols = list(masked.columns[:7])

    left, right = st.columns(2)
    for pane, frame, title in [(left, raw_ui, "Cleaned Raw (Protected UI)"), (right, masked, "Masked Copy (IDs + Extra Numbers)")]:
        with pane:
            th = "".join(f"<th style='padding:6px 8px;border:1px solid #334155;background:#0f172a;color:#00f5d4;text-align:left;'>{html.escape(c)}</th>" for c in preview_cols)
            trs = []
            for r in range(min(rows_to_show, len(frame))):
                tds = []
                for c in preview_cols:
                    v = frame.at[r, c]
                    txt = "NULL" if pd.isna(v) else str(v)
                    if c in sens_cols or txt == "[PROTECTED]":
                        bg, fg = "#450a0a", "#fecaca"
                    elif c in id_cols:
                        bg, fg = "#172554", "#bfdbfe"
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

    st.subheader("Match & Protection Proof")
    st.dataframe(proof, use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    st.download_button(
        "Download Enriched-ID Masked CSV",
        masked.to_csv(index=False).encode("utf-8"),
        f"{stem}_id_enriched_masked.csv",
        "text/csv",
    )

    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        masked.to_excel(writer, sheet_name="Masked_Data", index=False)
        proof.to_excel(writer, sheet_name="Match_Proof", index=False)
    st.download_button(
        "Download Masked + Proof Workbook (.xlsx)",
        buf.getvalue(),
        f"{stem}_id_enriched_proof.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
