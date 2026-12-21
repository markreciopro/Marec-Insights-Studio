from __future__ import annotations

from datetime import date, timedelta
import html
from typing import Dict, List
import pandas as pd


DEFAULT_WBS_ROWS = [
    {
        "Phase": "Phase 1: Discovery & Data Intake",
        "Start_Week": 1,
        "End_Week": 1,
        "Allocation_Pct": 15,
        "Deliverable": "Audit uploaded HRIS tabs, ID parity rules, and PII boundaries.",
    },
    {
        "Phase": "Phase 2: Token & Schema Engine",
        "Start_Week": 2,
        "End_Week": 2,
        "Allocation_Pct": 20,
        "Deliverable": "Configure HMAC-SHA256 Token_Code, Entity_Token, and column order.",
    },
    {
        "Phase": "Phase 3: Masking & Parity QA",
        "Start_Week": 3,
        "End_Week": 3,
        "Allocation_Pct": 25,
        "Deliverable": "Validate 1:1 row parity, null parity, and MASK_* / suppression rules.",
    },
    {
        "Phase": "Phase 4: Semantic Model & Bridge",
        "Start_Week": 4,
        "End_Week": 5,
        "Allocation_Pct": 25,
        "Deliverable": "Deliver Dim_Employee_Bridge, Power BI DAX, R checks, and SQL DDL.",
    },
    {
        "Phase": "Phase 5: Handover & Sign-Off",
        "Start_Week": 6,
        "End_Week": 6,
        "Allocation_Pct": 15,
        "Deliverable": "Executive walkthrough, archive controls, and Net 15 acceptance.",
    },
]


def default_wbs_editor_df() -> pd.DataFrame:
    return pd.DataFrame(DEFAULT_WBS_ROWS)


def compute_wbs_schedule(
    wbs_editor_df: pd.DataFrame,
    start_date: date,
    contract_price: float,
    total_weeks: int,
) -> pd.DataFrame:
    df = wbs_editor_df.copy()
    if df.empty:
        df = default_wbs_editor_df()

    df["Start_Week"] = pd.to_numeric(df["Start_Week"], errors="coerce").fillna(1).astype(int).clip(lower=1)
    df["End_Week"] = pd.to_numeric(df["End_Week"], errors="coerce").fillna(df["Start_Week"]).astype(int)
    df["End_Week"] = df[["Start_Week", "End_Week"]].max(axis=1).clip(upper=max(total_weeks, 1))
    df["Allocation_Pct"] = pd.to_numeric(df["Allocation_Pct"], errors="coerce").fillna(0.0)

    total_pct = float(df["Allocation_Pct"].sum())
    normalized_weights = (
        df["Allocation_Pct"] / total_pct if total_pct > 0 else pd.Series([1.0 / len(df)] * len(df), index=df.index)
    )

    out_rows = []
    for idx, row in df.iterrows():
        s_wk = int(row["Start_Week"])
        e_wk = int(row["End_Week"])
        p_start = start_date + timedelta(weeks=s_wk - 1)
        p_end = start_date + timedelta(weeks=e_wk) - timedelta(days=1)
        weight = float(normalized_weights.loc[idx])
        out_rows.append({
            "Phase": str(row["Phase"]).strip() or f"Phase {idx + 1}",
            "Start_Week": s_wk,
            "End_Week": e_wk,
            "Duration_Weeks": e_wk - s_wk + 1,
            "Start_Date": p_start.isoformat(),
            "End_Date": p_end.isoformat(),
            "Allocation_Pct": round(weight * 100, 1),
            "Milestone_Fee_USD": round(float(contract_price) * weight, 2),
            "Deliverable": str(row["Deliverable"]).strip(),
        })
    return pd.DataFrame(out_rows)


