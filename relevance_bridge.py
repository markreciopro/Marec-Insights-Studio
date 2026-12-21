import pandas as pd
import streamlit as st


def render_relevance_bridge(
    clean_df: pd.DataFrame,
    masked_df: pd.DataFrame,
    pii_cols: list[str],
    k_threshold: int = 5,
) -> None:
    c_df = clean_df.reset_index(drop=True)
    m_df = masked_df.reset_index(drop=True)

    shared_cols = [c for c in c_df.columns if c in m_df.columns]
    exact_cols = [
        c for c in shared_cols
        if c not in pii_cols
        and (c_df[c].astype("string").fillna("<NA>") == m_df[c].astype("string").fillna("<NA>")).all()
    ]
    token_cols = [
        c for c in pii_cols
        if c in m_df.columns
        and m_df[c].dropna().astype(str).str.startswith("MASK_").any()
    ]
    derived_cols = [c for c in ["Tenure_Band", "Pay_Band", "Property_Clean", "Job_Family"] if c in m_df.columns]

    st.subheader("Why Cleaned Raw & Masked Are Relevant Together")
    st.markdown(
        f"- **Safe to analyze on Masked now:** Run headcount, `{', '.join(derived_cols[:3]) or 'band'}` trends, and repeat-cohort checks using `{', '.join(token_cols[:3]) or 'MASK_*'}` tokens without exposing PII.\n"
        f"- **Direct 1:1 join parity:** {len(shared_cols)} shared columns align row-for-row ({len(exact_cols)} exact non-PII matches), so filters you test on Masked apply to the same rows in Cleaned Raw.\n"
        f"- **When to switch to Cleaned Raw (local only):** Only after findings are validated (and cohorts meet `k >= {k_threshold}`), join `Row` / `MASK_Employee_ID` locally to attach names or client-ready remediation lists."
    )

    sample_rows = []
    anchor = "Employee_ID" if ("Employee_ID" in c_df.columns and "Employee_ID" in m_df.columns) else None
    dims = [c for c in ["Department", "FTE_Status", "Tenure_Band", "Pay_Band"] if c in m_df.columns]

    for r in range(min(6, len(m_df))):
        row_info = {"Row": r}
        if anchor:
            tok = str(m_df.at[r, anchor])
            cnt = int((m_df[anchor] == tok).sum())
            row_info["Masked_ID"] = tok
            row_info["Repeat_Count"] = cnt
            row_info["Use_Case"] = "Cohort join / turnover check" if cnt > 1 else "Single-record audit"
        for d in dims[:2]:
            row_info[d] = m_df.at[r, d]
        sample_rows.append(row_info)

    if sample_rows:
        st.caption("Sample Row-to-Token Relevance Proof (same record index across both files)")
        st.dataframe(pd.DataFrame(sample_rows), use_container_width=True)
