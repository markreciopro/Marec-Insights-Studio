from datetime import date
from io import BytesIO
import html
import pandas as pd
import streamlit as st
from marec_privacy_engine import (
    DEFAULT_ID_COLS,
    DEFAULT_SENSITIVE_COLS,
    build_organized_token_pair,
)
from marec_studio_artifacts import (
    build_client_packet_html,
    build_code_snippets,
    build_custom_contract_md,
    build_custom_proposal_md,
    compute_wbs_schedule,
    default_wbs_editor_df,
)

ENGINE_BUILD = "2026-12-20-CUSTOM-PROPOSAL-WBS-V12"

st.set_page_config(page_title="Marec Insights Studio — Custom Proposal & Suite", layout="wide")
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
    preview_limit = st.slider("Max rows (if full sheet unchecked)", 10, 500, 275)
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


def _safe_sheet_name(prefix: str, name: str, used: set[str]) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in {"_", "-"} else "_" for ch in name).strip("_") or "Tab"
    base = f"{prefix}_{cleaned}"[:31]
    candidate = base
    idx = 2
    while candidate in used:
        suffix = f"_{idx}"
        candidate = f"{base[: 31 - len(suffix)]}{suffix}"
        idx += 1
    used.add(candidate)
    return candidate


uploaded = st.file_uploader("Upload HRIS CSV or Excel", type=["csv", "xlsx", "xls"])

sheets: dict[str, pd.DataFrame] = {}
selected_sheet = "Sample_Scope"
id_cols = DEFAULT_ID_COLS
sensitive_cols = DEFAULT_SENSITIVE_COLS

if uploaded is not None:
    file_bytes = uploaded.getvalue()
    is_excel = uploaded.name.lower().endswith((".xlsx", ".xls"))
    if is_excel:
        xls = pd.ExcelFile(BytesIO(file_bytes), engine="openpyxl")
        for sheet_name in xls.sheet_names:
            sheets[sheet_name] = xls.parse(sheet_name)
    else:
        sheets[uploaded.name.rsplit(".", 1)[0]] = pd.read_csv(BytesIO(file_bytes))

    sheet_names = list(sheets.keys())
    selected_sheet = st.selectbox(f"Spreadsheet tab ({len(sheet_names)} available)", sheet_names, index=0)
    df = sheets[selected_sheet]
    all_cols = list(df.columns)

    c_sel1, c_sel2, c_sel3 = st.columns([2, 2, 2])
    with c_sel1:
        id_cols = st.multiselect(
            "ID columns (kept identical on both sheets)",
            all_cols,
            default=[c for c in DEFAULT_ID_COLS if c in all_cols],
            key=f"ids_{selected_sheet}",
        )
    with c_sel2:
        sens_choices = [c for c in all_cols if c not in id_cols]
        sensitive_cols = st.multiselect(
            "Sensitive columns (masked)",
            sens_choices,
            default=[c for c in DEFAULT_SENSITIVE_COLS if c in sens_choices],
            key=f"sens_{selected_sheet}",
        )
    with c_sel3:
        search_term = st.text_input("Filter rows (Token_Code, ID, Dept)", value="", key=f"q_{selected_sheet}").strip().lower()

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

    raw_view = raw_ui_f if show_all_rows else raw_ui_f.head(preview_limit)
    # --- Direct Downloads: Cleaned Raw & Cleaned Masked ---
    stem = uploaded.name.rsplit(".", 1)[0]
    safe_tab = "".join(ch if ch.isalnum() or ch in {"_", "-"} else "_" for ch in selected_sheet)

    paired_xlsx_buf = BytesIO()
    with pd.ExcelWriter(paired_xlsx_buf, engine="openpyxl") as writer:
        cleaned_raw.to_excel(writer, sheet_name="Cleaned_Raw", index=False)
        cleaned_masked.to_excel(writer, sheet_name="Cleaned_Masked", index=False)
        if include_bridge and not bridge.empty:
            bridge.to_excel(writer, sheet_name="Dim_Employee_Bridge", index=False)
        if include_crosswalk and not bridge.empty:
            cols_cw = [c for c in ["Token_Code", "Record_UID", "Entity_Token", "Employee_ID"] if c in bridge.columns]
            bridge[cols_cw].to_excel(writer, sheet_name="Offline_Crosswalk", index=False)

    st.markdown("#### Download Cleaned Datasets (Active Tab)")
    d1, d2, d3 = st.columns(3)
    with d1:
        st.download_button(
            "Download Cleaned Raw (CSV)",
            cleaned_raw.to_csv(index=False).encode("utf-8"),
            f"{stem}_{safe_tab}_cleaned_raw.csv",
            "text/csv",
            key=f"dl_raw_csv_{safe_tab}",
            use_container_width=True,
        )
    with d2:
        st.download_button(
            "Download Cleaned Masked (CSV)",
            cleaned_masked.to_csv(index=False).encode("utf-8"),
            f"{stem}_{safe_tab}_cleaned_masked.csv",
            "text/csv",
            key=f"dl_mask_csv_{safe_tab}",
            use_container_width=True,
        )
    with d3:
        st.download_button(
            "Download Raw + Masked Pair (.xlsx)",
            paired_xlsx_buf.getvalue(),
            f"{stem}_{safe_tab}_cleaned_raw_and_masked.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=f"dl_pair_xlsx_{safe_tab}",
            use_container_width=True,
        )
    masked_view = masked_f if show_all_rows else masked_f.head(preview_limit)
