from io import BytesIO
import pandas as pd
import streamlit as st
from marec_privacy_engine import DEFAULT_PII_COLS, prepare_clean_and_masked_views
from marec_code_export import render_code_exporter

st.set_page_config(page_title="Marec Insights Studio — Match Proof", layout="wide")

st.title("Marec Insights Studio")
st.caption("Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal.")

with st.sidebar:
    st.markdown("**Mark Anthony Recio, MBA**")
    st.markdown("mark.recio@marec.site · (702) 695-8470")
    st.divider()
    release_mode = st.radio("Audience mode", ["Public / AI-Chat Safe", "Local Restricted"], index=0)
    salt = st.text_input("Masking salt", value="MAREC-LOCAL-SALT-2026", type="password")
    k_threshold = st.slider("k-anonymity threshold", 3, 15, 5)
    add_tenure_band = st.checkbox("Add Tenure_Band", value=True)
    audit_rows = st.slider("Row-level match audit rows", 10, 100, 25)

is_public = release_mode.startswith("Public")
uploaded = st.file_uploader("Upload Excel (.xlsx/.xls) or CSV", type=["xlsx", "xls", "csv"])


def build_row_match_audit(
    raw_df: pd.DataFrame,
    clean_df: pd.DataFrame,
    masked_df: pd.DataFrame,
    pii_cols: list[str],
    limit: int = 25,
) -> pd.DataFrame:
    shared_cols = [c for c in clean_df.columns if c in masked_df.columns]
    non_pii_cols = [c for c in shared_cols if c not in pii_cols]
    pii_present = [c for c in pii_cols if c in masked_df.columns]

    rows = []
    for idx in list(masked_df.index[:limit]):
        matched_non_pii = []
        for c in non_pii_cols:
            c_val = clean_df.loc[idx, c]
            m_val = masked_df.loc[idx, c]
            if pd.isna(c_val) and pd.isna(m_val):
                matched_non_pii.append(f"{c}=NULL")
            elif str(c_val) == str(m_val):
                matched_non_pii.append(f"{c}={m_val}")

        masked_tokens = []
        for c in pii_present:
            m_val = masked_df.loc[idx, c]
            if pd.notna(m_val) and str(m_val).startswith("MASK_"):
                cnt = int((masked_df[c] == m_val).sum())
                suffix = f" (x{cnt} repeat)" if cnt > 1 else " (1:1)"
                masked_tokens.append(f"{c}:{m_val}{suffix}")

        raw_na = int(raw_df.loc[idx, shared_cols].isna().sum()) if set(shared_cols).issubset(raw_df.columns) else 0
        mask_na = int(masked_df.loc[idx, shared_cols].isna().sum())

        rows.append({
            "Row": int(idx) if str(idx).isdigit() else str(idx),
            "Null_Parity": "MATCH" if raw_na == mask_na else f"DIFF ({raw_na} vs {mask_na})",
            "Matching_Clean_Fields": ", ".join(matched_non_pii[:5]),
            "Masked_Token_Matches": ", ".join(masked_tokens[:4]),
        })
    return pd.DataFrame(rows)


if uploaded is not None:
    is_csv = uploaded.name.lower().endswith(".csv")
    raw_sheets = {uploaded.name[:31]: pd.read_csv(uploaded)} if is_csv else pd.read_excel(uploaded, sheet_name=None)
    all_cols = sorted({c for df in raw_sheets.values() for c in df.columns})
    selected_pii = st.multiselect("Columns to mask", all_cols, default=[c for c in DEFAULT_PII_COLS if c in all_cols])

    raw_map, clean_sheets, masked_sheets, ledger_sheets, cohort_sheets, bullets_map, summary_map = {}, {}, {}, {}, {}, {}, {}
    for tab, df in raw_sheets.items():
        c_df, m_df, l_df, _, _, coh_df, _, bullets, match_tbl = prepare_clean_and_masked_views(
            df=df, salt=salt, pii_cols=selected_pii, add_tenure_band=add_tenure_band, k_threshold=k_threshold
        )
        raw_map[tab] = df
        clean_sheets[tab], masked_sheets[tab], ledger_sheets[tab] = c_df, m_df, l_df
        cohort_sheets[tab], bullets_map[tab], summary_map[tab] = coh_df, bullets, match_tbl

    active_tab = st.selectbox("Active tab", list(masked_sheets.keys()))

    st.subheader("1. What Raw/Cleaned Data Matches Masked Data")
    for line in bullets_map[active_tab]:
        st.markdown(f"- {line}")

    st.subheader("2. Column-by-Column Match Inventory")
    st.dataframe(summary_map[active_tab], use_container_width=True)

    st.subheader("3. Repeat-Cohort Token Matches (Shared MASK_* Across Rows)")
    if not cohort_sheets[active_tab].empty:
        st.dataframe(cohort_sheets[active_tab], use_container_width=True)
    else:
        st.info("No repeated MASK_* tokens found in anchor columns for this tab.")

    st.subheader("4. Row-by-Row Match Audit")
    row_audit_df = build_row_match_audit(
        raw_df=raw_map[active_tab],
        clean_df=clean_sheets[active_tab],
        masked_df=masked_sheets[active_tab],
        pii_cols=selected_pii,
        limit=audit_rows,
    )
    st.dataframe(row_audit_df, use_container_width=True)

    c_show = clean_sheets[active_tab].copy()
    if is_public:
        for col in selected_pii:
            if col in c_show.columns:
                c_show[col] = "[REDACTED]"

    left, right = st.columns(2)
    with left:
        st.markdown(f"### Cleaned Raw ({'Public Safe' if is_public else 'Restricted'}) — `{active_tab}`")
        st.dataframe(c_show.head(25), use_container_width=True)
    with right:
        st.markdown(f"### Cleaned Masked — `{active_tab}`")
        st.dataframe(masked_sheets[active_tab].head(25), use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    export_name = f"{stem}_Cleaned_Masked.{'csv' if is_csv else 'xlsx'}"
    report_lines = bullets_map[active_tab] + ["", row_audit_df.to_string(index=False)]
    st.download_button(
        "Download Match Proof Report (.txt)",
        "\n".join(report_lines).encode("utf-8"),
        f"{stem}_Match_Proof.txt",
        "text/plain",
    )

    if is_csv:
        st.download_button("Download Masked CSV", masked_sheets[active_tab].to_csv(index=False).encode("utf-8"), export_name, "text/csv")
    else:
        buf = BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            for tab, mdf in masked_sheets.items():
                mdf.to_excel(writer, sheet_name=tab[:31], index=False)
            summary_map[active_tab].to_excel(writer, sheet_name="Match_Summary", index=False)
            row_audit_df.to_excel(writer, sheet_name="Row_Match_Audit", index=False)
        st.download_button("Download Masked Workbook (.xlsx)", buf.getvalue(), export_name, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    render_code_exporter(export_name, masked_sheets, st)
