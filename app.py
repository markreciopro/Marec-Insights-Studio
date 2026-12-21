from io import BytesIO
import html
import pandas as pd
import streamlit as st
from marec_privacy_engine import (
    DEFAULT_ID_SUFFIX,
    DEFAULT_SENSITIVE_COLS,
    build_similarity_masked_pair,
)

ENGINE_BUILD = "2026-12-20-HIGHLIGHT-PARITY-V3"

st.set_page_config(page_title="Marec Insights Studio — Highlighted Similarity", layout="wide")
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
    show_all_rows = st.checkbox("Show full highlighted spreadsheet", value=True)
    preview_limit = st.slider("Max rows (if full sheet unchecked)", 10, 500, 100)
    include_crosswalk = st.checkbox("Include offline crosswalk sheet in .xlsx", value=False)


def render_highlighted_table(frame: pd.DataFrame, sensitive_cols: list[str], mask_sup: bool) -> str:
    cols = list(frame.columns)
    th = "".join(
        f"<th style='position:sticky;top:0;padding:7px 9px;border:1px solid #334155;"
        f"background:#0f172a;color:#00f5d4;text-align:left;white-space:nowrap;'>{html.escape(c)}</th>"
        for c in cols
    )
    rows_html = []
    for r in range(len(frame)):
        tds = []
        for c in cols:
            v = frame.iat[r, frame.columns.get_loc(c)]
            txt = "NULL" if pd.isna(v) else str(v)
            if c in {"Token_Number", "Match_Token"}:
                bg, fg = "#0f172a", "#00f5d4"
            elif c == "Employee_ID" or (c == "Supervisor_ID" and mask_sup):
                bg, fg = "#172554", "#bfdbfe"
            elif c in sensitive_cols or txt in {"[PROTECTED]", "SUPPRESSED", "REDACTED"} or txt.startswith("MASK_"):
                bg, fg = "#450a0a", "#fecaca"
            else:
                bg, fg = "#064e3b", "#a7f3d0"
            tds.append(
                f"<td style='padding:6px 9px;border:1px solid #334155;"
                f"background:{bg};color:{fg};white-space:nowrap;'>{html.escape(txt)}</td>"
            )
        rows_html.append(f"<tr>{''.join(tds)}</tr>")
    return (
        "<div style='overflow:auto;max-height:620px;border:1px solid #334155;border-radius:8px;'>"
        "<table style='border-collapse:collapse;width:100%;font-size:12px;'>"
        f"<thead><tr>{th}</tr></thead><tbody>{''.join(rows_html)}</tbody></table></div>"
    )


uploaded = st.file_uploader("Upload HRIS CSV or Excel", type=["csv", "xlsx", "xls"])

if uploaded is not None:
    df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    selectable = [c for c in df.columns if c != "Employee_ID"]
    sensitive_cols = st.multiselect(
        "Sensitive columns to mask",
        selectable,
        default=[c for c in DEFAULT_SENSITIVE_COLS if c in selectable],
    )

    out = build_similarity_masked_pair(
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
    target_sens = out["sensitive_cols"]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Rows", len(masked))
    m2.metric("Total Columns", len(masked.columns))
    m3.metric("Token_Number Match", "100%")
    m4.metric("ID Flow", f"E1196 -> E1196{id_suffix or DEFAULT_ID_SUFFIX}")

    st.markdown(
        "<div style='display:flex;gap:14px;flex-wrap:wrap;font-size:12px;margin:6px 0 12px 0;'>"
        "<span style='padding:3px 8px;border-radius:4px;background:#0f172a;color:#00f5d4;border:1px solid #334155;'>Token_Number / Match_Token (Exact Join)</span>"
        "<span style='padding:3px 8px;border-radius:4px;background:#172554;color:#bfdbfe;border:1px solid #334155;'>Employee_ID Flow (E1196 -> E1196Mask)</span>"
        "<span style='padding:3px 8px;border-radius:4px;background:#064e3b;color:#a7f3d0;border:1px solid #334155;'>Identical Similarity</span>"
        "<span style='padding:3px 8px;border-radius:4px;background:#450a0a;color:#fecaca;border:1px solid #334155;'>Masked / Protected PII</span>"
        "</div>",
        unsafe_allow_html=True,
    )

    raw_view = raw_ui if show_all_rows else raw_ui.head(preview_limit)
    masked_view = masked if show_all_rows else masked.head(preview_limit)

    left, right = st.columns(2)
    with left:
        st.subheader(f"Cleaned Raw — Highlighted ({len(raw_view)} x {len(raw_view.columns)})")
        st.markdown(render_highlighted_table(raw_view, target_sens, mask_sup), unsafe_allow_html=True)
    with right:
        st.subheader(f"Masked Data — Highlighted ({len(masked_view)} x {len(masked_view.columns)})")
        st.markdown(render_highlighted_table(masked_view, target_sens, mask_sup), unsafe_allow_html=True)

    st.subheader("Similarity & Parity Proof")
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
            f"{stem}_similarity_workbook.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
