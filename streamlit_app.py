from __future__ import annotations

import hashlib
import io
import json
import urllib.error
import urllib.request

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics_engine import (
    build_column_audit,
    build_consulting_pack,
    build_people_analytics_pack,
    generate_bi_sql_scripts,
    generate_ds_scripts,
)
from src.privacy_engine import (
    MaskingReport,
    apply_laplace_noise,
    clean_dataframe,
    detect_candidate_pii_columns,
    pseudonymize_dataframe,
    reidentify_dataframe,
)

st.set_page_config(
    page_title="Marec Insights Studio",
    page_icon="🦜",
    layout="wide",
)


def _sample_workforce_data() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "employee_id": ["E-101", "E-102", "E-103", "E-104", "E-105", "E-106", "E-102"],
            "full_name": [
                "  Elena Morales ",
                "Marcus Vance",
                "Priya Nair",
                "Devon Brooks",
                "Hannah Kim",
                "Carlos Mendez",
                "Marcus Vance",
            ],
            "email": [
                "elena.morales@example.com",
                "mvance@example.com",
                "priya.nair@example.com",
                "dbrooks@example.com",
                "hkim@example.com",
                "cmendez@example.com",
                "mvance@example.com",
            ],
            "phone": [
                "(702) 555-0142",
                "702-555-0188",
                "(702) 555-0193",
                "702.555.0129",
                "(702) 555-0174",
                "(702) 555-0161",
                "702-555-0188",
            ],
            "department": [
                "Banquets",
                "Housekeeping",
                "Front Desk",
                "Banquets",
                "Culinary",
                "Housekeeping",
                "Housekeeping",
            ],
            "overtime_hours": [6.5, 11.0, 2.0, 8.5, 4.0, 9.5, 11.0],
            "hourly_rate": [24.5, 21.0, 22.75, 25.0, 26.5, 21.5, 21.0],
        }
    )


def _to_csv_bytes(df: pd.DataFrame) -> bytes:
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8")


def _schema_signature(df: pd.DataFrame) -> str:
    raw = f"{len(df)}|{'|'.join(map(str, df.columns))}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()[:8]


def _build_ai_context(df: pd.DataFrame, label: str, pii_cols: list[str], is_masked: bool) -> str:
    schema_txt = "\n".join(f"- {c} ({dt})" for c, dt in df.dtypes.items())
    sample_csv = df.head(10).to_csv(index=False)
    guard = (
        "Masked dataset active: analyze safely without requesting raw PII."
        if is_masked
        else "Cleaned raw dataset active: avoid sharing raw PII externally."
    )
    return (
        f"MAREC Insights Context | Dataset: {label}\n"
        f"{guard}\n"
        f"Protected/PII Columns: {', '.join(pii_cols) if pii_cols else 'None'}\n"
        f"Schema:\n{schema_txt}\n\n"
        f"Sample Rows:\n{sample_csv}"
    )


def _call_openai_compatible(endpoint_url: str, api_key: str, model_name: str, messages: list[dict]) -> str:
    url = endpoint_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url = f"{url}/chat/completions"
    payload = json.dumps({"model": model_name, "messages": messages, "temperature": 0.3}).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def _local_chat_reply(prompt: str, df: pd.DataFrame, label: str) -> str:
    q = prompt.lower()
    num_cols = list(df.select_dtypes(include=["number"]).columns)
    out = [f"[{label}] {len(df)} rows x {len(df.columns)} columns."]
    for col in num_cols[:3]:
        s = pd.to_numeric(df[col], errors="coerce").dropna()
        if not s.empty:
            out.append(f"- **{col}**: mean={s.mean():.2f}, min={s.min():.2f}, max={s.max():.2f}")
    if any(w in q for w in ["pest", "rice", "bcg", "blue ocean", "people", "data science", "recommend"]):
        out.append("- Use **Cleaned Raw** locally/for authorized HR & exact modeling; use **Masked** for AI chat & external collaboration.")
    return "\n".join(out)


st.title("Marec Insights Studio")
st.caption("Specialized Tabs for Cleaning & Masking, Management Consulting, People Analytics, Data Science, BI & SQL, AI Chat, and Re-ID")

