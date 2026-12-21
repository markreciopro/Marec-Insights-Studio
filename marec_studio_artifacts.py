from __future__ import annotations

from datetime import date, timedelta
from typing import Dict, List
import pandas as pd


DEFAULT_WBS_PHASES = [
    ("Phase 1: Discovery & Intake", 1, 1, 0.15, "Audit HRIS tabs, ID parity rules, and PII boundaries."),
    ("Phase 2: Token & Schema Engine", 2, 2, 0.20, "Configure HMAC-SHA256 Token_Code, Entity_Token, and column order."),
    ("Phase 3: Masking & Parity QA", 3, 3, 0.25, "Validate 1:1 row parity, null parity, and MASK_* / suppression rules."),
    ("Phase 4: Semantic Model & Bridge", 4, 5, 0.25, "Deliver Dim_Employee_Bridge, Power BI DAX, R checks, and SQL DDL."),
    ("Phase 5: Handover & Sign-Off", 6, 6, 0.15, "Executive walkthrough, archive controls, and Net 15 acceptance."),
]


def build_wbs_schedule_df(
    start_date: date,
    contract_price: float,
    total_weeks: int = 6,
) -> pd.DataFrame:
    total_weeks = max(5, int(total_weeks))
    rows = []
    for idx, (phase, start_wk, end_wk, weight, deliverable) in enumerate(DEFAULT_WBS_PHASES):
        scaled_start = max(1, round((start_wk - 1) * total_weeks / 6) + 1)
        scaled_end = max(scaled_start, round(end_wk * total_weeks / 6))
        if idx == len(DEFAULT_WBS_PHASES) - 1:
            scaled_end = total_weeks
        p_start = start_date + timedelta(weeks=scaled_start - 1)
        p_end = start_date + timedelta(weeks=scaled_end) - timedelta(days=1)
        rows.append({
            "Phase": phase,
            "Start_Week": scaled_start,
            "End_Week": scaled_end,
            "Duration_Weeks": scaled_end - scaled_start + 1,
            "Start_Date": p_start.isoformat(),
            "End_Date": p_end.isoformat(),
            "Allocation_Pct": int(round(weight * 100)),
            "Milestone_Fee_USD": round(contract_price * weight, 2),
            "Deliverable": deliverable,
        })
    return pd.DataFrame(rows)


def build_engagement_proposal_md(
    client_company: str,
    client_contact: str,
    client_title: str,
    client_email: str,
    client_phone: str,
    client_address: str,
    project_title: str,
    contract_price: float,
    payment_terms: str,
    scope_tabs: List[str],
    id_cols: List[str],
    sensitive_cols: List[str],
    mask_mode: str,
    wbs_df: pd.DataFrame,
    consultant_signer: str = "Mark Anthony Recio, MBA",
    client_signer: str = "",
) -> str:
    today = date.today().isoformat()
    tabs_txt = ", ".join(scope_tabs) if scope_tabs else "Active uploaded workbook"
    ids_txt = ", ".join(id_cols) if id_cols else "Record_UID, Employee_ID, Supervisor_ID"
    sens_txt = ", ".join(sensitive_cols) if sensitive_cols else "First_Name, Last_Name, SSN_Last4, DOB, Email, Phone"

    wbs_lines = "\n".join(
        f"| {r['Phase']} | Wk {r['Start_Week']}-{r['End_Week']} | {r['Start_Date']} to {r['End_Date']} | "
        f"{r['Allocation_Pct']}% | ${r['Milestone_Fee_USD']:,.2f} | {r['Deliverable']} |"
        for _, r in wbs_df.iterrows()
    )

    return f"""# MAREC Insights — Engagement Proposal

- **Date:** {today}
- **Engagement Title:** {project_title}
- **Agreed Contract Price:** ${contract_price:,.2f} USD ({payment_terms})
- **Consultant:** Mark Anthony Recio, MBA — Founder & Principal Consultant, MAREC Insights
- **Consultant Contact:** mark.recio@marec.site | (702) 695-8470 (direct) | (702) 763-2573 | marec.site

## Client Company Details
- **Company:** {client_company}
- **Primary Contact:** {client_contact} ({client_title})
- **Email / Phone:** {client_email} | {client_phone}
- **Address:** {client_address}

## Scope & Architecture
- **Tabs in Scope:** {tabs_txt}
- **Preserved IDs (1:1 Parity):** {ids_txt}
- **Masked / Protected Fields:** {sens_txt} (mode: `{mask_mode}`)
- **Relational Keys:** `Token_Code`, `Entity_Token`, `Supervisor_Token` via HMAC-SHA256 (`MAREC_HMAC_SALT`)

## 5-Phase Work Breakdown Structure (WBS)
| Phase | Weeks | Window | Share | Milestone Fee | Deliverable |
| --- | --- | --- | ---: | ---: | --- |
{wbs_lines}

## Execution & Signatures
- **MAREC Insights Signature:** {consultant_signer or "Mark Anthony Recio, MBA"}  |  Date: ____________
- **Client Signature:** {client_signer or "____________________________"}  |  Date: ____________
"""


def build_consulting_contract_md(
    client_company: str,
    client_contact: str,
    client_title: str,
    client_email: str,
    client_phone: str,
    client_address: str,
    project_title: str,
    contract_price: float,
    payment_terms: str = "Net 15",
    governing_state: str = "Nevada",
    consultant_signer: str = "Mark Anthony Recio, MBA",
    client_signer: str = "",
    sign_date: str = "",
) -> str:
    effective_date = sign_date.strip() or date.today().isoformat()
    return f"""# MAREC Insights — Consulting Services Agreement

- **Effective Date:** {effective_date}
- **Agreement Title:** {project_title}
- **Agreed Contract Price:** ${contract_price:,.2f} USD
- **Payment Terms:** {payment_terms}

## Parties
1. **Consultant:** MAREC Insights (Mark Anthony Recio, MBA, Founder & Principal Consultant) — `mark.recio@marec.site` | `(702) 695-8470` | `marec.site`
2. **Client:** {client_company} — Attn: {client_contact}, {client_title} | `{client_email}` | `{client_phone}` | {client_address}

## 1. Scope & 5-Phase WBS
Consultant shall deliver all five WBS phases defined in the Engagement Proposal, maintaining identical IDs across Cleaned & Organized Raw and Masked views, shared `Token_Code` join keys, and multi-tab exports.

## 2. Compensation & Invoicing
- Total agreed fee: **${contract_price:,.2f} USD**, invoiced per WBS milestones under **{payment_terms}** terms.

## 3. Data Privacy, Crosswalk & Confidentiality
- Client retains ownership of all source and transformed datasets.
- `MAREC_HMAC_SALT` secrets must be stored outside source control; `Offline_Crosswalk` remains excluded from external sharing unless authorized in writing.

## 4. Governing Law & Signatures
- Governed by the laws of the State of **{governing_state}**.

- **Consultant Signature:** {consultant_signer or "Mark Anthony Recio, MBA"}  |  Date: {effective_date}
- **Client Signature:** {client_signer or "____________________________"}  |  Date: ____________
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