else:
    cleaned_raw = cleaned_masked = bridge = relationships = proof = pd.DataFrame()
    target_ids = id_cols
    target_sens = sensitive_cols
    raw_view = masked_view = pd.DataFrame()
    sheet_names = []

snippets = build_code_snippets(target_ids, target_sens, mask_mode)

tab_grid, tab_model, tab_audit, tab_tabs, tab_code, tab_builder = st.tabs([
    "Side-by-Side Spreadsheets",
    "Model Relations & Bridge",
    "Parity Audit",
    f"All Uploaded Tabs ({len(sheet_names)})",
    "Code (Python / R / PBI / SQL)",
    "Custom Proposal & Contract Studio",
])

with tab_grid:
    if uploaded is None:
        st.info("Upload an HRIS CSV or Excel workbook above to inspect side-by-side highlighted sheets.")
    else:
        left, right = st.columns(2)
        with left:
            st.subheader(f"Cleaned & Organized Raw — {selected_sheet} ({len(raw_view)} x {len(raw_view.columns)})")
            st.markdown(render_highlighted_table(raw_view, target_ids, target_sens), unsafe_allow_html=True)
        with right:
            st.subheader(f"Cleaned & Organized Masked — {selected_sheet} ({len(masked_view)} x {len(masked_view.columns)})")
            st.markdown(render_highlighted_table(masked_view, target_ids, target_sens), unsafe_allow_html=True)

with tab_model:
    if uploaded is None:
        st.info("Upload a workbook to inspect Dim_Employee_Bridge and relationship mappings.")
    else:
        st.dataframe(relationships, use_container_width=True)
        st.dataframe(bridge, use_container_width=True, height=400)

with tab_audit:
    if uploaded is None:
        st.info("Upload a workbook to inspect column-level parity proof.")
    else:
        st.dataframe(proof, use_container_width=True)

with tab_tabs:
    if not sheets:
        st.info("No workbook tabs uploaded yet.")
    else:
        manifest_rows = [
            {
                "Tab_Name": s_name,
                "Rows": len(s_df),
                "Columns": len(s_df.columns),
                "Detected_IDs": ", ".join([c for c in DEFAULT_ID_COLS if c in s_df.columns]) or "None",
                "Detected_Sensitive": ", ".join([c for c in DEFAULT_SENSITIVE_COLS if c in s_df.columns]) or "None",
            }
            for s_name, s_df in sheets.items()
        ]
        st.dataframe(pd.DataFrame(manifest_rows), use_container_width=True)

with tab_code:
    c_py, c_r = st.columns(2)
    with c_py:
        st.subheader("Python (HMAC Token & Parity)")
        st.code(snippets["Python"], language="python")
        st.download_button("Download Python Script", snippets["Python"].encode("utf-8"), "marec_token_parity.py", "text/x-python")
    with c_r:
        st.subheader("R (Join & Parity Check)")
        st.code(snippets["R"], language="r")
        st.download_button("Download R Script", snippets["R"].encode("utf-8"), "marec_token_parity.R", "text/plain")
    c_pbi, c_sql = st.columns(2)
    with c_pbi:
        st.subheader("Power BI (DAX Measures & Model)")
        st.code(snippets["Power BI (DAX)"], language="dax")
        st.download_button("Download DAX Measures", snippets["Power BI (DAX)"].encode("utf-8"), "marec_model_measures.dax", "text/plain")
    with c_sql:
        st.subheader("SQL (PostgreSQL / Neon DDL & Audit)")
        st.code(snippets["SQL"], language="sql")
        st.download_button("Download SQL Script", snippets["SQL"].encode("utf-8"), "marec_token_parity.sql", "application/sql")