with st.sidebar:
    st.header("1. Data Input")
    uploaded_file = st.file_uploader("Upload CSV or Excel", type=["csv", "xlsx"])
    use_sample = st.toggle("Use sample hospitality workforce dataset", value=uploaded_file is None)

    st.divider()
    st.header("2. Cleaning")
    trim_strings = st.checkbox("Trim & collapse whitespace", value=True)
    standardize_nulls = st.checkbox("Normalize NA / NULL / empty tokens", value=True)
    drop_duplicates = st.checkbox("Remove exact duplicate rows", value=True)

    st.divider()
    st.header("3. Masking & Noise")
    mask_mode = st.selectbox(
        "PII transformation mode",
        ["Pseudonymize (HMAC Token)", "Partial Mask", "Full Redact"],
    )
    salt_key = st.text_input("Session HMAC Salt", value="marec-local-salt-2026", type="password")
    token_prefix = st.text_input("Token prefix", value="MRC")

    add_noise = st.checkbox("Add Laplace noise to numeric columns", value=False)
    epsilon = st.slider("Privacy budget (epsilon)", min_value=0.1, max_value=5.0, value=1.0, step=0.1)
    sensitivity = st.number_input("Query sensitivity", min_value=0.1, value=1.0, step=0.5)

raw_df: pd.DataFrame | None = None
if uploaded_file is not None:
    try:
        raw_df = pd.read_csv(uploaded_file) if uploaded_file.name.lower().endswith(".csv") else pd.read_excel(uploaded_file)
    except Exception as err:
        st.error(f"Failed to load file: {err}")
        st.stop()
elif use_sample:
    raw_df = _sample_workforce_data()

if raw_df is None or raw_df.empty:
    st.info("Upload a CSV/XLSX file or enable the sample dataset in the sidebar.")
    st.stop()

cleaned_df, dup_count = clean_dataframe(
    raw_df,
    trim_strings=trim_strings,
    standardize_nulls=standardize_nulls,
    drop_exact_duplicates=drop_duplicates,
)

sig = _schema_signature(cleaned_df)
suggested_pii = detect_candidate_pii_columns(cleaned_df)

selected_pii = st.multiselect(
    "PII / identifier columns to mask or pseudonymize",
    options=list(cleaned_df.columns),
    default=suggested_pii,
    key=f"pii_{sig}",
)

numeric_cols = list(cleaned_df.select_dtypes(include=["number"]).columns)
cat_cols = [c for c in cleaned_df.columns if c not in numeric_cols]

selected_noise_cols = (
    st.multiselect("Numeric columns for Laplace noise", options=numeric_cols, default=[], key=f"noise_{sig}")
    if add_noise
    else []
)

masked_df, crosswalk_df, processed_pii = pseudonymize_dataframe(
    cleaned_df,
    pii_columns=selected_pii,
    mode=mask_mode,
    salt=salt_key,
    prefix=token_prefix,
)

noisy_cols: list[str] = []
if add_noise and selected_noise_cols:
    masked_df, noisy_cols = apply_laplace_noise(
        masked_df,
        numeric_columns=selected_noise_cols,
        epsilon=epsilon,
        sensitivity=sensitivity,
    )

st.session_state["marec_cleaned_df"] = cleaned_df
st.session_state["marec_masked_df"] = masked_df
st.session_state["marec_crosswalk_df"] = crosswalk_df

report = MaskingReport(
    rows_in=len(raw_df),
    rows_out=len(masked_df),
    duplicates_removed=dup_count,
    pii_columns_processed=processed_pii,
    numeric_noisy_columns=noisy_cols,
)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Rows In", report.rows_in)
k2.metric("Rows Out", report.rows_out)
k3.metric("Duplicates Removed", report.duplicates_removed)
k4.metric("PII Columns Masked", len(report.pii_columns_processed))

st.markdown("#### Quick Separate CSV Downloads")
qd1, qd2, qd3 = st.columns(3)
with qd1:
    st.download_button(
        "1) Download Cleaned Raw CSV",
        data=_to_csv_bytes(cleaned_df),
        file_name="marec_insights_cleaned_raw.csv",
        mime="text/csv",
        use_container_width=True,
        key=f"quick_dl_raw_{sig}",
    )
with qd2:
    st.download_button(
        "2) Download Masked Dataset CSV",
        data=_to_csv_bytes(masked_df),
        file_name="marec_insights_masked_dataset.csv",
        mime="text/csv",
        use_container_width=True,
        key=f"quick_dl_mask_{sig}",
    )
