from io import BytesIO
import pandas as pd
import streamlit as st
from marec_privacy_engine import DEFAULT_PII_COLS, DEFAULT_PK_COLS, build_public_masked_package

st.set_page_config(page_title="Marec Insights Studio — Public Masked PK", layout="wide")
st.title("Marec Insights Studio")
st.caption("Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal.")

with st.sidebar:
    st.markdown("**Mark Anthony Recio, MBA**")
    st.caption("mark.recio@marec.site · (702) 695-8470")
    st.divider()
    public_chat_safe = st.checkbox("Public / AI-Chat Safe (drop direct PII)", value=True)
    salt = st.text_input("Private HMAC salt (keep offline)", value="MAREC-PUBLIC-PK-2026", type="password")
    inspect_rows = st.slider("Rows to inspect", 5, 50, 15)

uploaded = st.file_uploader("Upload Excel (.xlsx/.xls) or CSV", type=["xlsx", "xls", "csv"])

if uploaded is not None:
    df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    cols = list(df.columns)
    pk_cols = st.multiselect("Primary key columns to tokenize (PK_*)", cols, default=[c for c in DEFAULT_PK_COLS if c in cols])
    pii_cols = st.multiselect("Sensitive columns to protect", cols, default=[c for c in DEFAULT_PII_COLS if c in cols])

    pkg = build_public_masked_package(df, salt=salt, pk_cols=pk_cols, pii_cols=pii_cols, public_chat_safe=public_chat_safe)

    st.subheader("1. Match & Protection Proof")
    st.dataframe(pkg["proof_df"], use_container_width=True)

    left, right = st.columns(2)
    with left:
        st.markdown("### Cleaned Raw (Protected UI View)")
        st.dataframe(pkg["protected_raw_view"].head(inspect_rows), use_container_width=True)
    with right:
        st.markdown("### Public Masked Dataset (Safe for Open Source & AI Chat)")
        st.dataframe(pkg["masked_public"].head(inspect_rows), use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    st.download_button(
        "Download Public Masked CSV (AI-Chat Safe)",
        pkg["masked_public"].to_csv(index=False).encode("utf-8"),
        f"{stem}_public_masked_pk.csv",
        "text/csv",
    )

    if not public_chat_safe:
        buf = BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            pkg["masked_public"].to_excel(writer, sheet_name="Public_Masked", index=False)
            pkg["proof_df"].to_excel(writer, sheet_name="Match_Proof", index=False)
            pkg["vault_df"].to_excel(writer, sheet_name="Local_Crosswalk_Vault", index=False)
        st.download_button(
            "Download Restricted Workbook + Local Vault (.xlsx)",
            buf.getvalue(),
            f"{stem}_restricted_vault.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
