from __future__ import annotations

import hashlib
import io
import json
import urllib.error
import urllib.request

import pandas as pd
import plotly.express as px
import streamlit as st

from src.ai_code_advisor import build_chat_guidance_with_code, generate_discipline_scripts
from src.dev_consulting_studio import build_consulting_people_ds_tables, generate_dev_artifacts
from src.etl_privacy_engine import (
    build_sanitized_fake_data,
    clean_and_score_table,
    load_sources_from_upload,
)

st.set_page_config(
    page_title="MAREC Insights — Enterprise ETL, PDF & Unstructured Studio",
    page_icon="🛡️",
    layout="wide",
)


def _csv_bytes(df: pd.DataFrame) -> bytes:
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8")


def _call_openai_chat(base_url: str, api_key: str, model: str, messages: list[dict]) -> str:
    url = base_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url = f"{url}/chat/completions"
    payload = json.dumps({"model": model, "messages": messages, "temperature": 0.3}).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    return res["choices"][0]["message"]["content"]


with st.sidebar:
    st.header("🛡️ MAREC Controls")
    noise_pct = st.slider(
        "Differential Privacy Noise (%)",
        min_value=0,
        max_value=50,
        value=10,
        step=1,
    )
    sql_prefix = st.text_input("SQL Table Prefix", value="safe_table_")

    st.divider()
    st.subheader("🔒 Privacy & Parsing Brief")
    st.markdown(f"**Current Noise Injection:** `{noise_pct}%`")
    st.caption(
        "Applies randomized mathematical fuzzing to quantitative columns while structuring "
        "unstructured text logs and parsing uploaded PDFs into clean tabular schemas."
    )

st.title("🛡️ MAREC Insights — Enterprise ETL, PDF & Unstructured Studio")
st.caption(
    "Upload multi-tab Excel workbooks, CSVs, or unstructured PDFs. The pipeline parses files, "
    "structures freeform text logs, evaluates data health, and generates secure dev artifacts."
)

uploaded_files = st.file_uploader(
    "Upload Data Source (Excel .xlsx/.xls, CSV .csv, or Unstructured PDF .pdf)",
    type=["xlsx", "xls", "csv", "pdf"],
    accept_multiple_files=True,
)

sources_map, load_msg = load_sources_from_upload(uploaded_files)
st.success(load_msg)

table_names = list(sources_map.keys())
selected_table = st.selectbox("📌 Select Table / Tab / Parsed Source to Evaluate & Clean:", options=table_names)
parse_text_cols = st.checkbox("🔍 Enable Automated Unstructured-to-Structured Parsing on Text Columns", value=True)

raw_table_df = sources_map[selected_table]
cleaned_df, scorecard = clean_and_score_table(raw_table_df, parse_text=parse_text_cols)
sanitized_df = build_sanitized_fake_data(
    cleaned_df=cleaned_df,
    noise_pct=float(noise_pct),
    pii_cols=scorecard.pii_column_names,
    seed=42,
)

sig = hashlib.md5(f"{selected_table}|{noise_pct}|{parse_text_cols}|{len(cleaned_df)}".encode("utf-8")).hexdigest()[:8]

st.markdown(f"## 📋 1. Data Health Scorecard: `{selected_table}`")
h1, h2, h3, h4 = st.columns(4)
h1.metric("Completeness", f"{scorecard.completeness_pct}%")
h2.metric("Missing Values", scorecard.missing_values)
h3.metric("Duplicate Rows", scorecard.duplicate_rows)
h4.metric("PII Risk Columns", scorecard.pii_risk_columns)

st.markdown(f"## 2. Comparative Review: `{selected_table}` ({len(cleaned_df)} rows, {len(cleaned_df.columns)} cols)")
comp_l, comp_r = st.columns(2)
with comp_l:
    st.markdown("### 🧹 Cleaned & Structured Real Data")
    st.dataframe(cleaned_df, use_container_width=True, hide_index=True)
    st.download_button(
        f"Download Cleaned Real CSV ({selected_table})",
        data=_csv_bytes(cleaned_df),
        file_name=f"{selected_table}_cleaned_real.csv",
        mime="text/csv",
        key=f"dl_real_{sig}",
    )

