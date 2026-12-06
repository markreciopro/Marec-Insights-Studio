from __future__ import annotations

import io
import json
import urllib.error
import urllib.request

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics_scripts import build_insights_and_recommendations, generate_code_snippets
from src.privacy_engine import (
    MaskingReport,
    apply_laplace_noise,
    clean_dataframe,
    detect_candidate_pii_columns,
    pseudonymize_dataframe,
    reidentify_dataframe,
)

st.set_page_config(
    page_title="Marec Insights Studio — Cleaning, Masking & AI Analytics",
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


def _build_ai_handoff_pack(masked_df: pd.DataFrame, pii_cols: list[str]) -> str:
    schema_lines = [f"- {col} ({dtype})" for col, dtype in masked_df.dtypes.items()]
    sample_csv = masked_df.head(10).to_csv(index=False)
    return (
        "You are an analytics & management consultant for MAREC Insights.\n"
        "Analyze ONLY the pseudonymized/masked dataset below (never ask for raw PII).\n"
        f"Masked/Protected Columns: {', '.join(pii_cols) if pii_cols else 'None'}\n"
        "Schema:\n" + "\n".join(schema_lines) + "\n\n"
        "Sample Rows (CSV):\n" + sample_csv + "\n"
        "Provide concise insights and recommendations using PEST, RICE, BCG, and Blue Ocean (ERRC)."
    )


def _call_openai_compatible_chat(
    endpoint_url: str,
    api_key: str,
    model_name: str,
    messages: list[dict],
) -> str:
    url = endpoint_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url = f"{url}/chat/completions"

    payload = json.dumps(
        {
            "model": model_name,
            "messages": messages,
            "temperature": 0.3,
        }
    ).encode("utf-8")

    headers = {
        "Content-Type": "application/json",
    }
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"

    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def _local_data_assistant_reply(prompt: str, masked_df: pd.DataFrame) -> str:
    q = prompt.lower()
    num_cols = list(masked_df.select_dtypes(include=["number"]).columns)
    lines = [f"Dataset summary: {len(masked_df)} rows × {len(masked_df.columns)} columns."]

    if num_cols:
        for col in num_cols[:3]:
            s = masked_df[col].dropna()
            if not s.empty:
                lines.append(
                    f"• **{col}**: mean={s.mean():.2f}, min={s.min():.2f}, max={s.max():.2f}, sum={s.sum():.2f}"
                )

    if any(k in q for k in ["pest", "rice", "bcg", "blue ocean", "recommend", "strategy"]):
        lines.append(
            "• **Consulting lens**: Prioritize high-impact, low-effort operational fixes first (RICE), "
            "protect high-yield core segments while trimming peak overtime (BCG), adapt to wage/tech shifts (PEST), "
            "and cross-train flex capacity (Blue Ocean)."
        )
    else:
        lines.append(
            "• Tip: Connect an AI endpoint in the **AI Chatbox** tab for generative responses, or copy the **AI Ready Context Pack** into ChatGPT, Gemini, or Claude."
        )
    return "\n".join(lines)


st.title("Marec Insights Studio")
st.caption("Cleaning, PII Masking & Re-ID, AI-Ready Exports, Charts, Insights & Multi-Language Code")

with st.sidebar:
    st.header("1. Data Source")
    uploaded_file = st.file_uploader("Upload CSV or Excel", type=["csv", "xlsx"])
    use_sample = st.toggle("Use sample hospitality workforce dataset", value=uploaded_file is None)

    st.divider()
    st.header("2. Cleaning Rules")
    trim_strings = st.checkbox("Trim & collapse whitespace", value=True)
    standardize_nulls = st.checkbox("Normalize NA / NULL / empty tokens", value=True)
    drop_duplicates = st.checkbox("Remove exact duplicate rows", value=True)

    st.divider()
    st.header("3. Masking & Differential Privacy")
    mask_mode = st.selectbox(
        "PII transformation mode",
        ["Pseudonymize (HMAC Token)", "Partial Mask", "Full Redact"],
    )
    salt_key = st.text_input(
        "Session HMAC Salt (keep private for re-ID)",
        value="marec-local-salt-2026",
        type="password",
    )
    token_prefix = st.text_input("Token prefix", value="MRC")

    add_noise = st.checkbox("Add Laplace noise to numeric columns", value=False)
    epsilon = st.slider("Privacy budget (epsilon)", min_value=0.1, max_value=5.0, value=1.0, step=0.1)
    sensitivity = st.number_input("Query sensitivity", min_value=0.1, value=1.0, step=0.5)

raw_df: pd.DataFrame | None = None
if uploaded_file is not None:
    if uploaded_file.name.lower().endswith(".csv"):
        raw_df = pd.read_csv(uploaded_file)
    else:
        raw_df = pd.read_excel(uploaded_file)
elif use_sample:
    raw_df = _sample_workforce_data()

if raw_df is None or raw_df.empty:
    st.info("Upload a CSV/XLSX file or enable the sample dataset in the sidebar to begin.")
    st.stop()

cleaned_df, dup_count = clean_dataframe(
    raw_df,
    trim_strings=trim_strings,
    standardize_nulls=standardize_nulls,
    drop_exact_duplicates=drop_duplicates,
)

suggested_pii = detect_candidate_pii_columns(cleaned_df)
selected_pii = st.multiselect(
    "Select PII / identifier columns to mask or pseudonymize",
    options=list(cleaned_df.columns),
    default=suggested_pii,
)

numeric_cols = list(cleaned_df.select_dtypes(include=["number"]).columns)
selected_noise_cols = (
    st.multiselect("Select numeric columns for Laplace noise", options=numeric_cols, default=[])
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

m1, m2, m3, m4 = st.columns(4)
m1.metric("Rows In", report.rows_in)
m2.metric("Rows Out", report.rows_out)
m3.metric("Duplicates Removed", report.duplicates_removed)
m4.metric("PII Columns Masked", len(report.pii_columns_processed))

(
    tab_datasets,
    tab_charts,
    tab_insights,
    tab_ai_chat,
    tab_code,
    tab_crosswalk,
    tab_reid,
) = st.tabs(
    [
        "Cleaned & Masked Downloads",
        "Charts & Visuals",
        "Insights & Recommendations",
        "AI Chatbox & Prompt Pack",
        "Python / R / DAX / SQL",
        "Pseudonym Crosswalk",
        "Local Re-Identification",
    ]
)

with tab_datasets:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Cleaned Dataset (Pre-Masking)")
        st.dataframe(cleaned_df, width="stretch", hide_index=True)
        st.download_button(
            label="Download Cleaned Dataset CSV",
            data=_to_csv_bytes(cleaned_df),
            file_name="marec_insights_cleaned_dataset.csv",
            mime="text/csv",
            key="dl_cleaned_csv",
        )
    with c2:
        st.subheader("Masked Dataset (Safe for AI & Sharing)")
        st.dataframe(masked_df, width="stretch", hide_index=True)
        d_left, d_right = st.columns(2)
        with d_left:
            st.download_button(
                label="Download Masked AI Dataset CSV",
                data=_to_csv_bytes(masked_df),
                file_name="marec_insights_masked_ai_dataset.csv",
                mime="text/csv",
                key="dl_masked_csv",
            )
        with d_right:
            if not crosswalk_df.empty:
                st.download_button(
                    label="Download Crosswalk CSV (Local Only)",
                    data=_to_csv_bytes(crosswalk_df),
                    file_name="marec_insights_crosswalk.csv",
                    mime="text/csv",
                    key="dl_crosswalk_csv",
                )

with tab_charts:
    st.subheader("Interactive Dataset Visualizations")
    cat_options = [c for c in masked_df.columns if c not in numeric_cols]
    if numeric_cols and cat_options:
        ch_col1, ch_col2 = st.columns(2)
        selected_cat = ch_col1.selectbox("Group / Category column", options=cat_options, index=0)
        selected_num = ch_col2.selectbox("Numeric metric column", options=numeric_cols, index=0)

        agg_df = (
            masked_df.groupby(selected_cat, dropna=False)[selected_num]
            .agg(["mean", "sum", "count"])
            .reset_index()
        )
        fig_bar = px.bar(
            agg_df,
            x=selected_cat,
            y="mean",
            title=f"Average {selected_num} by {selected_cat}",
            template="plotly_dark",
        )
        st.plotly_chart(fig_bar, width="stretch")

        fig_box = px.box(
            masked_df,
            x=selected_cat,
            y=selected_num,
            points="all",
            title=f"Distribution & Spread of {selected_num} across {selected_cat}",
            template="plotly_dark",
        )
        st.plotly_chart(fig_box, width="stretch")
    elif numeric_cols:
        selected_num = st.selectbox("Numeric metric column", options=numeric_cols, index=0)
        fig_hist = px.histogram(
            masked_df,
            x=selected_num,
            nbins=15,
            title=f"Distribution of {selected_num}",
            template="plotly_dark",
        )
        st.plotly_chart(fig_hist, width="stretch")
    else:
        st.info("No numeric columns detected for plotting.")

with tab_insights:
    st.subheader("Key Insights & Consulting Recommendations")
    recs = build_insights_and_recommendations(cleaned_df, masked_df, selected_pii)
    st.dataframe(pd.DataFrame(recs), width="stretch", hide_index=True)

with tab_ai_chat:
    st.subheader("AI Chatbox (Uses Masked Dataset Only)")
    st.caption(
        "Paste the AI Handoff Pack into any external AI chatbox, or configure an OpenAI-compatible API endpoint/key below."
    )

    handoff_text = _build_ai_handoff_pack(masked_df, selected_pii)
    with st.expander("Copy AI-Ready Masked Context & Prompt Pack"):
        st.code(handoff_text, language="text")

    cfg1, cfg2, cfg3 = st.columns(3)
    api_endpoint = cfg1.text_input(
        "API Base URL (optional)",
        value="https://api.openai.com/v1",
        key="ai_endpoint",
    )
    api_key = cfg2.text_input("API Key (optional)", value="", type="password", key="ai_key")
    model_name = cfg3.text_input("Model Name", value="gpt-4o-mini", key="ai_model")

    if "marec_chat_history" not in st.session_state:
        st.session_state["marec_chat_history"] = [
            {
                "role": "assistant",
                "content": "Ask me about trends in your masked dataset, or ask for PEST, RICE, BCG, or Blue Ocean recommendations.",
            }
        ]

    for msg in st.session_state["marec_chat_history"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_prompt = st.chat_input("Ask a question about the masked dataset or consulting strategy...")
    if user_prompt:
        st.session_state["marec_chat_history"].append({"role": "user", "content": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)

        if api_key.strip() or ("localhost" in api_endpoint or "127.0.0.1" in api_endpoint):
            try:
                api_messages = [
                    {
                        "role": "system",
                        "content": f"You are a MAREC Insights analytics consultant. Masked schema & sample:\n{handoff_text}",
                    }
                ] + st.session_state["marec_chat_history"]
                reply = _call_openai_compatible_chat(api_endpoint, api_key, model_name, api_messages)
            except (urllib.error.URLError, KeyError, TimeoutError, Exception) as exc:
                reply = f"API call fallback ({exc}).\n\n" + _local_data_assistant_reply(user_prompt, masked_df)
        else:
            reply = _local_data_assistant_reply(user_prompt, masked_df)

        st.session_state["marec_chat_history"].append({"role": "assistant", "content": reply})
        with st.chat_message("assistant"):
            st.markdown(reply)

with tab_code:
    st.subheader("Generated Code Scripts: Python, R, Power BI (DAX) & SQL")
    cat_cols_for_code = [c for c in masked_df.columns if c not in numeric_cols]
    c_sel1, c_sel2 = st.columns(2)
    code_num = c_sel1.selectbox(
        "Target numeric column for scripts",
        options=numeric_cols if numeric_cols else ["overtime_hours"],
        key="code_num_col",
    )
    code_cat = c_sel2.selectbox(
        "Target grouping column for scripts",
        options=cat_cols_for_code if cat_cols_for_code else ["department"],
        key="code_cat_col",
    )

    snippets = generate_code_snippets(masked_df, selected_pii, code_num, code_cat)
    for lang, snippet in snippets.items():
        st.markdown(f"### {lang}")
        lang_tag = {
            "Python": "python",
            "R": "r",
            "Power BI (DAX)": "dax",
            "SQL": "sql",
        }.get(lang, "text")
        st.code(snippet, language=lang_tag)

with tab_crosswalk:
    st.subheader("Token-to-Value Crosswalk")
    if crosswalk_df.empty:
        st.caption("No HMAC pseudonym tokens generated in the current configuration.")
    else:
        st.warning("Store crosswalk files separately from shared or AI-processed datasets.")
        st.dataframe(crosswalk_df, width="stretch", hide_index=True)

with tab_reid:
    st.subheader("Re-Identify Protected Dataset")
    reid_crosswalk_file = st.file_uploader(
        "Upload saved crosswalk CSV (or use current session crosswalk)",
        type=["csv"],
        key="reid_crosswalk_uploader",
    )
    active_crosswalk = (
        pd.read_csv(reid_crosswalk_file)
        if reid_crosswalk_file is not None
        else st.session_state.get("marec_crosswalk_df", pd.DataFrame())
    )

    if st.button("Restore Original Values"):
        restored_df = reidentify_dataframe(st.session_state["marec_masked_df"], active_crosswalk)
        st.dataframe(restored_df, width="stretch", hide_index=True)
        st.download_button(
            label="Download Re-Identified CSV",
            data=_to_csv_bytes(restored_df),
            file_name="marec_insights_reidentified.csv",
            mime="text/csv",
            key="dl_reidentified",
        )