with tab_builder:
    st.subheader("1. Client Profile, Contract Price & Terms")
    a1, a2, a3 = st.columns(3)
    with a1:
        client_company = st.text_input("Client Company Name", value="Approved Resort & HRIS Client")
        client_contact = st.text_input("Client Contact Name", value="Operations Director")
        client_title = st.text_input("Client Contact Title", value="VP of Human Resources")
    with a2:
        client_email = st.text_input("Client Email", value="hr-leadership@client.example")
        client_phone = st.text_input("Client Phone", value="(702) 555-0199")
        client_address = st.text_input("Client Address", value="Las Vegas, NV")
    with a3:
        project_title = st.text_input("Engagement Title", value="HRIS Tokenization, Parity Audit & Semantic Model")
        fee_model = st.selectbox("Fee Model", ["Fixed Milestone", "Retainer + Milestone", "Time & Materials"], index=0)
        contract_price = st.number_input("Agreed Contract Price (USD)", min_value=0.0, value=7500.0, step=250.0)
        payment_terms = st.text_input("Payment Terms", value="Net 15")

    b1, b2, b3, b4 = st.columns(4)
    with b1:
        start_date = st.date_input("Start Date", value=date.today())
    with b2:
        total_weeks = st.slider("Duration (Weeks)", 5, 16, 6)
    with b3:
        governing_state = st.text_input("Governing State", value="Nevada")
    with b4:
        sign_date = st.text_input("Signature Date", value=date.today().isoformat())

    addons = st.multiselect(
        "Custom Scope Add-Ons",
        [
            "Multi-Tab Batch Workbook (.xlsx)",
            "Python / R / Power BI / SQL Code Pack",
            "Executive KPI & Parity Walkthrough",
            "Supervised Offline_Crosswalk Addendum",
        ],
        default=["Multi-Tab Batch Workbook (.xlsx)", "Python / R / Power BI / SQL Code Pack"],
    )

    st.subheader("2. 5-Phase Work Breakdown Structure (Editable)")
    if "wbs_editor" not in st.session_state:
        st.session_state["wbs_editor"] = default_wbs_editor_df()
    edited_wbs = st.data_editor(
        st.session_state["wbs_editor"],
        num_rows="fixed",
        use_container_width=True,
        key="wbs_data_editor",
    )
    wbs_df = compute_wbs_schedule(edited_wbs, start_date=start_date, contract_price=contract_price, total_weeks=total_weeks)

    st.subheader("3. Timeline Gantt Chart & Milestone Schedule")
    g_col, t_col = st.columns([3, 2])
    with g_col:
        try:
            import plotly.express as px
            fig = px.timeline(
                wbs_df,
                x_start="Start_Date",
                x_end="End_Date",
                y="Phase",
                color="Phase",
                hover_data=["Duration_Weeks", "Allocation_Pct", "Milestone_Fee_USD", "Deliverable"],
            )
            fig.update_yaxes(autorange="reversed")
            fig.update_layout(height=340, showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
        except Exception:
            st.bar_chart(wbs_df.set_index("Phase")[["Duration_Weeks", "Milestone_Fee_USD"]])
    with t_col:
        st.dataframe(wbs_df[["Phase", "Start_Date", "End_Date", "Allocation_Pct", "Milestone_Fee_USD"]], use_container_width=True)

    st.subheader("4. Signatures & Execution")
    s1, s2 = st.columns(2)
    with s1:
        consultant_signer = st.text_input("Consultant Signature (MAREC Insights)", value="Mark Anthony Recio, MBA")
    with s2:
        client_signer = st.text_input("Client Signature", value=client_contact)

    proposal_md = build_custom_proposal_md(
        client_company=client_company,
        client_contact=client_contact,
        client_title=client_title,
        client_email=client_email,
        client_phone=client_phone,
        client_address=client_address,
        project_title=project_title,
        fee_model=fee_model,
        contract_price=contract_price,
        payment_terms=payment_terms,
        scope_tabs=sheet_names,
        id_cols=target_ids,
        sensitive_cols=target_sens,
        mask_mode=mask_mode,
        addons=addons,
        wbs_df=wbs_df,
        consultant_signer=consultant_signer,
        client_signer=client_signer,
        sign_date=sign_date,
    )
    contract_md = build_custom_contract_md(
        client_company=client_company,
        client_contact=client_contact,
        client_title=client_title,
        client_email=client_email,
        client_phone=client_phone,
        client_address=client_address,
        project_title=project_title,
        fee_model=fee_model,
        contract_price=contract_price,
        payment_terms=payment_terms,
        governing_state=governing_state,
        addons=addons,
        wbs_df=wbs_df,
        consultant_signer=consultant_signer,
        client_signer=client_signer,
        sign_date=sign_date,
    )
    packet_html = build_client_packet_html(proposal_md, contract_md, wbs_df, client_company)

    p_tab, c_tab = st.tabs(["Proposal Preview", "Contract Preview"])
    with p_tab:
        st.markdown(proposal_md)
        st.download_button("Download Proposal (.md)", proposal_md.encode("utf-8"), "MAREC_Engagement_Proposal.md", "text/markdown")
    with c_tab:
        st.markdown(contract_md)
        st.download_button("Download Contract (.md)", contract_md.encode("utf-8"), "MAREC_Consulting_Contract.md", "text/markdown")

    st.download_button(
        "Download Client Proposal + Contract Packet (.html)",
        packet_html.encode("utf-8"),
        "MAREC_Client_Proposal_Contract.html",
        "text/html",
    )

if uploaded is not None:
    stem = uploaded.name.rsplit(".", 1)[0]
    buf_all = BytesIO()
    used_names: set[str] = set()
    manifest_export = []
    with pd.ExcelWriter(buf_all, engine="openpyxl") as writer:
        for s_name, s_df in sheets.items():
            s_ids = [c for c in DEFAULT_ID_COLS if c in s_df.columns]
            s_sens = [c for c in DEFAULT_SENSITIVE_COLS if c in s_df.columns and c not in s_ids]
            s_out = build_organized_token_pair(
                df=s_df,
                salt=salt or None,
                id_cols=s_ids,
                sensitive_cols=s_sens,
                mask_mode=mask_mode,
                organize_columns=organize_cols,
            )
            raw_sheet = _safe_sheet_name("Raw", s_name, used_names)
            msk_sheet = _safe_sheet_name("Mask", s_name, used_names)
            s_out["cleaned_raw"].to_excel(writer, sheet_name=raw_sheet, index=False)
            s_out["cleaned_masked"].to_excel(writer, sheet_name=msk_sheet, index=False)
            if include_bridge:
                s_out["bridge"].to_excel(writer, sheet_name=_safe_sheet_name("Br", s_name, used_names), index=False)
            if include_crosswalk:
                s_out["bridge"][["Token_Code", "Record_UID", "Entity_Token", "Employee_ID"]].to_excel(
                    writer, sheet_name=_safe_sheet_name("Cw", s_name, used_names), index=False
                )
            manifest_export.append({"Source_Tab": s_name, "Raw_Sheet": raw_sheet, "Masked_Sheet": msk_sheet, "Rows": len(s_df)})
        pd.DataFrame(manifest_export).to_excel(writer, sheet_name=_safe_sheet_name("Manifest", "Tabs", used_names), index=False)
        wbs_df.to_excel(writer, sheet_name="WBS_Gantt", index=False)
        pd.DataFrame([
            {"Section": "Client_Company", "Content": f"{client_company} | {client_contact} | {client_email} | {client_phone} | {client_address}"},
            {"Section": "Contract_Price_USD", "Content": f"{contract_price:,.2f} ({fee_model}, {payment_terms})"},
            {"Section": "Engagement_Proposal", "Content": proposal_md},
            {"Section": "Consulting_Contract", "Content": contract_md},
        ]).to_excel(writer, sheet_name="Engagement_Docs", index=False)
    st.download_button(
        "Batch All Tabs + Custom Proposal/Contract (.xlsx)",
        buf_all.getvalue(),
        f"{stem}_all_tabs_suite_workbook.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