with qd3:
    if not crosswalk_df.empty:
        st.download_button(
            "3) Download Crosswalk CSV (Local)",
            data=_to_csv_bytes(crosswalk_df),
            file_name="marec_insights_crosswalk.csv",
            mime="text/csv",
            use_container_width=True,
            key=f"quick_dl_cw_{sig}",
        )
    else:
        st.caption("Crosswalk CSV available when HMAC Token mode is active.")

(
    tab_prep,
    tab_consult,
    tab_people,
    tab_ds,
    tab_bi_sql,
    tab_ai,
    tab_reid,
) = st.tabs(
    [
        "Cleaned Raw & Masked",
        "Management Consulting",
        "People Analytics",
        "Data Science",
        "BI & SQL",
        "AI Chatbox",
        "Crosswalk & Re-ID",
    ]
)

with tab_prep:
    c_left, c_right = st.columns(2)
    with c_left:
        st.subheader("Cleaned Raw Dataset")
        st.caption("Unmasked cleaned rows for secure local / authorized HR & modeling workflows.")
        st.dataframe(cleaned_df, use_container_width=True, hide_index=True)
        st.download_button(
            "Download marec_insights_cleaned_raw.csv",
            data=_to_csv_bytes(cleaned_df),
            file_name="marec_insights_cleaned_raw.csv",
            mime="text/csv",
            use_container_width=True,
            key=f"dl_raw_{sig}",
        )
    with c_right:
        st.subheader("Masked Dataset")
        st.caption("Protected rows ready for AI platforms, external sharing, and team dashboards.")
        st.dataframe(masked_df, use_container_width=True, hide_index=True)
        b1, b2 = st.columns(2)
        with b1:
            st.download_button(
                "Download marec_insights_masked_dataset.csv",
                data=_to_csv_bytes(masked_df),
                file_name="marec_insights_masked_dataset.csv",
                mime="text/csv",
                use_container_width=True,
                key=f"dl_mask_{sig}",
            )
        with b2:
            if not crosswalk_df.empty:
                st.download_button(
                    "Download Crosswalk CSV",
                    data=_to_csv_bytes(crosswalk_df),
                    file_name="marec_insights_crosswalk.csv",
                    mime="text/csv",
                    use_container_width=True,
                    key=f"dl_cw_{sig}",
                )

    st.subheader("Column Cleaning & Privacy Audit")
    st.dataframe(build_column_audit(cleaned_df, masked_df, selected_pii, noisy_cols), use_container_width=True, hide_index=True)

with tab_consult:
    st.subheader("Management Consulting Lens: PEST, RICE, BCG & Blue Ocean (ERRC)")
    mc1, mc2, mc3 = st.columns(3)
    mc_ds = mc1.selectbox("Active dataset", ["Masked Dataset", "Cleaned Raw Dataset"], key=f"mc_ds_{sig}")
    mc_num = mc2.selectbox("Metric column", options=numeric_cols if numeric_cols else [None], key=f"mc_num_{sig}")
    mc_cat = mc3.selectbox("Segment column", options=cat_cols if cat_cols else [None], key=f"mc_cat_{sig}")

    r1, r2, r3, r4 = st.columns(4)
    rice_reach = r1.number_input("RICE Reach (records/qtr)", min_value=1, value=max(len(cleaned_df), 10), key=f"rr_{sig}")
    rice_impact = r2.selectbox("RICE Impact", [0.25, 0.5, 1.0, 2.0, 3.0], index=3, key=f"ri_{sig}")
    rice_conf = r3.slider("RICE Confidence (%)", min_value=10, max_value=100, value=80, step=5, key=f"rc_{sig}")
    rice_effort = r4.number_input("RICE Effort (person-weeks)", min_value=0.25, value=2.0, step=0.25, key=f"re_{sig}")

    is_m_mc = mc_ds == "Masked Dataset"
    active_mc_df = masked_df if is_m_mc else cleaned_df
    pack = build_consulting_pack(
        df=active_mc_df,
        dataset_label=mc_ds,
        is_masked=is_m_mc,
        num_col=mc_num,
        cat_col=mc_cat,
        reach=int(rice_reach),
        impact=float(rice_impact),
        confidence_pct=int(rice_conf),
        effort_weeks=float(rice_effort),
    )
    st.metric("Calculated RICE Priority Score", pack["rice_score"])
    st.info(pack["handling_note"])

    st.markdown("### PEST Scan")
    st.dataframe(pack["pest_df"], use_container_width=True, hide_index=True)

    st.markdown("### BCG Matrix Positioning")
    if not pack["bcg_df"].empty:
        st.dataframe(pack["bcg_df"], use_container_width=True, hide_index=True)
    else:
        st.caption("Select both a segment column and a numeric metric column to map BCG quadrants.")

    st.markdown("### Blue Ocean Strategy (ERRC Grid)")
    st.dataframe(pack["errc_df"], use_container_width=True, hide_index=True)

