from io import BytesIO
import html
import pandas as pd
import streamlit as st
from marec_privacy_engine import DEFAULT_PII_COLS, DEFAULT_PK_COLS, transform_hr_dataset

st.set_page_config(page_title="Marec Insights Studio", layout="wide")
st.title("Marec Insights Studio")
st.caption("Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal.")

with st.sidebar:
    st.markdown("**Mark Anthony Recio, MBA**")
    st.caption("mark.recio@marec.site · (702) 695-8470")
    st.divider()
    public_safe = st.toggle("Public / AI-Chat Safe Mode", value=True)
    salt = st.text_input("Local HMAC salt", value="MAREC-PK-SALT-2026", type="password")
    rows_to_show = st.slider("Preview rows", 5, 50, 15)

uploaded = st.file_uploader("Upload HRIS CSV or Excel", type=["csv", "xlsx", "xls"])

if uploaded is not None:
    df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    cols = list(df.columns)
    pk_cols = st.multiselect("Primary keys to tokenize (PK_*)", cols, default=[c for c in DEFAULT_PK_COLS if c in cols])
    pii_cols = st.multiselect("PII columns to mask/drop", cols, default=[c for c in DEFAULT_PII_COLS if c in cols])

    out = transform_hr_dataset(df, salt=salt, pk_cols=pk_cols, pii_cols=pii_cols, public_safe=public_safe)
    raw_ui, masked, vault, proof = out["raw_ui"], out["masked"], out["vault"], out["proof"]

    c1, c2, c3 = st.columns(3)
    c1.metric("Rows Aligned", len(masked))
    c2.metric("PK / Audit Keys", len([c for c in ["Record_UID", "Record_Hash"] + pk_cols if c in masked.columns]))
    c3.metric("Public Columns Ready", len(masked.columns))

    shared_preview = [c for c in raw_ui.columns if c in masked.columns][:7]
    left, right = st.columns(2)

    def _render_grid(frame: pd.DataFrame, title: str) -> None:
        th = "".join(f"<th style='padding:6px 8px;border:1px solid #334155;background:#0f172a;color:#00f5d4;text-align:left;'>{html.escape(c)}</th>" for c in shared_preview)
        trs = []
        for r in range(min(rows_to_show, len(frame))):
            tds = []
            for c in shared_preview:
                v = frame.at[r, c]
                txt = "NULL" if pd.isna(v) else str(v)
                if c in {"Record_UID", "Record_Hash"}:
                    bg, fg = "#0f172a", "#00f5d4"
                elif txt == "[PROTECTED]":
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

    with left:
        _render_grid(raw_ui, "Cleaned Raw (Protected View)")
    with right:
        _render_grid(masked, "Public Masked (AI-Chat / Open-Source Ready)")

    st.subheader("Match Proof")
    st.dataframe(proof, use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    st.download_button(
        "Download Public Masked CSV",
        masked.to_csv(index=False).encode("utf-8"),
        f"{stem}_public_masked.csv",
        "text/csv",
    )

    if not public_safe:
        buf = BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            masked.to_excel(writer, sheet_name="Masked_Data", index=False)
            proof.to_excel(writer, sheet_name="Match_Proof", index=False)
            vault.to_excel(writer, sheet_name="Local_Crosswalk_Vault", index=False)
        st.download_button(
            "Download Restricted Audit Workbook (.xlsx)",
            buf.getvalue(),
            f"{stem}_audit_vault.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
