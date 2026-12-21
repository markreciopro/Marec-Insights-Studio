from io import BytesIO
import html
import pandas as pd
import streamlit as st
from marec_privacy_engine import DEFAULT_PII_COLS, prepare_clean_and_masked_views
from marec_code_export import render_code_exporter

st.set_page_config(page_title="Marec Insights Studio", layout="wide")

st.markdown(
    """
    <style>
      .marec-hero {
        padding: 16px 20px;
        border-radius: 14px;
        border: 1px solid rgba(0, 245, 212, 0.45);
        background: linear-gradient(135deg, #070d1f 0%, #0d1730 100%);
        margin-bottom: 14px;
      }
      .marec-title { font-size: 24px; font-weight: 800; color: #00f5d4; letter-spacing: 0.2px; }
      .marec-sub { font-size: 13px; color: #cbd5e1; margin-top: 4px; }
      .marec-chip {
        display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 11px;
        font-weight: 600; margin: 0 6px 6px 0; border: 1px solid transparent;
      }
      .chip-exact { background: #064e3b; color: #a7f3d0; border-color: #10b981; }
      .chip-token { background: #172554; color: #bfdbfe; border-color: #3b82f6; }
      .chip-cohort { background: #3b0764; color: #f3e8ff; border-color: #c084fc; }
      .chip-null { background: #451a03; color: #fde68a; border-color: #f59e0b; }
      .chip-diff { background: #450a0a; color: #fecaca; border-color: #ef4444; }
    </style>
    <div class="marec-hero">
      <div class="marec-title">Marec Insights Studio</div>
      <div class="marec-sub">Founded by Mark Anthony Recio · Revenue up, labor down. This is the goal.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("**Mark Anthony Recio, MBA**")
    st.caption("mark.recio@marec.site · (702) 695-8470")
    st.divider()
    release_mode = st.radio("Audience mode", ["Public / AI-Chat Safe", "Local Restricted"], index=0)
    salt = st.text_input("Masking salt (local vault)", value="MAREC-LOCAL-SALT-2026", type="password")
    k_threshold = st.slider("k-anonymity threshold", 3, 15, 5)
    add_tenure_band = st.checkbox("Add Tenure_Band", value=True)
    inspect_rows = st.slider("Rows to inspect", 5, 50, 15)
    grid_mode = st.radio("Grid mode", ["Highlighted HTML", "Native DataFrames"], index=0)

is_public = release_mode.startswith("Public")
uploaded = st.file_uploader("Upload Excel (.xlsx/.xls) or CSV", type=["xlsx", "xls", "csv"])


def _is_missing(val: object) -> bool:
    if val is None or pd.isna(val):
        return True
    return str(val).strip() in {"", "None", "nan", "<NA>"}


def build_match_digest(clean_df: pd.DataFrame, masked_df: pd.DataFrame, pii_cols: list[str]) -> dict[str, list[str]]:
    shared = [c for c in clean_df.columns if c in masked_df.columns]
    exact_cols, token_cols, cohort_cols, null_cols, diff_cols = [], [], [], [], []

    for col in shared:
        c_s = clean_df[col].reset_index(drop=True)
        m_s = masked_df[col].reset_index(drop=True)

        c_na = c_s.map(_is_missing)
        m_na = m_s.map(_is_missing)
        if bool((c_na == m_na).all()) and bool(c_na.any()):
            null_cols.append(col)

        if col in pii_cols:
            non_na_m = m_s[~m_na].astype(str)
            if len(non_na_m) > 0 and bool(non_na_m.str.startswith("MASK_").all()):
                token_cols.append(col)
                if int((non_na_m.value_counts() > 1).sum()) > 0:
                    cohort_cols.append(col)
            else:
                diff_cols.append(col)
        else:
            both_ok = (c_na & m_na) | ((~c_na) & (~m_na) & (c_s.astype(str).str.strip() == m_s.astype(str).str.strip()))
            if bool(both_ok.all()):
                exact_cols.append(col)
            else:
                diff_cols.append(col)

    return {
        "exact": exact_cols,
        "token": token_cols,
        "cohort": cohort_cols,
        "null": null_cols,
        "diff": diff_cols,
    }


def build_cell_match_proof(clean_df: pd.DataFrame, masked_df: pd.DataFrame, pii_cols: list[str]) -> pd.DataFrame:
    c_reset = clean_df.reset_index(drop=True)
    m_reset = masked_df.reset_index(drop=True)
    shared = [c for c in c_reset.columns if c in m_reset.columns]
    token_counts = {
        col: m_reset[col].dropna().astype(str).value_counts().to_dict()
        for col in pii_cols
        if col in m_reset.columns
    }

    records = []
    for r_idx in range(len(m_reset)):
        for col in shared:
            c_val = c_reset.at[r_idx, col]
            m_val = m_reset.at[r_idx, col]
            c_na, m_na = _is_missing(c_val), _is_missing(m_val)

            if c_na and m_na:
                status, reason = "MATCH_NULL", "Both values missing/NULL"
            elif col in pii_cols:
                m_str = str(m_val)
                cnt = token_counts.get(col, {}).get(m_str, 0)
                if m_str.startswith("MASK_") and cnt > 1:
                    status, reason = "MATCH_COHORT_TOKEN", f"Shared HMAC token ({cnt} rows)"
                elif m_str.startswith("MASK_"):
                    status, reason = "MATCH_TOKEN_1TO1", "Unique HMAC token (1:1)"
                else:
                    status, reason = "DIFF_TOKEN", "Missing MASK_ prefix"
            else:
                if str(c_val).strip() == str(m_val).strip():
                    status, reason = "MATCH_EXACT", "Identical cleaned value"
                else:
                    status, reason = "DIFF_VALUE", f"Clean={c_val} | Mask={m_val}"

            records.append({"Row": r_idx, "Column": col, "Match_Status": status, "Proof": reason})
    return pd.DataFrame(records)


def render_highlighted_grids(
    clean_df: pd.DataFrame,
    masked_df: pd.DataFrame,
    pii_cols: list[str],
    is_public: bool,
    limit: int,
) -> None:
    cols = [c for c in clean_df.columns if c in masked_df.columns][:8]
    c_sub = clean_df[cols].reset_index(drop=True).head(limit)
    m_sub = masked_df[cols].reset_index(drop=True).head(limit)

    token_counts = {
        col: masked_df[col].dropna().astype(str).value_counts().to_dict()
        for col in pii_cols
        if col in masked_df.columns
    }

    st.markdown(
        """
        <div style="margin:6px 0 12px 0;">
          <span class="marec-chip chip-exact">Exact Match</span>
          <span class="marec-chip chip-token">HMAC Token (1:1)</span>
          <span class="marec-chip chip-cohort">Repeat Cohort Token</span>
          <span class="marec-chip chip-null">Null Parity</span>
          <span class="marec-chip chip-diff">Value Diff</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    def _style_and_text(col: str, r_idx: int, side: str) -> tuple[str, str]:
        c_val = c_sub.at[r_idx, col]
        m_val = m_sub.at[r_idx, col]
        c_na, m_na = _is_missing(c_val), _is_missing(m_val)

        if c_na and m_na:
            return "background:#451a03;color:#fde68a;border:1px solid #d97706;", "NULL"
        if col in pii_cols:
            m_str = str(m_val)
            cnt = token_counts.get(col, {}).get(m_str, 0)
            label = ("[REDACTED]" if is_public else str(c_val)) if side == "clean" else m_str
            if m_str.startswith("MASK_") and cnt > 1:
                return "background:#3b0764;color:#f3e8ff;border:1px solid #c084fc;", f"{label} ({cnt}x)"
            return "background:#172554;color:#dbeafe;border:1px solid #60a5fa;", label
        if str(c_val).strip() == str(m_val).strip():
            label = str(c_val) if side == "clean" else str(m_val)
            return "background:#064e3b;color:#d1fae5;border:1px solid #34d399;", label
        label = str(c_val) if side == "clean" else str(m_val)
        return "background:#450a0a;color:#fecaca;border:1px solid #f87171;", label

    left_col, right_col = st.columns(2)
    for title, side, target in [
        ("Cleaned Raw", "clean", left_col),
        ("Masked Copy", "mask", right_col),
    ]:
        with target:
            st.markdown(f"**{title}**")
            th = "".join(
                f"<th style='padding:6px 8px;border:1px solid #334155;background:#0f172a;color:#00f5d4;text-align:left;'>{html.escape(str(c))}</th>"
                for c in cols
            )
            trs = []
            for r_idx in range(len(m_sub)):
                tds = []
                for c in cols:
                    css, txt = _style_and_text(c, r_idx, side)
                    tds.append(f"<td style='padding:6px 8px;{css}'>{html.escape(txt)}</td>")
                trs.append(f"<tr>{''.join(tds)}</tr>")
            st.markdown(
                "<div style='overflow-x:auto;max-height:460px;border-radius:10px;border:1px solid #334155;'>"
                "<table style='border-collapse:collapse;width:100%;font-size:12px;'>"
                f"<thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table></div>",
                unsafe_allow_html=True,
            )


if uploaded is not None:
    is_csv = uploaded.name.lower().endswith(".csv")
    raw_sheets = {uploaded.name[:31]: pd.read_csv(uploaded)} if is_csv else pd.read_excel(uploaded, sheet_name=None)
    all_cols = sorted({c for df in raw_sheets.values() for c in df.columns})
    selected_pii = st.multiselect("Columns to mask", all_cols, default=[c for c in DEFAULT_PII_COLS if c in all_cols])

    clean_sheets, masked_sheets, summary_map, cohort_map = {}, {}, {}, {}
    for tab, df in raw_sheets.items():
        c_df, m_df, _, _, _, coh_df, _, _, match_tbl = prepare_clean_and_masked_views(
            df=df, salt=salt, pii_cols=selected_pii, add_tenure_band=add_tenure_band, k_threshold=k_threshold
        )
        clean_sheets[tab], masked_sheets[tab] = c_df, m_df
        summary_map[tab], cohort_map[tab] = match_tbl, coh_df

    active_tab = st.selectbox("Active tab", list(masked_sheets.keys()))
    c_df = clean_sheets[active_tab]
    m_df = masked_sheets[active_tab]

    digest = build_match_digest(c_df, m_df, selected_pii)
    st.subheader("1. What Matches Between Cleaned Raw & Masked")
    st.markdown(
        f"- **Exact value matches ({len(digest['exact'])}):** {', '.join(digest['exact']) if digest['exact'] else 'None'}\n"
        f"- **HMAC token-mapped PII ({len(digest['token'])}):** {', '.join(digest['token']) if digest['token'] else 'None'}\n"
        f"- **Repeat-cohort join columns ({len(digest['cohort'])}):** {', '.join(digest['cohort']) if digest['cohort'] else 'None'}\n"
        f"- **Null-parity columns ({len(digest['null'])}):** {', '.join(digest['null']) if digest['null'] else 'None'}\n"
        f"- **Differences to review ({len(digest['diff'])}):** {', '.join(digest['diff']) if digest['diff'] else 'None'}"
    )

    proof_df = build_cell_match_proof(c_df.head(inspect_rows), m_df.head(inspect_rows), selected_pii)
    counts = proof_df["Match_Status"].value_counts().to_dict() if not proof_df.empty else {}
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Exact Matches", counts.get("MATCH_EXACT", 0))
    k2.metric("HMAC Tokens", counts.get("MATCH_TOKEN_1TO1", 0) + counts.get("MATCH_COHORT_TOKEN", 0))
    k3.metric("Null Parity", counts.get("MATCH_NULL", 0))
    k4.metric("Diffs", counts.get("DIFF_VALUE", 0) + counts.get("DIFF_TOKEN", 0))

    st.subheader("2. Side-by-Side Parity View")
    if grid_mode == "Highlighted HTML":
        render_highlighted_grids(c_df, m_df, selected_pii, is_public=is_public, limit=inspect_rows)
    else:
        c_show = c_df.copy()
        if is_public:
            for col in selected_pii:
                if col in c_show.columns:
                    c_show[col] = "[REDACTED]"
        l_col, r_col = st.columns(2)
        l_col.dataframe(c_show.head(inspect_rows), use_container_width=True)
        r_col.dataframe(m_df.head(inspect_rows), use_container_width=True)

    st.subheader("3. Filterable Match Proof Table")
    statuses = sorted(proof_df["Match_Status"].unique().tolist()) if not proof_df.empty else []
    selected_statuses = st.multiselect("Filter match status", statuses, default=statuses)
    filtered_proof = proof_df[proof_df["Match_Status"].isin(selected_statuses)] if not proof_df.empty else proof_df
    st.dataframe(filtered_proof, use_container_width=True)

    st.subheader("4. Column Match Ledger & Repeat Cohorts")
    st.dataframe(summary_map[active_tab], use_container_width=True)
    if not cohort_map[active_tab].empty:
        st.dataframe(cohort_map[active_tab], use_container_width=True)

    stem = uploaded.name.rsplit(".", 1)[0]
    export_name = f"{stem}_Cleaned_Masked.{'csv' if is_csv else 'xlsx'}"
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for tab, mdf in masked_sheets.items():
            mdf.to_excel(writer, sheet_name=tab[:31], index=False)
        summary_map[active_tab].to_excel(writer, sheet_name="Match_Summary", index=False)
        filtered_proof.to_excel(writer, sheet_name="Match_Proof", index=False)
    st.download_button(
        "Download Masked Workbook + Match Proof (.xlsx)",
        buf.getvalue(),
        export_name,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    render_code_exporter(export_name, masked_sheets, st)