with comp_r:
    st.markdown("### 🔒 Sanitized Fake Data")
    st.dataframe(sanitized_df, use_container_width=True, hide_index=True)
    st.download_button(
        f"Download Sanitized Fake CSV ({noise_pct}% Noise)",
        data=_csv_bytes(sanitized_df),
        file_name=f"{selected_table}_sanitized_fake_{noise_pct}pct.csv",
        mime="text/csv",
        key=f"dl_fake_{sig}",
    )

numeric_cols = list(cleaned_df.select_dtypes(include=["number"]).columns)
cat_cols = [c for c in cleaned_df.columns if c not in numeric_cols]

st.markdown(f"## 3. Visual Comparative Distributions (`{selected_table}`)")
if numeric_cols:
    num_choice = st.selectbox("Select Numeric Feature to Compare Distribution:", options=numeric_cols, key=f"dist_num_{sig}")
    v_left, v_right = st.columns(2)

    with v_left:
        st.markdown(f"**Cleaned Real Data:** `{num_choice}`")
        fig_real = px.bar(
            cleaned_df.reset_index(),
            x="index",
            y=num_choice,
            template="plotly_dark",
        )
        fig_real.update_layout(xaxis_title="Row Index", yaxis_title=num_choice, showlegend=False)
        st.plotly_chart(fig_real, use_container_width=True)

    with v_right:
        st.markdown(f"**Sanitized Fake Data (Noise: {noise_pct}%):** `{num_choice}`")
        fig_fake = px.bar(
            sanitized_df.reset_index(),
            x="index",
            y=num_choice,
            template="plotly_dark",
        )
        fig_fake.update_layout(xaxis_title="Row Index", yaxis_title=num_choice, showlegend=False)
        st.plotly_chart(fig_fake, use_container_width=True)
else:
    st.info("No numeric columns detected in this source for bar distribution comparison.")

with st.expander("🛡️ Deep Dive: Differential Privacy & Unstructured Parsing"):
    st.write(f"- **Detected PII / Identifier Columns:** {', '.join(scorecard.pii_column_names) if scorecard.pii_column_names else 'None detected'}")
    st.write(f"- **Laplace Noise Percentage:** {noise_pct}% applied to numeric columns in the Sanitized Fake dataset.")
    st.write(f"- **Unstructured Text Parsing:** {'Enabled' if parse_text_cols else 'Disabled'} (extracts text length and alert/risk flags from text columns).")

st.markdown("## 4. Developer Integration Studio")
dev_tab1, dev_tab2, dev_tab3, dev_tab4, dev_tab5 = st.tabs(
    ["🤖 AI Prompt", "🐍 Python", "📊 R", "🐘 PostgreSQL DDL", "📈 Power BI"]
)

artifacts = generate_dev_artifacts(
    table_name=selected_table,
    sql_prefix=sql_prefix,
    noise_pct=float(noise_pct),
    num_col=numeric_cols[0] if numeric_cols else None,
    cat_col=cat_cols[0] if cat_cols else None,
    columns=list(cleaned_df.columns),
)

with dev_tab1:
    st.code(artifacts["AI Prompt"], language="text")

with dev_tab2:
    st.code(artifacts["Python"], language="python")

with dev_tab3:
    st.code(artifacts["R"], language="r")

with dev_tab4:
    st.code(artifacts["PostgreSQL DDL"], language="sql")

with dev_tab5:
    st.code(artifacts["Power BI"], language="dax")

st.divider()
st.markdown("## 5. Consulting, People Analytics, Data Science & AI Chatbox")
ins_tab1, ins_tab2, ins_tab3, ins_tab4 = st.tabs(
    ["Management Consulting (PEST/RICE/BCG/ERRC)", "People Analytics", "Data Science", "AI Chatbox"]
)