def build_custom_proposal_md(
    client_company: str,
    client_contact: str,
    client_title: str,
    client_email: str,
    client_phone: str,
    client_address: str,
    project_title: str,
    fee_model: str,
    contract_price: float,
    payment_terms: str,
    scope_tabs: List[str],
    id_cols: List[str],
    sensitive_cols: List[str],
    mask_mode: str,
    addons: List[str],
    wbs_df: pd.DataFrame,
    consultant_signer: str,
    client_signer: str,
    sign_date: str,
) -> str:
    today = date.today().isoformat()
    tabs_txt = ", ".join(scope_tabs) if scope_tabs else "Active uploaded workbook"
    ids_txt = ", ".join(id_cols) if id_cols else "Record_UID, Employee_ID, Supervisor_ID"
    sens_txt = ", ".join(sensitive_cols) if sensitive_cols else "First_Name, Last_Name, SSN_Last4, DOB, Email, Phone"
    addons_txt = ", ".join(addons) if addons else "Standard multi-tab parity workbook"

    wbs_table = "\n".join(
        f"| {r['Phase']} | Wk {r['Start_Week']}-{r['End_Week']} | {r['Start_Date']} to {r['End_Date']} | "
        f"{r['Allocation_Pct']}% | ${r['Milestone_Fee_USD']:,.2f} | {r['Deliverable']} |"
        for _, r in wbs_df.iterrows()
    )

    return f"""# MAREC Insights — Custom Client Engagement Proposal

- **Proposal Date:** {today}
- **Engagement:** {project_title}
- **Pricing Model:** {fee_model}
- **Agreed Contract Price:** ${contract_price:,.2f} USD ({payment_terms})
- **Prepared By:** {consultant_signer} — Founder & Principal Consultant, MAREC Insights
- **Consultant Contact:** mark.recio@marec.site | (702) 695-8470 (direct) | (702) 763-2573 | marec.site

## Client Information
- **Company:** {client_company}
- **Contact:** {client_contact} ({client_title})
- **Email / Phone:** {client_email} | {client_phone}
- **Address:** {client_address}

## Technical Scope & Safeguards
- **Workbook Tabs:** {tabs_txt}
- **Preserved IDs (1:1 Parity):** {ids_txt}
- **Protected Fields:** {sens_txt} (mode: `{mask_mode}`)
- **Selected Add-Ons:** {addons_txt}

## 5-Phase Work Breakdown Structure (WBS)
| Phase | Weeks | Schedule | Share | Milestone Fee | Deliverable |
| --- | --- | --- | ---: | ---: | --- |
{wbs_table}

## Acceptance & Signatures
- **Consultant:** {consultant_signer}  |  Date: {sign_date}
- **Client Signatory:** {client_signer or "____________________________"}  |  Date: ____________
"""


def build_custom_contract_md(
    client_company: str,
    client_contact: str,
    client_title: str,
    client_email: str,
    client_phone: str,
    client_address: str,
    project_title: str,
    fee_model: str,
    contract_price: float,
    payment_terms: str,
    governing_state: str,
    addons: List[str],
    wbs_df: pd.DataFrame,
    consultant_signer: str,
    client_signer: str,
    sign_date: str,
) -> str:
    addons_txt = "; ".join(addons) if addons else "Standard deliverables"
    milestones = "\n".join(
        f"- **{r['Phase']}** ({r['Start_Date']} to {r['End_Date']}): **${r['Milestone_Fee_USD']:,.2f} USD** ({r['Allocation_Pct']}%)"
        for _, r in wbs_df.iterrows()
    )
    return f"""# MAREC Insights — Consulting Services Contract

- **Effective Date:** {sign_date}
- **Project:** {project_title}
- **Agreed Contract Price:** ${contract_price:,.2f} USD ({fee_model}, {payment_terms})

## Parties
- **Consultant:** MAREC Insights (`mark.recio@marec.site`, `(702) 695-8470`, `marec.site`)
- **Client:** {client_company} — {client_contact}, {client_title} (`{client_email}`, `{client_phone}`, {client_address})

## 1. Deliverables & 5-Phase Milestones
{milestones}
- **Add-Ons / Governance Options:** {addons_txt}

## 2. Payment Terms
Invoices are due **{payment_terms}** in USD. Change orders require written approval prior to execution.

## 3. Data Privacy & Crosswalk Controls
Client retains ownership of raw and tokenized HRIS data. `MAREC_HMAC_SALT` must remain outside source control, and `Offline_Crosswalk` files remain excluded from external sharing unless authorized in writing.

## 4. Governing Law & Execution
Governed by the laws of the State of **{governing_state}**.

- **Consultant Signature:** {consultant_signer}  |  Date: {sign_date}
- **Client Signature:** {client_signer or "____________________________"}  |  Date: ____________
"""


def build_client_packet_html(proposal_md: str, contract_md: str, wbs_df: pd.DataFrame, client_company: str) -> str:
    wbs_html = wbs_df.to_html(index=False, border=1)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>MAREC Insights — Proposal & Contract ({html.escape(client_company)})</title>
