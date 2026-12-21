from io import BytesIO
import html
import pandas as pd
import streamlit as st
from marec_privacy_engine import DEFAULT_PROTECTED_COLS, build_near_identical_masked_pair

st.set_page_config(page_title="Marec Insights Studio — High Parity Mask", layout="wide")
st.title("Marec Insights Studio")
st.caption("Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal.")

with st.sidebar:
    salt = st.text_input("Salt (local)", value="MAREC-PARITY-2026", type="password")
    mask_mode = st.selectbox("Protection style", ["alias", "redact"], index=0)
    rows_to_show = st.slider("Rows to inspect", 5, 50, 15)

uploaded = st.file_uploader("Upload HRIS CSV or Excel", type=["csv", "xlsx", "xls"])

if uploaded is not None:
    df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    cols = list(df.columns)
    protected_cols = st.multiselect(
        "Columns to protect in Masked data",
        cols,
        default=[c for c in DEFAULT_PROTECTED_COLS if c in cols],
    )

    out = build_near_identical_masked_pair(df, salt=salt, protected_cols=protected_cols, mask_mode=mask_mode)
    raw_ui, masked, proof = out["raw_ui"], out["masked"], out["proof"]

    identical_cols = int((proof["State"] == "IDENTICAL_PARITY").sum())
    parity_score = round(float(proof["Exact_Match_Pct"].mean()), 1) if not proof.empty else 0.0

    m1, m2, m3 = st.columns(3)
    m1.metric("Rows Matched", len(masked))
    m2.metric("Identical Columns", f"{identical_cols}/{len(proof)}")
    m3.metric("Avg Column Parity", f"{parity_score}%")

    preview_cols = [
        c for c in ["Record_UID", "Employee_ID", "Supervisor_ID", "First_Name", "Last_Name", "Department", "Pay_Rate"]
        if c in masked.columns
    ] or list(masked.columns[:7])

    left, right = st.columns(2)
    for pane, frame, title in [
        (left, raw_ui, "Cleaned Raw (Protected UI)"),
        (right, masked, "Masked Data (High Parity + Protected)"),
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
                    if c in protected_cols or txt == "[PROTECTED]":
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

    st.subheader("Parity & Protection Proof")
    st.dataframe(proof, use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    st.download_button(
        "Download High-Parity Masked CSV",
        masked.to_csv(index=False).encode("utf-8"),
        f"{stem}_high_parity_masked.csv",
        "text/csv",
    )

    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        masked.to_excel(writer, sheet_name="Masked_Data", index=False)
        proof.to_excel(writer, sheet_name="Parity_Proof", index=False)
    st.download_button(
        "Download Masked + Proof Workbook (.xlsx)",
        buf.getvalue(),
        f"{stem}_high_parity_proof.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