c_ds_choice = st.selectbox("Dataset for Insights & Chatbox:", ["Sanitized Fake Data", "Cleaned Real Data"], key=f"c_ds_{sig}")
active_ins_df = sanitized_df if c_ds_choice == "Sanitized Fake Data" else cleaned_df

r_col1, r_col2, r_col3, r_col4 = st.columns(4)
r_reach = r_col1.number_input("RICE Reach", min_value=1, value=max(len(active_ins_df), 10), key=f"r_reach_{sig}")
r_impact = r_col2.selectbox("RICE Impact", [0.25, 0.5, 1.0, 2.0, 3.0], index=3, key=f"r_imp_{sig}")
r_conf = r_col3.slider("RICE Confidence (%)", min_value=10, max_value=100, value=80, step=5, key=f"r_conf_{sig}")
r_eff = r_col4.number_input("RICE Effort (wks)", min_value=0.25, value=2.0, step=0.25, key=f"r_eff_{sig}")

pack = build_consulting_people_ds_tables(
    df=active_ins_df,
    label=c_ds_choice,
    num_col=numeric_cols[0] if numeric_cols else None,
    cat_col=cat_cols[0] if cat_cols else None,
    reach=int(r_reach),
    impact=float(r_impact),
    confidence_pct=int(r_conf),
    effort_weeks=float(r_eff),
)

with ins_tab1:
    st.metric("RICE Priority Score", pack["rice_score"])
    st.dataframe(pack["consulting_df"], use_container_width=True, hide_index=True)

with ins_tab2:
    st.dataframe(pack["people_df"], use_container_width=True, hide_index=True)

with ins_tab3:
    st.dataframe(pack["ds_df"], use_container_width=True, hide_index=True)

