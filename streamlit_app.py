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
from src.dev_consulting_studio import generate_dev_artifacts
from src.etl_privacy_engine import (
    build_sanitized_fake_data,
    clean_and_score_table,
    load_sources_from_upload,
)
from src.marec_methodology import ENGAGEMENT_PHASES, build_five_phase_execution_pack, build_phase_tooling_table

st.set_page_config(
    page_title="MAREC Insights — Enterprise ETL, PDF & Decision Intelligence Studio",
    page_icon="🛡️",
    layout="wide",
)

st.markdown(
    """
    <style>
    .marec-banner {
        background: linear-gradient(135deg, #09152E 0%, #0F2347 100%);
        border: 1px solid #1E3A6E;
        border-radius: 12px;
        padding: 1.1rem 1.4rem;
        margin-bottom: 1rem;
    }
    .marec-kicker {
        color: #22D3EE;
        font-family: monospace;
        font-size: 0.85rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        margin-bottom: 0.35rem;
    }
    .marec-sub {
        color: #E2E8F0;
        font-size: 0.98rem;
        line-height: 1.5;
        margin: 0;
    }
    .phase-card {
        background-color: #0D1B38;
        border: 1px solid #1E3A6E;
        border-radius: 10px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.65rem;
    }
    .phase-title {
        color: #F8FAFC;
        font-weight: 700;
        font-size: 1.02rem;
        margin-bottom: 0.45rem;
    }
    .phase-badge {
        display: inline-block;
        background-color: #22D3EE;
        color: #061021;
        font-weight: 800;
        border-radius: 999px;
        padding: 0.08rem 0.55rem;
        margin-right: 0.45rem;
        font-size: 0.85rem;
    }
    .track-line {
        border-left: 3px solid #22D3EE;
        padding-left: 0.65rem;
        margin: 0.25rem 0;
        color: #CBD5E1;
        font-size: 0.88rem;
    }
    .track-tools { color: #67E8F9; font-size: 0.84rem; margin-top: 0.35rem; font-weight: 600; }
    .track-label {
        color: #F8FAFC;
        font-weight: 700;
        font-family: monospace;
        display: inline-block;
        min-width: 145px;
    }
    </style>
    """,
    unsafe_allow_html=True,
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
    st.subheader("🔒 Privacy & AI Safety Brief")
    st.markdown(f"**Current Noise Injection:** `{noise_pct}%`")
    st.caption(
        "Applies randomized mathematical fuzzing to quantitative columns while structuring "
        "unstructured text logs and parsing PDFs. Monitor accuracy and drift, with human approval."
    )

    with st.expander("🧭 How a MAREC Engagement Works", expanded=False):
        st.caption(
            "HR analytics measures what is happening, people analytics explains why, "
            "and management consulting turns both into a decision."
        )
        st.markdown("### 5-Phase Blueprint & Tooling Matrix (Python, R Programming, Power BI, Tableau)")
    st.dataframe(exec_pack["blueprint_df"], use_container_width=True, hide_index=True)
    for p in ENGAGEMENT_PHASES:
            st.markdown(f"**{p['phase_num']}. {p['title']}**")
            st.caption(f"• HR: {p['hr_analytics']}\n• People: {p['people_analytics']}\n• Consulting: {p['consulting']}")

st.title("🛡️ MAREC Insights — Enterprise ETL, PDF & Decision Studio")
st.markdown(
    """
    <div class="marec-banner">
        <div class="marec-kicker">How an engagement works · Revenue up, labor down. This is the goal.</div>
        <p class="marec-sub">
            <strong>HR analytics</strong> measures what is happening, <strong>people analytics</strong> explains why,
            and <strong>management consulting</strong> turns both into a decision. Every phase uses all three—backed by
            automated ETL, privacy-safe synthetic data, and runnable Python, R, Power BI, and SQL artifacts.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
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

st.markdown(f"## 📋 1. Data Health Scorecard (HR Analytics Baseline): `{selected_table}`")
h1, h2, h3, h4 = st.columns(4)
h1.metric("Completeness", f"{scorecard.completeness_pct}%")
h2.metric("Missing Values", scorecard.missing_values)
h3.metric("Duplicate Rows", scorecard.duplicate_rows)
h4.metric("PII Risk Columns", scorecard.pii_risk_columns)

st.markdown(f"## 2. Comparative Review: `{selected_table}` ({len(cleaned_df)} rows, {len(cleaned_df.columns)} cols)")
comp_l, comp_r = st.columns(2)
with comp_l:
    st.markdown("### 🧹 Cleaned & Structured Real Data")
    st.download_button(
        f"Download Cleaned Real CSV ({selected_table})",
        data=_csv_bytes(cleaned_df),
        file_name=f"{selected_table}_cleaned_real.csv",
        mime="text/csv",
        use_container_width=True,
        key=f"dl_real_{sig}",
    )
    st.dataframe(cleaned_df, use_container_width=True, hide_index=True)

with comp_r:
    st.markdown("### 🔒 Sanitized Fake Data")
    st.download_button(
        f"Download Sanitized Fake CSV ({noise_pct}% Noise)",
        data=_csv_bytes(sanitized_df),
        file_name=f"{selected_table}_sanitized_fake_{noise_pct}pct.csv",
        mime="text/csv",
        use_container_width=True,
        key=f"dl_fake_{sig}",
    )
    st.dataframe(sanitized_df, use_container_width=True, hide_index=True)

numeric_cols = list(cleaned_df.select_dtypes(include=["number"]).columns)
cat_cols = [c for c in cleaned_df.columns if c not in numeric_cols]

st.markdown(f"## 3. Visual Comparative Distributions (`{selected_table}`)")
if numeric_cols:
    num_choice = st.selectbox("Select Numeric Feature to Compare Distribution:", options=numeric_cols, key=f"dist_num_{sig}")
    v_left, v_right = st.columns(2)

    with v_left:
        st.markdown(f"**Cleaned Real Data:** `{num_choice}`")
        fig_real = px.bar(cleaned_df.reset_index(), x="index", y=num_choice, template="plotly_dark")
        fig_real.update_layout(xaxis_title="Row Index", yaxis_title=num_choice, showlegend=False)
        st.plotly_chart(fig_real, use_container_width=True)

    with v_right:
        st.markdown(f"**Sanitized Fake Data (Noise: {noise_pct}%):** `{num_choice}`")
        fig_fake = px.bar(sanitized_df.reset_index(), x="index", y=num_choice, template="plotly_dark")
        fig_fake.update_layout(xaxis_title="Row Index", yaxis_title=num_choice, showlegend=False)
        st.plotly_chart(fig_fake, use_container_width=True)
else:
    st.info("No numeric columns detected in this source for bar distribution comparison.")

with st.expander("🛡️ Deep Dive: Differential Privacy, Drift & Unstructured Parsing"):
    st.write(f"- **Detected PII / Identifier Columns:** {', '.join(scorecard.pii_column_names) if scorecard.pii_column_names else 'None detected'}")
    st.write(f"- **Laplace Noise Percentage:** {noise_pct}% applied to numeric columns in the Sanitized Fake dataset.")
    st.write(f"- **Unstructured Text Parsing:** {'Enabled' if parse_text_cols else 'Disabled'}.")
    st.write("- **Human-in-the-Loop Governance:** Monitor accuracy and drift, with human approval before executing operational changes.")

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
st.markdown("## 5. MAREC 5-Phase Engagement & AI Decision Workbench")

m_col1, m_col2, m_col3 = st.columns(3)
c_ds_choice = m_col1.selectbox("Active Dataset Lens:", ["Sanitized Fake Data", "Cleaned Real Data"], key=f"c_ds_{sig}")
active_metric = m_col2.selectbox("Primary KPI Metric (Define Once):", options=numeric_cols if numeric_cols else [None], key=f"m_kpi_{sig}")
active_segment = m_col3.selectbox("Workforce / Business Segment:", options=cat_cols if cat_cols else [None], key=f"m_seg_{sig}")

active_ins_df = sanitized_df if c_ds_choice == "Sanitized Fake Data" else cleaned_df

f_col1, f_col2 = st.columns([1, 2])
decision_owner = f_col1.text_input("Decision Owner (Phase 1)", value="Operations & People Leadership", key=f"own_{sig}")
hypothesis_input = f_col2.text_input(
    "Testable Hypothesis (Phase 1)",
    value=f"Differences in {active_metric or 'performance'} across {active_segment or 'segments'} reflect operational bottlenecks rather than random noise.",
    key=f"hyp_{sig}",
)

r_col1, r_col2, r_col3, r_col4 = st.columns(4)
r_reach = r_col1.number_input("Phase 4 RICE Reach", min_value=1, value=max(len(active_ins_df), 10), key=f"r_reach_{sig}")
r_impact = r_col2.selectbox("Phase 4 RICE Impact", [0.25, 0.5, 1.0, 2.0, 3.0], index=3, key=f"r_imp_{sig}")
r_conf = r_col3.slider("Phase 4 RICE Confidence (%)", min_value=10, max_value=100, value=80, step=5, key=f"r_conf_{sig}")
r_eff = r_col4.number_input("Phase 4 RICE Effort (wks)", min_value=0.25, value=2.0, step=0.25, key=f"r_eff_{sig}")

exec_pack = build_five_phase_execution_pack(
    df=active_ins_df,
    dataset_label=c_ds_choice,
    table_name=selected_table,
    noise_pct=float(noise_pct),
    num_col=active_metric,
    cat_col=active_segment,
    decision_owner=decision_owner,
    hypothesis_text=hypothesis_input,
    reach=int(r_reach),
    impact=float(r_impact),
    confidence_pct=int(r_conf),
    effort_weeks=float(r_eff),
)

(
    tab_phases,
    tab_p12,
    tab_p3,
    tab_p45,
    tab_ai_studio,
) = st.tabs(
    [
        "🧭 5-Phase Engagement Blueprint",
        "1–2: Frame & Baseline (PESTEL/SWOT/5 Forces)",
        "3: Diagnose (Hypothesis, VRIN, BCG, Blue Ocean)",
        "4–5: Decide & Act (RICE, Fairness, Monitor)",
        "🤖 AI Chatbox & Code Advisor",
    ]
)

with tab_phases:
    st.download_button(
        "Download Complete 5-Phase Diagnostic Report (.md)",
        data=str(exec_pack["md_report"]).encode("utf-8"),
        file_name=f"marec_5phase_diagnostic_{selected_table}.md",
        mime="text/markdown",
        key=f"dl_5p_{sig}",
    )
    st.markdown("### 5-Phase Blueprint & Tooling Matrix (Python, R Programming, Power BI, Tableau)")
    st.dataframe(exec_pack["blueprint_df"], use_container_width=True, hide_index=True)
    for p in ENGAGEMENT_PHASES:
        t = p["tools"]
        st.markdown(
            f"""
            <div class="phase-card">
                <div class="phase-title"><span class="phase-badge">{p['phase_num']}</span>{p['title']}</div>
                <div class="track-line"><span class="track-label">HR Analytics</span>{p['hr_analytics']}</div>
                <div class="track-line"><span class="track-label">People Analytics</span>{p['people_analytics']}</div>
                <div class="track-line"><span class="track-label">Consulting</span>{p['consulting']}</div>
                <div class="track-tools">Tools (Python · R Programming · Power BI · Tableau): {p['tools']}</div>
                <div class="track-line"><span class="track-label">Python</span>{t['Python']}</div>
                <div class="track-line"><span class="track-label">R Programming</span>{t['R']}</div>
                <div class="track-line"><span class="track-label">Power BI</span>{t['Power BI']}</div>
                <div class="track-line"><span class="track-label">Tableau</span>{t['Tableau']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    st.markdown("### 5-Phase Data Science & BI Tooling Matrix (Python, R, Power BI & Tableau)")
    st.dataframe(exec_pack["tooling_df"], use_container_width=True, hide_index=True)

with tab_p12:
    st.markdown("### Phase 1: Frame the Decision")
    st.dataframe(exec_pack["phase_1_df"], use_container_width=True, hide_index=True)
    st.markdown("### Phase 2: Baseline & Environment (PESTEL, SWOT & Porter's Five Forces)")
    st.dataframe(exec_pack["phase_2_df"], use_container_width=True, hide_index=True)

with tab_p3:
    st.markdown("### Phase 3: Diagnose — Benchmarks, Hypothesis Testing, VRIN & Blue Ocean")
    st.dataframe(exec_pack["phase_3_df"], use_container_width=True, hide_index=True)
    st.markdown("### BCG Matrix Positioning")
    if not exec_pack["bcg_df"].empty:
        st.dataframe(exec_pack["bcg_df"], use_container_width=True, hide_index=True)
    else:
        st.caption("Select both a segment and numeric KPI above to populate the BCG Matrix.")

with tab_p45:
    p_m1, p_m2, p_m3 = st.columns(3)
    p_m1.metric("Phase 4 RICE Score", exec_pack["rice_score"])
    p_m2.metric("Leading Segment", exec_pack["top_seg"])
    p_m3.metric("High-to-Low Spread", f"{exec_pack['spread_ratio']}x")

    st.markdown("### Phase 4: Decide (Cost/Benefit, Fairness Check & RICE Plan)")
    st.dataframe(exec_pack["phase_4_df"], use_container_width=True, hide_index=True)
    st.markdown("### Phase 5: Act & Monitor (Scorecard, Accuracy/Drift & Human Approval)")
    st.dataframe(exec_pack["phase_5_df"], use_container_width=True, hide_index=True)

with tab_ai_studio:
    st.markdown("### AI Chatbox & Code Advisor (HR Analytics · People Analytics · Data Science · Consulting)")
    st.caption(
        "Combines privacy-safe Sanitized Fake Data context with runnable Python, R, Power BI (DAX), "
        "and SQL scripts tailored to your active engagement phase and analytical ask."
    )

    a_col1, a_col2, a_col3 = st.columns([1.2, 1.2, 1.6])
    chat_approach = a_col1.selectbox(
        "Discipline Lens",
        [
            "Full MAREC Integrated Approach",
            "HR Analytics (What is happening)",
            "People Analytics (Why it happens)",
            "Data Science (Hypothesis, Noise & Drift)",
            "Management Consulting (Turn into a decision)",
        ],
        key=f"chat_app_{sig}",
    )
    phase_focus = a_col2.selectbox(
        "Engagement Phase",
        [
            "1. Frame the decision",
            "2. Baseline and environment",
            "3. Diagnose",
            "4. Decide",
            "5. Act and monitor",
        ],
        index=2,
        key=f"chat_ph_{sig}",
    )
    user_ask_input = a_col3.text_input(
        "Your Ask / Decision Objective",
        value=hypothesis_input,
        key=f"chat_ask_{sig}",
    )

    chat_scripts = generate_discipline_scripts(
        approach=chat_approach,
        phase_focus=phase_focus,
        user_ask=user_ask_input,
        table_name=selected_table,
        sql_prefix=sql_prefix,
        dataset_label=c_ds_choice,
        num_col=active_metric,
        cat_col=active_segment,
        columns=list(cleaned_df.columns),
    )

    with st.expander("⚡ Recommended Python, R, Power BI (DAX) & SQL Scripts for Your Ask", expanded=True):
        sc_t1, sc_t2, sc_t3, sc_t4 = st.tabs(["Python", "R", "Power BI (DAX)", "SQL"])
        with sc_t1:
            st.code(chat_scripts["Python"], language="python")
            st.download_button(
                "Download Python (.py)",
                data=chat_scripts["Python"].encode("utf-8"),
                file_name=f"{selected_table}_marec_analysis.py",
                mime="text/x-python",
                key=f"dl_ai_py_{sig}",
            )
        with sc_t2:
            st.code(chat_scripts["R"], language="r")
            st.download_button(
                "Download R (.R)",
                data=chat_scripts["R"].encode("utf-8"),
                file_name=f"{selected_table}_marec_analysis.R",
                mime="text/plain",
                key=f"dl_ai_r_{sig}",
            )
        with sc_t3:
            st.code(chat_scripts["Power BI (DAX)"], language="dax")
            st.download_button(
                "Download Power BI DAX (.txt)",
                data=chat_scripts["Power BI (DAX)"].encode("utf-8"),
                file_name=f"{selected_table}_marec_dax.txt",
                mime="text/plain",
                key=f"dl_ai_dax_{sig}",
            )
        with sc_t4:
            st.code(chat_scripts["SQL"], language="sql")
            st.download_button(
                "Download SQL (.sql)",
                data=chat_scripts["SQL"].encode("utf-8"),
                file_name=f"{selected_table}_marec_query.sql",
                mime="application/sql",
                key=f"dl_ai_sql_{sig}",
            )

    ctx_summary = (
        f"MAREC Insights Context | Table: {selected_table} | Dataset: {c_ds_choice} | "
        f"Lens: {chat_approach} | Phase: {phase_focus} | Owner: {decision_owner} | Ask: {user_ask_input}\n"
        f"Rows: {len(active_ins_df)} | Columns: {', '.join(map(str, active_ins_df.columns))}\n"
        f"Sample CSV:\n{active_ins_df.head(8).to_csv(index=False)}"
    )

    ep_c1, ep_c2, ep_c3 = st.columns(3)
    b_url = ep_c1.text_input("OpenAI-compatible Base URL", value="https://api.openai.com/v1", key="cb_url")
    b_key = ep_c2.text_input("API Key (optional)", value="", type="password", key="cb_key")
    b_mod = ep_c3.text_input("Model", value="gpt-4o-mini", key="cb_mod")

    if "studio_chat_msgs" not in st.session_state:
        st.session_state["studio_chat_msgs"] = [
            {
                "role": "assistant",
                "content": (
                    "Ask a question across **HR Analytics** (what is happening), **People Analytics** (why), "
                    "**Data Science**, or **Management Consulting** (turning findings into a decision)—and get "
                    "tailored **Python**, **R**, **Power BI (DAX)**, and **SQL** scripts."
                ),
            }
        ]

    for m in st.session_state["studio_chat_msgs"]:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

    u_msg = st.chat_input("Ask about any phase, hypothesis, fairness check, or request Python/R/Power BI/SQL scripts...")
    if u_msg:
        st.session_state["studio_chat_msgs"].append({"role": "user", "content": u_msg})
        with st.chat_message("user"):
            st.markdown(u_msg)

        if b_key.strip() or ("localhost" in b_url or "127.0.0.1" in b_url):
            try:
                system_guide = (
                    f"{ctx_summary}\n\n"
                    "Follow the MAREC Insights 5-Phase Engagement methodology: HR Analytics measures what is happening, "
                    "People Analytics explains why (hypothesis testing, signal vs noise, fairness checks, accuracy/drift with human approval), "
                    "and Management Consulting turns both into a decision (PESTEL, SWOT, Porter's Five Forces, VRIN, BCG Matrix, Blue Ocean, RICE). "
                    "Provide runnable Python, R, Power BI DAX, and SQL code tailored to the user's ask."
                )
                msgs = [{"role": "system", "content": system_guide}] + st.session_state["studio_chat_msgs"]
                reply = _call_openai_chat(b_url, b_key, b_mod, msgs)
            except Exception as err:
                reply = (
                    f"Endpoint fallback ({err}).\n\n"
                    + build_chat_guidance_with_code(
                        prompt=u_msg,
                        approach=chat_approach,
                        phase_focus=phase_focus,
                        user_ask=user_ask_input,
                        df=active_ins_df,
                        table_name=selected_table,
                        sql_prefix=sql_prefix,
                        dataset_label=c_ds_choice,
                        num_col=active_metric,
                        cat_col=active_segment,
                    )
                )
        else:
            reply = build_chat_guidance_with_code(
                prompt=u_msg,
                approach=chat_approach,
                phase_focus=phase_focus,
                user_ask=user_ask_input,
                df=active_ins_df,
                table_name=selected_table,
                sql_prefix=sql_prefix,
                dataset_label=c_ds_choice,
                num_col=active_metric,
                cat_col=active_segment,
            )

        st.session_state["studio_chat_msgs"].append({"role": "assistant", "content": reply})
        with st.chat_message("assistant"):
            st.markdown(reply)