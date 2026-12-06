from __future__ import annotations

import io
import pandas as pd
import streamlit as st

from src.privacy_engine import (
    MaskingReport,
    apply_laplace_noise,
    clean_dataframe,
    detect_candidate_pii_columns,
    pseudonymize_dataframe,
    reidentify_dataframe,
)

st.set_page_config(
    page_title="Marec Insights Studio — Cleaning & Privacy Masking",
    page_icon="🦜",
    layout="wide",
)


def _sample_workforce_data() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "employee_id": ["E-101", "E-102", "E-103", "E-104", "E-105", "E-102"],
            "full_name": [
                "  Elena Morales ",
                "Marcus Vance",
                "Priya Nair",
                "Devon Brooks",
                "Hannah Kim",
                "Marcus Vance",
            ],
            "email": [
                "elena.morales@example.com",
                "mvance@example.com",
                "priya.nair@example.com",
                "dbrooks@example.com",
                "hkim@example.com",
                "mvance@example.com",
            ],
            "phone": [
                "(702) 555-0142",
                "702-555-0188",
                "(702) 555-0193",
                "702.555.0129",
                "(702) 555-0174",
                "702-555-0188",
            ],
            "department": ["Banquets", "Housekeeping", "Front Desk", "Banquets", "Culinary", "Housekeeping"],
            "overtime_hours": [6.5, 11.0, 2.0, 8.5, 4.0, 11.0],
            "hourly_rate": [24.5, 21.0, 22.75, 25.0, 26.5, 21.0],
        }
    )


def _to_csv_bytes(df: pd.DataFrame) -> bytes:
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8")


st.title("Marec Insights Studio")
st.caption("Data Cleaning, PII Pseudonymization & Privacy Masking for Analytics Workflows")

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

tab_preview, tab_crosswalk, tab_reid = st.tabs(
    ["Masked Dataset & Export", "Pseudonym Crosswalk", "Local Re-Identification"]
)

with tab_preview:
    st.subheader("Protected Output Preview")
    st.dataframe(masked_df, use_container_width=True, hide_index=True)

    col_dl1, col_dl2 = st.columns(2)
    with col_dl1:
        st.download_button(
            label="Download Protected CSV",
            data=_to_csv_bytes(masked_df),
            file_name="marec_insights_protected_dataset.csv",
            mime="text/csv",
        )
    with col_dl2:
        if not crosswalk_df.empty:
            st.download_button(
                label="Download Crosswalk Map (Keep Local/Restricted)",
                data=_to_csv_bytes(crosswalk_df),
                file_name="marec_insights_crosswalk.csv",
                mime="text/csv",
            )

with tab_crosswalk:
    st.subheader("Token-to-Value Crosswalk")
    if crosswalk_df.empty:
        st.caption("No HMAC pseudonym tokens generated in the current configuration.")
    else:
        st.warning("Store crosswalk files separately from shared or AI-processed datasets.")
        st.dataframe(
            crosswalk_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "token": st.column_config.TextColumn("Token", width="medium"),
                "column_name": st.column_config.TextColumn("Source Column", width="medium"),
                "original_value": st.column_config.TextColumn("Original Value", width="large"),
            },
        )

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
        st.dataframe(restored_df, use_container_width=True, hide_index=True)
        st.download_button(
            label="Download Re-Identified CSV",
            data=_to_csv_bytes(restored_df),
            file_name="marec_insights_reidentified.csv",
            mime="text/csv",
            key="dl_reidentified",
        )