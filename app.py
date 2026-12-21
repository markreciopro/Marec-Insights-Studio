import html
import pandas as pd
import streamlit as st
from marec_privacy_engine import DEFAULT_LIGHT_MASK_COLS, light_mask_dataset

st.set_page_config(page_title="Marec Insights Studio — Light Mask", layout="wide")
st.title("Marec Insights Studio")
st.caption("Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal.")

with st.sidebar:
    salt = st.text_input("Salt tag", value="MAREC-LIGHT-2026", type="password")
    keep_id_digits = st.checkbox("Keep Employee_ID numbers (ID_1196)", value=True)
    add_salt_suffix = st.checkbox("Add short salt suffix to IDs", value=False)
    pii_style = st.selectbox("PII mask style", ["alias", "redact"], index=0)
    rows_to_show = st.slider("Rows to preview", 5, 50, 15)

uploaded = st.file_uploader("Upload HRIS CSV or Excel", type=["csv", "xlsx", "xls"])

if uploaded is not None:
    df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    cols = list(df.columns)
    mask_cols = st.multiselect("Mask important names & PII", cols, default=[c for c in DEFAULT_LIGHT_MASK_COLS if c in cols])

    out = light_mask_dataset(
        df,
        salt=salt,
        mask_cols=mask_cols,
        keep_id_digits=keep_id_digits,
        add_salt_suffix=add_salt_suffix,
        pii_style=pii_style,
    )
    raw_ui, masked, proof = out["raw_ui"], out["masked"], out["proof"]

    preview_cols = [c for c in ["Record_UID", "Employee_ID", "First_Name", "Last_Name", "Department", "Pay_Rate", "Supervisor_ID"] if c in masked.columns]
    if not preview_cols:
        preview_cols = list(masked.columns[:7])

    left, right = st.columns(2)
    for pane, frame, title in [(left, raw_ui, "Cleaned Raw (UI Protected)"), (right, masked, "Light Masked (IDs & Numbers Kept)")]:
        with pane:
            th = "".join(f"<th style='padding:6px 8px;border:1px solid #334155;background:#0f172a;color:#00f5d4;text-align:left;'>{html.escape(c)}</th>" for c in preview_cols)
            trs = []
            for r in range(min(rows_to_show, len(frame))):
                tds = []
                for c in preview_cols:
                    v = frame.at[r, c]
                    txt = "NULL" if pd.isna(v) else str(v)
                    if c in mask_cols or txt == "[MASKED]":
                        bg, fg = "#450a0a", "#fecaca"
                    elif c == "Employee_ID":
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

    st.subheader("Match & Masking Proof")
    st.dataframe(proof, use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    st.download_button(
        "Download Light-Masked CSV",
        masked.to_csv(index=False).encode("utf-8"),
        f"{stem}_light_masked.csv",
        "text/csv",
    )
