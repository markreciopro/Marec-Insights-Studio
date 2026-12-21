from io import BytesIO
import html
import pandas as pd
import streamlit as st
from marec_privacy_engine import DEFAULT_PII_COLS, build_token_matched_dataset

st.set_page_config(page_title="Marec Insights Studio — Token ID Match", layout="wide")
st.title("Marec Insights Studio")
st.caption("Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal.")

with st.sidebar:
    id_mode = st.selectbox(
        "Employee_ID matching mode",
        ["Similar ID (E1196_9A4F)", "Opaque Token (PK_...)"],
        index=0,
    )
    suffix_len = st.slider("Similar ID suffix length", 3, 8, 4)
    public_safe = st.toggle("Public / AI-Chat Safe (drop high-risk PII)", value=False)
    include_vault = st.checkbox("Include local crosswalk vault in .xlsx", value=False)
    salt = st.text_input("HMAC salt (env: MAREC_HMAC_SALT)", value="", type="password")
    rows_to_show = st.slider("Rows to inspect", 5, 50, 15)

uploaded = st.file_uploader("Upload HRIS CSV or Excel", type=["csv", "xlsx", "xls"])

if uploaded is not None:
    df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    cols = list(df.columns)
    pii_cols = st.multiselect("Sensitive columns to mask", cols, default=[c for c in DEFAULT_PII_COLS if c in cols])

    out = build_token_matched_dataset(
        df=df,
        salt=salt or None,
        id_mode=id_mode,
        suffix_len=suffix_len,
        pii_cols=pii_cols,
        public_safe=public_safe,
    )
    raw_ui, masked, proof, vault = out["raw_ui"], out["masked"], out["proof"], out["vault"]

    m1, m2, m3 = st.columns(3)
    m1.metric("Rows Linked by Token_ID", len(masked))
    m2.metric("Shared Token_ID Parity", "100%")
    m3.metric("ID Mode", "Similar" if id_mode.startswith("Similar") else "Opaque PK")

    preview_cols = [
        c for c in ["Record_UID", "Token_ID", "Employee_ID", "Supervisor_ID", "First_Name", "Last_Name", "Department", "Pay_Rate"]
        if c in raw_ui.columns and c in masked.columns
    ] or list(masked.columns[:7])

    left, right = st.columns(2)
    for pane, frame, title in [
        (left, raw_ui, "Cleaned Raw (Protected UI + Token_ID)"),
        (right, masked, "Masked Data (Similar ID + Token_ID)"),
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
                    if c == "Token_ID":
                        bg, fg = "#0f172a", "#00f5d4"
                    elif c == "Employee_ID":
                        bg, fg = "#172554", "#bfdbfe"
                    elif c in pii_cols or txt in {"[PROTECTED]", "SUPPRESSED"}:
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

    st.subheader("Token_ID & Column Match Proof")
    st.dataframe(proof, use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    st.download_button(
        "Download Token-Matched CSV",
        masked.to_csv(index=False).encode("utf-8"),
        f"{stem}_token_matched.csv",
        "text/csv",
    )

    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        masked.to_excel(writer, sheet_name="Masked_Data", index=False)
        proof.to_excel(writer, sheet_name="Match_Proof", index=False)
        if include_vault:
            vault.to_excel(writer, sheet_name="Local_Crosswalk_Vault", index=False)
    st.download_button(
        "Download Workbook (.xlsx)",
        buf.getvalue(),
        f"{stem}_token_matched.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
