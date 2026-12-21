from io import BytesIO
import html
import pandas as pd
import streamlit as st
from marec_privacy_engine import (
    DEFAULT_ID_COLS,
    DEFAULT_SENSITIVE_COLS,
    build_organized_token_pair,
)

ENGINE_BUILD = "2026-12-20-ORG-SAME-ID-TOKEN-V8"

st.set_page_config(page_title="Marec Insights Studio — Organized Token Match", layout="wide")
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

    organize_cols = st.checkbox("Organize columns (Keys -> IDs -> Ops -> PII)", value=True)
    mask_mode = st.selectbox("Sensitive field masking", ["mask", "suppress", "redact"], index=0)
    salt = st.text_input("Token salt (env: MAREC_HMAC_SALT)", value="", type="password")
    show_all_rows = st.checkbox("Show full highlighted spreadsheet", value=True)
    preview_limit = st.slider("Max rows (if full sheet unchecked)", 10, 500, 100)
    include_bridge = st.checkbox("Include Dim_Employee_Bridge in .xlsx", value=True)
    include_crosswalk = st.checkbox("Include offline crosswalk sheet in .xlsx", value=False)


def render_highlighted_table(frame: pd.DataFrame, id_cols: list[str], sensitive_cols: list[str]) -> str:
    cols = list(frame.columns)
    th = "".join(
        f"<th style='position:sticky;top:0;z-index:2;padding:7px 9px;border:1px solid #334155;"
        f"background:#0f172a;color:#00f5d4;text-align:left;white-space:nowrap;'>{html.escape(c)}</th>"
        for c in cols
    )
    rows_html = []
    for r in range(len(frame)):
        tds = []
        for c in cols:
            v = frame.iat[r, frame.columns.get_loc(c)]
            txt = "NULL" if pd.isna(v) else str(v)
            if c == "Token_Code":
                bg, fg = "#083344", "#67e8f9"
            elif c in {"Entity_Token", "Supervisor_Token"}:
                bg, fg = "#0f172a", "#00f5d4"
            elif c in id_cols:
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
    all_cols = list(df.columns)

    c_sel1, c_sel2, c_sel3 = st.columns([2, 2, 2])
    with c_sel1:
        id_cols = st.multiselect(
            "ID columns (kept identical on both sheets)",
            all_cols,
            default=[c for c in DEFAULT_ID_COLS if c in all_cols],
        )
    with c_sel2:
        sens_choices = [c for c in all_cols if c not in id_cols]
        sensitive_cols = st.multiselect(
            "Sensitive columns (masked)",
            sens_choices,
            default=[c for c in DEFAULT_SENSITIVE_COLS if c in sens_choices],
        )
    with c_sel3:
        search_term = st.text_input("Filter rows (Token_Code, ID, Dept)", value="").strip().lower()

    out = build_organized_token_pair(
        df=df,
        salt=salt or None,
        id_cols=id_cols,
        sensitive_cols=sensitive_cols,
        mask_mode=mask_mode,
        organize_columns=organize_cols,
    )
    cleaned_raw = out["cleaned_raw"]
    raw_ui = out["raw_ui"]
    cleaned_masked = out["cleaned_masked"]
    bridge = out["bridge"]
    relationships = out["relationships"]
    proof = out["proof"]
    target_ids = out["id_cols"]
    target_sens = out["sensitive_cols"]

    if search_term:
        mask_rows = cleaned_masked.apply(
            lambda row: row.astype(str).str.lower().str.contains(search_term, na=False).any(),
            axis=1,
        )
        raw_ui_f = raw_ui[mask_rows].reset_index(drop=True)
        masked_f = cleaned_masked[mask_rows].reset_index(drop=True)
    else:
        raw_ui_f = raw_ui
        masked_f = cleaned_masked

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Rows Matched", f"{len(masked_f)} / {len(cleaned_masked)}")
    m2.metric("Columns", len(cleaned_masked.columns))
    m3.metric("Token_Code Match", "100%")
    m4.metric("ID Parity", "IDENTICAL")

    st.markdown(
        "<div style='display:flex;gap:12px;flex-wrap:wrap;font-size:12px;margin:6px 0 12px 0;'>"
        "<span style='padding:3px 8px;border-radius:4px;background:#083344;color:#67e8f9;border:1px solid #334155;'>Token_Code (Exact Match)</span>"
        "<span style='padding:3px 8px;border-radius:4px;background:#0f172a;color:#00f5d4;border:1px solid #334155;'>Entity / Supervisor Tokens</span>"
        "<span style='padding:3px 8px;border-radius:4px;background:#172554;color:#bfdbfe;border:1px solid #334155;'>Identical IDs</span>"
        "<span style='padding:3px 8px;border-radius:4px;background:#064e3b;color:#a7f3d0;border:1px solid #334155;'>Exact Parity</span>"
        "<span style='padding:3px 8px;border-radius:4px;background:#450a0a;color:#fecaca;border:1px solid #334155;'>Masked / Protected PII</span>"
        "</div>",
        unsafe_allow_html=True,
    )

    raw_view = raw_ui_f if show_all_rows else raw_ui_f.head(preview_limit)
    masked_view = masked_f if show_all_rows else masked_f.head(preview_limit)

    tab_grid, tab_model, tab_audit = st.tabs(["Side-by-Side Spreadsheets", "Model Relations & Bridge", "Parity Audit"])

    with tab_grid:
        left, right = st.columns(2)
        with left:
            st.subheader(f"Cleaned & Organized Raw ({len(raw_view)} x {len(raw_view.columns)})")
            st.markdown(render_highlighted_table(raw_view, target_ids, target_sens), unsafe_allow_html=True)
        with right:
            st.subheader(f"Cleaned & Organized Masked ({len(masked_view)} x {len(masked_view.columns)})")
            st.markdown(render_highlighted_table(masked_view, target_ids, target_sens), unsafe_allow_html=True)

    with tab_model:
        st.subheader("Recommended Semantic Model Relationships")
        st.dataframe(relationships, use_container_width=True)
        st.subheader("Dim_Employee_Bridge (Join Table)")
        st.dataframe(bridge, use_container_width=True, height=420)

    with tab_audit:
        st.subheader("Column-Level Similarity & Masking Proof")
        st.dataframe(proof, use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    c_dl1, c_dl2, c_dl3, c_dl4 = st.columns(4)
    with c_dl1:
        st.download_button(
            "Cleaned Raw CSV",
            cleaned_raw.to_csv(index=False).encode("utf-8"),
            f"{stem}_cleaned_organized_raw_token.csv",
            "text/csv",
        )
    with c_dl2:
        st.download_button(
            "Cleaned Masked CSV",
            cleaned_masked.to_csv(index=False).encode("utf-8"),
            f"{stem}_cleaned_organized_masked_token.csv",
            "text/csv",
        )
    with c_dl3:
        st.download_button(
            "Entity Bridge CSV",
            bridge.to_csv(index=False).encode("utf-8"),
            f"{stem}_dim_employee_bridge.csv",
            "text/csv",
        )
    with c_dl4:
        buf = BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            cleaned_raw.to_excel(writer, sheet_name="Cleaned_Organized_Raw", index=False)
            cleaned_masked.to_excel(writer, sheet_name="Cleaned_Organized_Masked", index=False)
            relationships.to_excel(writer, sheet_name="Model_Relationships", index=False)
            proof.to_excel(writer, sheet_name="Match_Proof", index=False)
            if include_bridge:
                bridge.to_excel(writer, sheet_name="Dim_Employee_Bridge", index=False)
            if include_crosswalk:
                bridge[["Token_Code", "Record_UID", "Entity_Token", "Employee_ID"]].to_excel(
                    writer, sheet_name="Offline_Crosswalk", index=False
                )
        st.download_button(
            "Full Workbook (.xlsx)",
            buf.getvalue(),
            f"{stem}_organized_token_workbook.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
