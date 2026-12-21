from io import BytesIO
import html
import pandas as pd
import streamlit as st
from marec_privacy_engine import DEFAULT_KEY_COLS, DEFAULT_PII_COLS, run_tiered_pipeline

st.set_page_config(page_title="Marec Insights Studio", layout="wide")
st.title("Marec Insights Studio")
st.caption("Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal.")

with st.sidebar:
    st.markdown("**Mark Anthony Recio, MBA**")
    st.caption("mark.recio@marec.site · (702) 695-8470")
    st.divider()
    tier = st.selectbox(
        "Export / Privacy Tier",
        ["Public / AI-Chat Safe", "Internal Staging", "Restricted Vault (Offline)"],
        index=0,
    )
    salt = st.text_input("Engagement HMAC salt (env: MAREC_HMAC_SALT)", value="", type="password")
    min_k = st.slider("Minimum cohort size (k-anonymity)", 1, 10, 3)
    rows_to_show = st.slider("Preview rows", 5, 50, 15)

uploaded = st.file_uploader("Upload HRIS CSV or Excel", type=["csv", "xlsx", "xls"])

if uploaded is not None:
    df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    cols = list(df.columns)
    key_cols = st.multiselect("Key columns to tokenize", cols, default=[c for c in DEFAULT_KEY_COLS if c in cols])
    pii_cols = st.multiselect("Direct PII columns", cols, default=[c for c in DEFAULT_PII_COLS if c in cols])

    out = run_tiered_pipeline(
        df=df,
        tier=tier,
        salt=salt or None,
        key_cols=key_cols,
        pii_cols=pii_cols,
        min_cohort_k=min_k,
    )
    raw_ui = out["raw_ui"]
    masked = out["masked"]
    proof = out["proof"]
    vault = out["vault"]
    small_cohorts = out["small_cohorts"]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Rows Aligned", len(masked))
    m2.metric("Export Columns", len(masked.columns))
    m3.metric(f"Cohorts < {min_k}", out["small_cohort_count"])
    m4.metric("Pre-Export Gate", "PASS" if out["gate_passed"] else "CHECK")

    shared = [c for c in raw_ui.columns if c in masked.columns][:7]
    left, right = st.columns(2)
    for pane, frame, title in [
        (left, raw_ui, "Cleaned Raw (Protected UI)"),
        (right, masked, f"Masked Export ({tier})"),
    ]:
        with pane:
            th = "".join(f"<th style='padding:6px 8px;border:1px solid #334155;background:#0f172a;color:#00f5d4;text-align:left;'>{html.escape(c)}</th>" for c in shared)
            trs = []
            for r in range(min(rows_to_show, len(frame))):
                tds = []
                for c in shared:
                    v = frame.at[r, c]
                    txt = "NULL" if pd.isna(v) else str(v)
                    if c in {"Record_UID", "Record_Hash"}:
                        bg, fg = "#0f172a", "#00f5d4"
                    elif txt in {"[PROTECTED]", "SUPPRESSED"}:
                        bg, fg = "#450a0a", "#fecaca"
                    elif txt.startswith(("PK_", "MASK_", "SUP_")):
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

    st.subheader("Column Match & Protection Proof")
    st.dataframe(proof, use_container_width=True)

    if not small_cohorts.empty:
        st.subheader(f"Small-Cohort Warning (Headcount < {min_k})")
        st.dataframe(small_cohorts, use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    st.download_button(
        "Download Masked CSV",
        masked.to_csv(index=False).encode("utf-8"),
        f"{stem}_{tier.split()[0].lower()}_masked.csv",
        "text/csv",
    )

    if tier.startswith("Restricted"):
        buf = BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            masked.to_excel(writer, sheet_name="Masked_Data", index=False)
            proof.to_excel(writer, sheet_name="Match_Proof", index=False)
            vault.to_excel(writer, sheet_name="Local_Crosswalk_Vault", index=False)
        st.download_button(
            "Download Restricted Vault Workbook (.xlsx)",
            buf.getvalue(),
            f"{stem}_restricted_vault.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