with tab_people:
    st.subheader("People Analytics Lens: Workforce Balance, Retention & HR Governance")
    pa1, pa2, pa3 = st.columns(3)
    pa_ds = pa1.selectbox("Active dataset", ["Masked Dataset", "Cleaned Raw Dataset"], key=f"pa_ds_{sig}")
    pa_cat = pa2.selectbox("Workforce / group column", options=cat_cols if cat_cols else [None], key=f"pa_cat_{sig}")
    pa_num = pa3.selectbox("Workload / KPI column", options=numeric_cols if numeric_cols else [None], key=f"pa_num_{sig}")

    is_m_pa = pa_ds == "Masked Dataset"
    active_pa_df = masked_df if is_m_pa else cleaned_df
    pa_pack = build_people_analytics_pack(
        df=active_pa_df,
        dataset_label=pa_ds,
        is_masked=is_m_pa,
        pii_cols=selected_pii,
        num_col=pa_num,
        cat_col=pa_cat,
    )

    p1, p2, p3 = st.columns(3)
    p1.metric("Top Group", pa_pack["top_group"])
    p2.metric("Top Group Mean", pa_pack["top_avg"])
    p3.metric("High-to-Low Ratio", pa_pack["spread_ratio"])

    st.dataframe(pa_pack["actions_df"], use_container_width=True, hide_index=True)

    if pa_cat and pa_num and pa_cat in active_pa_df.columns and pa_num in active_pa_df.columns:
        pa_plot = active_pa_df[[pa_cat, pa_num]].copy()
        pa_plot[pa_cat] = pa_plot[pa_cat].fillna("Unassigned").astype(str)
        pa_plot[pa_num] = pd.to_numeric(pa_plot[pa_num], errors="coerce")
        st.plotly_chart(
            px.box(pa_plot, x=pa_cat, y=pa_num, points="all", title=f"[{pa_ds}] {pa_num} across {pa_cat}", template="plotly_dark"),
            use_container_width=True,
        )

with tab_ds:
    st.subheader("Data Science Lens: Modeling Readiness & Python / R Scripts")
    ds1, ds2, ds3 = st.columns(3)
    ds_file = ds1.selectbox("Downloaded CSV target", ["Masked CSV", "Cleaned Raw CSV"], key=f"ds_file_{sig}")
    ds_num = ds2.selectbox("Numeric target column", options=numeric_cols if numeric_cols else ["overtime_hours"], key=f"ds_num_{sig}")
    ds_cat = ds3.selectbox("Grouping column", options=cat_cols if cat_cols else ["department"], key=f"ds_cat_{sig}")

    ds_df = masked_df if ds_file == "Masked CSV" else cleaned_df
    if numeric_cols:
        desc_df = ds_df[numeric_cols].describe().T.reset_index().rename(columns={"index": "Column"})
        st.dataframe(desc_df.round(2), use_container_width=True, hide_index=True)
    else:
        st.caption("No numeric columns found for summary statistics.")

    ds_scripts = generate_ds_scripts(ds_file, selected_pii, ds_num, ds_cat)
    st.code(ds_scripts["Python (DS & Feature Prep)"], language="python")
    st.code(ds_scripts["R (Statistical & Modeling Prep)"], language="r")

with tab_bi_sql:
    st.subheader("BI & SQL Lens: Power BI DAX, SQL Queries & Visual Charts")
    bi1, bi2, bi3 = st.columns(3)
    bi_file = bi1.selectbox("Dataset source", ["Masked CSV", "Cleaned Raw CSV"], key=f"bi_file_{sig}")
    bi_cat = bi2.selectbox("Category column", options=cat_cols if cat_cols else [None], key=f"bi_cat_{sig}")
    bi_num = bi3.selectbox("Numeric metric column", options=numeric_cols if numeric_cols else [None], key=f"bi_num_{sig}")

    bi_df = masked_df if bi_file == "Masked CSV" else cleaned_df
    if bi_cat and bi_num and bi_cat in bi_df.columns and bi_num in bi_df.columns:
        b_plot = bi_df[[bi_cat, bi_num]].copy()
        b_plot[bi_cat] = b_plot[bi_cat].fillna("Unassigned").astype(str)
        b_plot[bi_num] = pd.to_numeric(b_plot[bi_num], errors="coerce")
        b_agg = b_plot.groupby(bi_cat, as_index=False)[bi_num].sum()
        st.plotly_chart(
            px.bar(b_agg, x=bi_cat, y=bi_num, title=f"[{bi_file}] Total {bi_num} by {bi_cat}", template="plotly_dark"),
            use_container_width=True,
        )

    bi_scripts = generate_bi_sql_scripts(bi_file, bi_num, bi_cat)
    st.markdown("### SQL")
    st.code(bi_scripts["SQL Query"], language="sql")
    st.markdown("### Power BI (DAX)")
    st.code(bi_scripts["Power BI (DAX Measures)"], language="dax")