<style>
  body {{ font-family: Arial, sans-serif; margin: 32px; color: #0f172a; line-height: 1.5; }}
  h1, h2 {{ color: #0f172a; border-bottom: 1px solid #cbd5e1; padding-bottom: 6px; }}
  pre {{ white-space: pre-wrap; background: #f8fafc; padding: 16px; border: 1px solid #cbd5e1; border-radius: 6px; }}
  table {{ border-collapse: collapse; width: 100%; margin: 12px 0; font-size: 13px; }}
  th, td {{ padding: 8px; border: 1px solid #cbd5e1; text-align: left; }}
  .page-break {{ page-break-before: always; }}
</style>
</head>
<body>
  <h1>Engagement Proposal — {html.escape(client_company)}</h1>
  <pre>{html.escape(proposal_md)}</pre>
  <h2>5-Phase WBS & Schedule</h2>
  {wbs_html}
  <div class="page-break"></div>
  <h1>Consulting Contract — {html.escape(client_company)}</h1>
  <pre>{html.escape(contract_md)}</pre>
</body>
</html>
"""


def build_code_snippets(id_cols: List[str], sensitive_cols: List[str], mask_mode: str) -> Dict[str, str]:
    id_list_py = repr(id_cols or ["Record_UID", "Employee_ID", "Supervisor_ID"])
    sens_list_py = repr(sensitive_cols or ["First_Name", "Last_Name", "SSN_Last4", "DOB", "Email", "Phone"])

    python_code = f"""import hashlib, hmac, os
import pandas as pd

SALT = os.environ.get("MAREC_HMAC_SALT", "MAREC-LOCAL-SALT-2026").encode("utf-8")
ID_COLS = {id_list_py}
SENSITIVE_COLS = {sens_list_py}
MASK_MODE = {mask_mode!r}

def hmac_token(value: str, scope: str, length: int = 10) -> str:
    return hmac.new(SALT, f"{{scope}}:{{value}}".encode("utf-8"), hashlib.sha256).hexdigest().upper()[:length]

def prepare_token_pair(df: pd.DataFrame):
    raw = df.reset_index(drop=True).copy()
    if "Record_UID" not in raw.columns:
        raw.insert(0, "Record_UID", [f"REC_{{i+1:05d}}" for i in range(len(raw))])
    token_codes = [
        f"TK_{{i+1:06d}}_{{hmac_token('|'.join([str(i)] + [str(raw.at[i, c]) for c in ID_COLS if c in raw.columns]), 'ROW_TOKEN', 10)}}"
        for i in range(len(raw))
    ]
    cleaned_raw = raw.copy()
    cleaned_raw.insert(1, "Token_Code", token_codes)
    cleaned_masked = cleaned_raw.copy()
    for col in [c for c in SENSITIVE_COLS if c in cleaned_masked.columns and c not in ID_COLS]:
        cleaned_masked[col] = cleaned_masked[col].map(
            lambda v: pd.NA if pd.isna(v) else (
                "SUPPRESSED" if MASK_MODE == "suppress" else (
                    "REDACTED" if MASK_MODE == "redact" else f"MASK_{{hmac_token(str(v).strip(), f'PII:{{col}}', 12)}}"
                )
            )
        )
    return cleaned_raw, cleaned_masked
"""

    r_code = """library(dplyr)

audit_token_parity <- function(raw_df, masked_df) {
  raw_df %>%
    select(Token_Code, any_of(c("Record_UID", "Employee_ID", "Supervisor_ID"))) %>%
    inner_join(
      masked_df %>% select(Token_Code, any_of(c("Record_UID", "Employee_ID", "Supervisor_ID"))),
      by = "Token_Code",
      suffix = c("_raw", "_masked")
    )
}
"""

    powerbi_dax = """Row_Parity_Count = COUNTROWS ( Cleaned_Masked )
Token_Mismatch_Count = COUNTROWS ( EXCEPT ( VALUES ( Cleaned_Raw[Token_Code] ), VALUES ( Cleaned_Masked[Token_Code] ) ) )
Active_Headcount_By_Token = DISTINCTCOUNT ( Dim_Employee_Bridge[Entity_Token] )
"""

    sql_code = """SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE r.token_code = m.token_code) AS matched_tokens,
    COUNT(*) FILTER (WHERE r.employee_id IS NOT DISTINCT FROM m.employee_id) AS identical_ids
FROM hris_cleaned_raw r
FULL OUTER JOIN hris_cleaned_masked m
    ON r.token_code = m.token_code;
"""

    return {"Python": python_code, "R": r_code, "Power BI (DAX)": powerbi_dax, "SQL": sql_code}
