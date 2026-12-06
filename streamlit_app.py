from __future__ import annotations

import hashlib
import io
import json
import urllib.error
import urllib.request

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics_engine import extract_discipline_insights, generate_runnable_scripts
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
    sig_raw = f"{len(df)}|{'|'.join(map(str, df.columns))}"
    return hashlib.md5(sig_raw.encode("utf-8")).hexdigest()[:8]


def _build_ai_handoff_pack(df: pd.DataFrame, dataset_label: str, pii_cols: list[str], is_masked: bool) -> str:
    schema_lines = [f"- {col} ({dtype})" for col, dtype in df.dtypes.items()]
    sample_csv = df.head(10).to_csv(index=False)
    privacy_note = (
        "Analyze ONLY the masked dataset below (never ask for raw PII)."
        if is_masked
        else "WARNING: Cleaned raw dataset selected—strip or mask PII before sharing externally."
    )
    return (
        "You are an analytics & management consultant for MAREC Insights.\n"
        f"Active Dataset: {dataset_label}\n"
        f"{privacy_note}\n"
        f"Tracked PII/ID Columns: {', '.join(pii_cols) if pii_cols else 'None'}\n"
        "Schema:\n" + "\n".join(schema_lines) + "\n\n"
        "Sample Rows (CSV):\n" + sample_csv + "\n"
        "Provide insights and recommendations across Management Consulting (PEST, RICE, BCG, Blue Ocean), "
        "People Analytics, and Data Science."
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

    headers = {"Content-Type": "application/json"}
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"

    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def _local_assistant_reply(prompt: str, df: pd.DataFrame, dataset_label: str) -> str:
    q = prompt.lower()
    num_cols = list(df.select_dtypes(include=["number"]).columns)
    parts = [f"[{dataset_label}] {len(df)} rows x {len(df.columns)} columns."]
    for col in num_cols[:3]:
        s = pd.to_numeric(df[col], errors="coerce").dropna()
        if not s.empty:
            parts.append(f"- **{col}**: mean={s.mean():.2f}, min={s.min():.2f}, max={s.max():.2f}")
    if any(k in q for k in ["pest", "rice", "bcg", "blue ocean", "people", "data science", "recommend"]):
        parts.append(
            "- **Guidance**: Use **Cleaned Raw** for local/authorized HR & exact modeling; use **Masked** for AI chatboxes, vendor reviews, and shared dashboards."
        )
    return "\n".join(parts)


st.title("Marec Insights Studio")
st.caption("Clean & Mask Data • Synchronized Cleaned Raw & Masked Views Across Every Tab")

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
    st.header("3. Masking & Noise")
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
    try:
        if uploaded_file.name.lower().endswith(".csv"):
            raw_df = pd.read_csv(uploaded_file)
        else:
            raw_df = pd.read_excel(uploaded_file)
    except Exception as load_err:
        st.error(f"Could not read uploaded file: {load_err}")
        st.stop()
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

sig = _schema_signature(cleaned_df)
suggested_pii = detect_candidate_pii_columns(cleaned_df)

selected_pii = st.multiselect(
    "Select PII / identifier columns to mask or pseudonymize",
    options=list(cleaned_df.columns),
    default=suggested_pii,
    key=f"pii_select_{sig}",
)

numeric_cols = list(cleaned_df.select_dtypes(include=["number"]).columns)
cat_cols = [c for c in cleaned_df.columns if c not in numeric_cols]

selected_noise_cols = (
    st.multiselect(
        "Select numeric columns for Laplace noise",
        options=numeric_cols,
        default=[],
        key=f"noise_select_{sig}",
    )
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
    tab_data,
    tab_insights,
    tab_scripts,
    tab_charts,
    tab_chat,
    tab_reid,
) = st.tabs(
    [
        "Cleaned Raw & Masked Datasets",
        "Consulting, People & DS Insights",
        "Runnable Scripts",
        "Charts & Visuals",
        "AI Chatbox",
        "Crosswalk & Re-ID",
    ]
)

with tab_data:
    left_col, right_col = st.columns(2)
    with left_col:
        st.subheader("Cleaned Raw Dataset")
        st.dataframe(cleaned_df, use_container_width=True, hide_index=True)
        st.download_button(
            label="Download Cleaned Raw CSV (marec_insights_cleaned_raw.csv)",
            data=_to_csv_bytes(cleaned_df),
            file_name="marec_insights_cleaned_raw.csv",
            mime="text/csv",
            key=f"dl_cleaned_raw_{sig}",
        )

    with right_col:
        st.subheader("Masked Dataset (For AI & Sharing)")
        st.dataframe(masked_df, use_container_width=True, hide_index=True)
        btn_a, btn_b = st.columns(2)
        with btn_a:
            st.download_button(
                label="Download Masked CSV (marec_insights_masked_dataset.csv)",
                data=_to_csv_bytes(masked_df),
                file_name="marec_insights_masked_dataset.csv",
                mime="text/csv",
                key=f"dl_masked_ds_{sig}",
            )
        with btn_b:
            if not crosswalk_df.empty:
                st.download_button(
                    label="Download Local Crosswalk CSV",
                    data=_to_csv_bytes(crosswalk_df),
                    file_name="marec_insights_crosswalk.csv",
                    mime="text/csv",
                    key=f"dl_cw_ds_{sig}",
                )

with tab_insights:
    st.subheader("Insights & Recommendations by Dataset")
    ins_c1, ins_c2, ins_c3 = st.columns(3)
    ins_ds_choice = ins_c1.selectbox(
        "Dataset to analyze",
        options=["Masked Dataset", "Cleaned Raw Dataset", "Compare Both"],
        key=f"ins_ds_choice_{sig}",
    )
    sel_num_ins = (
        ins_c2.selectbox("Numeric metric column", options=numeric_cols, key=f"ins_num_{sig}")
        if numeric_cols
        else None
    )
    sel_cat_ins = (
        ins_c3.selectbox("Segment column", options=cat_cols, key=f"ins_cat_{sig}")
        if cat_cols
        else None
    )

    targets_to_run = (
        [("Cleaned Raw Dataset", cleaned_df, False), ("Masked Dataset", masked_df, True)]
        if ins_ds_choice == "Compare Both"
        else [
            (
                ins_ds_choice,
                masked_df if ins_ds_choice == "Masked Dataset" else cleaned_df,
                ins_ds_choice == "Masked Dataset",
            )
        ]
    )

    for ds_name, ds_frame, is_m in targets_to_run:
        st.markdown(f"## {ds_name}")
        discipline_map = extract_discipline_insights(
            active_df=ds_frame,
            dataset_label=ds_name,
            pii_cols=selected_pii,
            num_col=sel_num_ins,
            cat_col=sel_cat_ins,
            is_masked=is_m,
        )
        for section_title, items in discipline_map.items():
            st.markdown(f"### {section_title}")
            st.dataframe(pd.DataFrame(items), use_container_width=True, hide_index=True)

with tab_scripts:
    st.subheader("Runnable Code Scripts for Downloaded CSVs")
    sc1, sc2, sc3 = st.columns(3)
    sc_target = sc1.selectbox(
        "Target dataset file(s)",
        options=["Masked CSV", "Cleaned Raw CSV", "Both CSVs Together"],
        key=f"sc_target_{sig}",
    )
    sc_num = sc2.selectbox(
        "Numeric column",
        options=numeric_cols if numeric_cols else ["overtime_hours"],
        key=f"sc_num_{sig}",
    )
    sc_cat = sc3.selectbox(
        "Category column",
        options=cat_cols if cat_cols else ["department"],
        key=f"sc_cat_{sig}",
    )

    scripts = generate_runnable_scripts(
        target_mode=sc_target,
        pii_cols=selected_pii,
        num_col=sc_num,
        cat_col=sc_cat,
    )
    lang_map = {
        "Python": "python",
        "R": "r",
        "SQL": "sql",
        "Power BI (DAX)": "dax",
    }
    for title, code_str in scripts.items():
        st.markdown(f"### {title}")
        st.code(code_str, language=lang_map.get(title, "text"))

with tab_charts:
    st.subheader("Visual Charts")
    vc0, vc1, vc2 = st.columns(3)
    v_ds_choice = vc0.selectbox(
        "Dataset for charts",
        options=["Masked Dataset", "Cleaned Raw Dataset"],
        key=f"v_ds_choice_{sig}",
    )
    chart_df = masked_df if v_ds_choice == "Masked Dataset" else cleaned_df

    if numeric_cols and cat_cols:
        v_cat = vc1.selectbox("Category", options=cat_cols, key=f"v_cat_{sig}")
        v_num = vc2.selectbox("Numeric metric", options=numeric_cols, key=f"v_num_{sig}")

        plot_df = chart_df[[v_cat, v_num]].copy()
        plot_df[v_cat] = plot_df[v_cat].fillna("Unassigned").astype(str)
        plot_df[v_num] = pd.to_numeric(plot_df[v_num], errors="coerce")

        bar_df = plot_df.groupby(v_cat, as_index=False)[v_num].mean()
        st.plotly_chart(
            px.bar(
                bar_df,
                x=v_cat,
                y=v_num,
                title=f"[{v_ds_choice}] Mean {v_num} by {v_cat}",
                template="plotly_dark",
            ),
            use_container_width=True,
        )
        st.plotly_chart(
            px.box(
                plot_df,
                x=v_cat,
                y=v_num,
                points="all",
                title=f"[{v_ds_choice}] Spread of {v_num} by {v_cat}",
                template="plotly_dark",
            ),
            use_container_width=True,
        )
    elif numeric_cols:
        v_num = vc1.selectbox("Numeric metric", options=numeric_cols, key=f"v_num_only_{sig}")
        st.plotly_chart(
            px.histogram(
                chart_df,
                x=v_num,
                nbins=15,
                title=f"[{v_ds_choice}] Distribution of {v_num}",
                template="plotly_dark",
            ),
            use_container_width=True,
        )
    else:
        st.info("No numeric columns available for charting.")

with tab_chat:
    st.subheader("AI Chatbox")
    chat_ds_choice = st.selectbox(
        "Dataset context for AI Chatbox & Prompt Pack",
        options=["Masked Dataset", "Cleaned Raw Dataset"],
        key=f"chat_ds_choice_{sig}",
    )
    chat_df = masked_df if chat_ds_choice == "Masked Dataset" else cleaned_df
    chat_is_masked = chat_ds_choice == "Masked Dataset"

    if not chat_is_masked:
        st.warning("Cleaned Raw Dataset is selected for AI context. Switch to Masked Dataset for privacy-safe AI sharing.")

    handoff = _build_ai_handoff_pack(chat_df, chat_ds_choice, selected_pii, chat_is_masked)
    with st.expander("View / Copy AI Context & Prompt Pack"):
        st.code(handoff, language="text")
        st.download_button(
            label="Download AI Context Pack (.txt)",
            data=handoff.encode("utf-8"),
            file_name=f"marec_ai_context_{'masked' if chat_is_masked else 'cleaned_raw'}.txt",
            mime="text/plain",
            key=f"dl_ai_pack_{sig}",
        )

    ep1, ep2, ep3 = st.columns(3)
    api_url = ep1.text_input("OpenAI-compatible Base URL", value="https://api.openai.com/v1", key="c_url")
    api_key = ep2.text_input("API Key (optional)", value="", type="password", key="c_key")
    api_model = ep3.text_input("Model", value="gpt-4o-mini", key="c_model")

    if "studio_messages" not in st.session_state:
        st.session_state["studio_messages"] = [
            {
                "role": "assistant",
                "content": "Select Masked Dataset or Cleaned Raw Dataset above, then ask for data insights or PEST, RICE, BCG, and Blue Ocean recommendations.",
            }
        ]

    for m in st.session_state["studio_messages"]:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

    prompt_in = st.chat_input("Ask a question about the selected dataset or next steps...")
    if prompt_in:
        st.session_state["studio_messages"].append({"role": "user", "content": prompt_in})
        with st.chat_message("user"):
            st.markdown(prompt_in)

        if api_key.strip() or ("localhost" in api_url or "127.0.0.1" in api_url):
            try:
                msgs = [{"role": "system", "content": handoff}] + st.session_state["studio_messages"]
                ans = _call_openai_compatible_chat(api_url, api_key, api_model, msgs)
            except Exception as err:
                ans = f"Endpoint fallback ({err}).\n\n" + _local_assistant_reply(prompt_in, chat_df, chat_ds_choice)
        else:
            ans = _local_assistant_reply(prompt_in, chat_df, chat_ds_choice)

        st.session_state["studio_messages"].append({"role": "assistant", "content": ans})
        with st.chat_message("assistant"):
            st.markdown(ans)

with tab_reid:
    st.subheader("Pseudonym Crosswalk & Local Re-Identification")
    if crosswalk_df.empty:
        st.caption("No HMAC pseudonym tokens generated in current settings.")
    else:
        st.dataframe(crosswalk_df, use_container_width=True, hide_index=True)

    cw_upload = st.file_uploader("Upload saved crosswalk CSV to re-identify", type=["csv"], key=f"cw_up_{sig}")
    active_cw = (
        pd.read_csv(cw_upload)
        if cw_upload is not None
        else st.session_state.get("marec_crosswalk_df", pd.DataFrame())
    )
    if st.button("Restore Original Values", key=f"btn_reid_{sig}"):
        restored = reidentify_dataframe(st.session_state["marec_masked_df"], active_cw)
        st.dataframe(restored, use_container_width=True, hide_index=True)
        st.download_button(
            label="Download Re-Identified CSV",
            data=_to_csv_bytes(restored),
            file_name="marec_insights_reidentified.csv",
            mime="text/csv",
            key=f"dl_reid_out_{sig}",
        )