with tab_ai:
    st.subheader("AI Chatbox (Defaults to Masked Dataset)")
    ai_ds = st.selectbox("Dataset context", ["Masked Dataset", "Cleaned Raw Dataset"], key=f"ai_ds_{sig}")
    ai_df = masked_df if ai_ds == "Masked Dataset" else cleaned_df
    ai_is_masked = ai_ds == "Masked Dataset"
    if not ai_is_masked:
        st.warning("Cleaned Raw Dataset selected—switch to Masked Dataset before sharing prompts externally.")

    ctx_pack = _build_ai_context(ai_df, ai_ds, selected_pii, ai_is_masked)
    with st.expander("View / Download AI Context Pack"):
        st.code(ctx_pack, language="text")
        st.download_button(
            "Download AI Context Pack (.txt)",
            data=ctx_pack.encode("utf-8"),
            file_name=f"marec_ai_context_{'masked' if ai_is_masked else 'cleaned_raw'}.txt",
            mime="text/plain",
            key=f"dl_ctx_{sig}",
        )

    c_ep, c_k, c_m = st.columns(3)
    ep_url = c_ep.text_input("OpenAI-compatible Base URL", value="https://api.openai.com/v1", key="ai_ep")
    ep_key = c_k.text_input("API Key (optional)", value="", type="password", key="ai_k")
    ep_mod = c_m.text_input("Model", value="gpt-4o-mini", key="ai_m")

    if "ai_msgs" not in st.session_state:
        st.session_state["ai_msgs"] = [
            {"role": "assistant", "content": "Ask about your active dataset or how to apply PEST, RICE, BCG, Blue Ocean, People Analytics, or Data Science."}
        ]

    for m in st.session_state["ai_msgs"]:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

    q_in = st.chat_input("Ask a question about the active dataset...")
    if q_in:
        st.session_state["ai_msgs"].append({"role": "user", "content": q_in})
        with st.chat_message("user"):
            st.markdown(q_in)
        if ep_key.strip() or ("localhost" in ep_url or "127.0.0.1" in ep_url):
            try:
                msgs = [{"role": "system", "content": ctx_pack}] + st.session_state["ai_msgs"]
                ans = _call_openai_compatible(ep_url, ep_key, ep_mod, msgs)
            except Exception as err:
                ans = f"Endpoint fallback ({err}).\n\n" + _local_chat_reply(q_in, ai_df, ai_ds)
        else:
            ans = _local_chat_reply(q_in, ai_df, ai_ds)
        st.session_state["ai_msgs"].append({"role": "assistant", "content": ans})
        with st.chat_message("assistant"):
            st.markdown(ans)

with tab_reid:
    st.subheader("Pseudonym Crosswalk & Local Re-Identification")
    if crosswalk_df.empty:
        st.caption("No HMAC tokens generated under current settings.")
    else:
        st.dataframe(crosswalk_df, use_container_width=True, hide_index=True)

    cw_file = st.file_uploader("Upload saved crosswalk CSV", type=["csv"], key=f"cw_f_{sig}")
    cw_active = pd.read_csv(cw_file) if cw_file is not None else st.session_state.get("marec_crosswalk_df", pd.DataFrame())
    if st.button("Restore Original Values", key=f"restore_{sig}"):
        restored = reidentify_dataframe(st.session_state["marec_masked_df"], cw_active)
        st.dataframe(restored, use_container_width=True, hide_index=True)
        st.download_button(
            "Download Re-Identified CSV",
            data=_to_csv_bytes(restored),
            file_name="marec_insights_reidentified.csv",
            mime="text/csv",
            key=f"dl_restored_{sig}",
        )