with ins_tab4:
    st.markdown("### AI Chatbox, Ask Approach & Recommended Scripts (Python, R, Power BI, SQL)")
    st.caption(
        "Defaults to Sanitized Fake Data for privacy-safe AI collaboration, while generating "
        "tailored Python, R, Power BI (DAX), and SQL scripts for People Analytics, Data Science, "
        "and Management Consulting (PEST, RICE, BCG, Blue Ocean)."
    )

    ch_col1, ch_col2 = st.columns([1.2, 1.8])
    chat_approach = ch_col1.selectbox(
        "Approach / Discipline",
        ["All Approaches", "People Analytics", "Data Science", "Management Consulting"],
        key=f"chat_app_{sig}",
    )
    user_ask_input = ch_col2.text_input(
        "Your Ask / Analytical Objective",
        value="Identify top segments, workload/metric drivers, and actionable next steps.",
        key=f"chat_ask_{sig}",
    )

    chat_scripts = generate_discipline_scripts(
        approach=chat_approach,
        user_ask=user_ask_input,
        table_name=selected_table,
        sql_prefix=sql_prefix,
        dataset_label=c_ds_choice,
        num_col=numeric_cols[0] if numeric_cols else None,
        cat_col=cat_cols[0] if cat_cols else None,
        columns=list(cleaned_df.columns),
    )

    with st.expander("⚡ Recommended Code & Scripts for Your Ask (Python, R, Power BI DAX, SQL)", expanded=True):
        sc_t1, sc_t2, sc_t3, sc_t4 = st.tabs(["Python", "R", "Power BI (DAX)", "SQL"])
        with sc_t1:
            st.code(chat_scripts["Python"], language="python")
            st.download_button(
                "Download Recommended Python (.py)",
                data=chat_scripts["Python"].encode("utf-8"),
                file_name=f"{selected_table}_recommended_analysis.py",
                mime="text/x-python",
                key=f"dl_ai_py_{sig}",
            )
        with sc_t2:
            st.code(chat_scripts["R"], language="r")
            st.download_button(
                "Download Recommended R (.R)",
                data=chat_scripts["R"].encode("utf-8"),
                file_name=f"{selected_table}_recommended_analysis.R",
                mime="text/plain",
                key=f"dl_ai_r_{sig}",
            )
        with sc_t3:
            st.code(chat_scripts["Power BI (DAX)"], language="dax")
            st.download_button(
                "Download Power BI DAX (.txt)",
                data=chat_scripts["Power BI (DAX)"].encode("utf-8"),
                file_name=f"{selected_table}_recommended_dax.txt",
                mime="text/plain",
                key=f"dl_ai_dax_{sig}",
            )
        with sc_t4:
            st.code(chat_scripts["SQL"], language="sql")
            st.download_button(
                "Download Recommended SQL (.sql)",
                data=chat_scripts["SQL"].encode("utf-8"),
                file_name=f"{selected_table}_recommended_query.sql",
                mime="application/sql",
                key=f"dl_ai_sql_{sig}",
            )

    ctx_summary = (
        f"Table: {selected_table} | Dataset: {c_ds_choice} | Approach: {chat_approach} | Ask: {user_ask_input}\n"
        f"Rows: {len(active_ins_df)} | Columns: {', '.join(map(str, active_ins_df.columns))}\n"
        f"Sample CSV:\n{active_ins_df.head(8).to_csv(index=False)}"
    )
    with st.expander("Copy AI Context Pack"):
        st.code(ctx_summary, language="text")

    ep_c1, ep_c2, ep_c3 = st.columns(3)
    b_url = ep_c1.text_input("OpenAI-compatible Base URL", value="https://api.openai.com/v1", key="cb_url")
    b_key = ep_c2.text_input("API Key (optional)", value="", type="password", key="cb_key")
    b_mod = ep_c3.text_input("Model", value="gpt-4o-mini", key="cb_mod")

    if "studio_chat_msgs" not in st.session_state:
        st.session_state["studio_chat_msgs"] = [
            {
                "role": "assistant",
                "content": (
                    "Ask about your dataset, privacy/noise tradeoffs, or request **Python**, **R**, "
                    "**Power BI (DAX)**, and **SQL** scripts for **People Analytics**, **Data Science**, "
                    "or **Management Consulting (PEST, RICE, BCG, Blue Ocean)**."
                ),
            }
        ]

    for m in st.session_state["studio_chat_msgs"]:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

    u_msg = st.chat_input("Ask a question or request Python, R, Power BI, or SQL code for your ask...")
    if u_msg:
        st.session_state["studio_chat_msgs"].append({"role": "user", "content": u_msg})
        with st.chat_message("user"):
            st.markdown(u_msg)

        if b_key.strip() or ("localhost" in b_url or "127.0.0.1" in b_url):
            try:
                system_guide = (
                    f"{ctx_summary}\n\n"
                    f"Always respect data privacy and provide clear, runnable Python, R, Power BI DAX, and SQL "
                    f"when relevant to {chat_approach} and the user's ask: {user_ask_input}."
                )
                msgs = [{"role": "system", "content": system_guide}] + st.session_state["studio_chat_msgs"]
                reply = _call_openai_chat(b_url, b_key, b_mod, msgs)
            except Exception as err:
                reply = (
                    f"Endpoint fallback ({err}).\n\n"
                    + build_chat_guidance_with_code(
                        prompt=u_msg,
                        approach=chat_approach,
                        user_ask=user_ask_input,
                        df=active_ins_df,
                        table_name=selected_table,
                        sql_prefix=sql_prefix,
                        dataset_label=c_ds_choice,
                        num_col=numeric_cols[0] if numeric_cols else None,
                        cat_col=cat_cols[0] if cat_cols else None,
                    )
                )
        else:
            reply = build_chat_guidance_with_code(
                prompt=u_msg,
                approach=chat_approach,
                user_ask=user_ask_input,
                df=active_ins_df,
                table_name=selected_table,
                sql_prefix=sql_prefix,
                dataset_label=c_ds_choice,
                num_col=numeric_cols[0] if numeric_cols else None,
                cat_col=cat_cols[0] if cat_cols else None,
            )

        st.session_state["studio_chat_msgs"].append({"role": "assistant", "content": reply})
        with st.chat_message("assistant"):
            st.markdown(reply)