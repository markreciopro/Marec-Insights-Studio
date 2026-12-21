from __future__ import annotations

from datetime import date
from typing import Dict, List


def build_engagement_proposal_md(
    client_name: str,
    project_title: str,
    scope_tabs: List[str],
    id_cols: List[str],
    sensitive_cols: List[str],
    mask_mode: str,
    fee_structure: str = "Fixed Milestone / Net 15",
) -> str:
    today = date.today().isoformat()
    tabs_txt = ", ".join(scope_tabs) if scope_tabs else "Active uploaded workbook"
    ids_txt = ", ".join(id_cols) if id_cols else "Record_UID, Employee_ID, Supervisor_ID"
    sens_txt = ", ".join(sensitive_cols) if sensitive_cols else "First_Name, Last_Name, SSN_Last4, DOB, Email, Phone"
    return f"""# MAREC Insights — Consulting & Data Governance Proposal

- **Prepared For:** {client_name}
- **Engagement Title:** {project_title}
- **Prepared By:** Mark Anthony Recio, MBA — Founder & Principal Consultant, MAREC Insights
- **Contact:** mark.recio@marec.site | (702) 695-8470 (direct) | (702) 763-2573 | marec.site
- **Date:** {today}
- **Billing Terms:** {fee_structure}

## 1. Objective & Scope
Deliver an audit-grade HRIS and workforce analytics transformation pipeline using **Marec Insights Studio**, preserving identical IDs across **Cleaned & Organized Raw** and **Cleaned & Organized Masked** views while generating a deterministic HMAC-SHA256 `Token_Code` (`TK_XXXXXX_<HMAC>`), `Entity_Token` (`EMP_*`), and `Supervisor_Token` (`SUP_*`) for downstream modeling.

- **In-Scope Tabs:** {tabs_txt}
- **Preserved ID Columns:** {ids_txt}
- **Protected / Masked Columns:** {sens_txt} (mode: `{mask_mode}`)

## 2. Deliverables
1. Side-by-side highlighted Raw vs. Masked spreadsheets with 1:1 row parity.
2. Multi-tab `.xlsx` workbook (`Cleaned_Organized_Raw`, `Cleaned_Organized_Masked`, `Dim_Employee_Bridge`, `Model_Relationships`, `Match_Proof`).
3. Reproducible **Python**, **R**, **Power BI (DAX)**, and **SQL** parity and relationship scripts.
4. Optional offline crosswalk kept strictly excluded from external distribution unless explicitly authorized.

## 3. Governance & Security Notes
- HMAC salting uses `MAREC_HMAC_SALT` (environment variable or operator-supplied runtime secret).
- Because IDs remain identical across internal staging sheets, external sharing requires approved data-sharing clearance.
"""


def build_consulting_contract_md(
    client_name: str,
    project_title: str,
    payment_terms: str = "Net 15",
    governing_state: str = "Nevada",
) -> str:
    today = date.today().isoformat()
    return f"""# MAREC Insights — Independent Consulting Services Agreement

- **Effective Date:** {today}
- **Consultant:** MAREC Insights (Mark Anthony Recio, MBA, Founder & Principal Consultant) — `mark.recio@marec.site` | `(702) 695-8470` | `marec.site`
- **Client:** {client_name}
- **Statement of Work:** {project_title}

## 1. Services
Consultant shall configure, execute, and document the **Marec Insights Studio** tokenization, column-organization, masking, and semantic-model bridge workflow across agreed HRIS and workforce datasets.

## 2. Fees & Payment Terms
- Invoices are payable **{payment_terms}** from invoice date in USD.
- Out-of-scope data engineering, custom ERP connectors, or additional revisions require written approval prior to work.

## 3. Data Privacy, Confidentiality & Crosswalk Controls
- Client retains all ownership of raw and masked datasets.
- Consultant shall apply configured masking (`mask`, `suppress`, or `redact`) and protect `MAREC_HMAC_SALT` credentials.
- Any `Offline_Crosswalk` mapping raw IDs to tokens must be transmitted only over approved channels and purged per Client retention policy.

## 4. Governing Law & Term
- Governed by the laws of the State of **{governing_state}**, without regard to conflict-of-laws rules.
- Either party may terminate for convenience with 15 days' written notice; Client pays for work completed through termination.

**Signatures**
- Consultant: ___________________________  Date: ______________
- Client:     ___________________________  Date: ______________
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
    if "Employee_ID" in cleaned_raw.columns:
        cleaned_raw.insert(2, "Entity_Token", cleaned_raw["Employee_ID"].map(
            lambda v: pd.NA if pd.isna(v) else f"EMP_{{hmac_token(str(v).strip(), 'REL:EMP', 10)}}"
        ))

    cleaned_masked = cleaned_raw.copy()
    for col in [c for c in SENSITIVE_COLS if c in cleaned_masked.columns and c not in ID_COLS]:
        cleaned_masked[col] = cleaned_masked[col].map(
            lambda v: pd.NA if pd.isna(v) else (
                "SUPPRESSED" if MASK_MODE == "suppress" else (
                    "REDACTED" if MASK_MODE == "redact" else f"MASK_{{hmac_token(str(v).strip(), f'PII:{{col}}', 12)}}"
                )
            )
        )

    assert (cleaned_raw["Token_Code"] == cleaned_masked["Token_Code"]).all(), "Token_Code parity failed"
    return cleaned_raw, cleaned_masked
"""

    r_code = """library(dplyr)
library(digest)

salt <- Sys.getenv("MAREC_HMAC_SALT", unset = "MAREC-LOCAL-SALT-2026")

add_tokens_and_audit <- function(raw_df, masked_df) {
  # Verify 1:1 Token_Code parity and identical IDs
  parity <- raw_df %>%
    select(Token_Code, any_of(c("Record_UID", "Employee_ID", "Supervisor_ID"))) %>%
    inner_join(
      masked_df %>% select(Token_Code, any_of(c("Record_UID", "Employee_ID", "Supervisor_ID"))),
      by = "Token_Code",
      suffix = c("_raw", "_masked")
    )

  stopifnot(nrow(parity) == nrow(raw_df))
  parity
}
"""

    powerbi_dax = """// DAX Measures & Relationship Validation for Marec Insights Studio
Row_Parity_Count =
COUNTROWS ( Cleaned_Masked )

Token_Mismatch_Count =
COUNTROWS (
    EXCEPT (
        VALUES ( Cleaned_Raw[Token_Code] ),
        VALUES ( Cleaned_Masked[Token_Code] )
    )
)

Active_Headcount_By_Token =
DISTINCTCOUNT ( Dim_Employee_Bridge[Entity_Token] )

// Recommended Model Relationships:
// 1. Cleaned_Raw[Token_Code]  1 --- 1  Cleaned_Masked[Token_Code]
// 2. Dim_Employee_Bridge[Entity_Token]  1 --- *  Cleaned_Masked[Entity_Token]
// 3. Dim_Employee_Bridge[Entity_Token]  1 --- *  Cleaned_Masked[Supervisor_Token] (Inactive / Org Hierarchy)
"""

    sql_code = """-- PostgreSQL / Neon DDL & Parity Verification
CREATE TABLE IF NOT EXISTS dim_employee_bridge (
    token_code        TEXT PRIMARY KEY,
    record_uid        TEXT NOT NULL,
    entity_token      TEXT,
    supervisor_token  TEXT,
    employee_id       TEXT
);

CREATE TABLE IF NOT EXISTS hris_cleaned_masked (
    record_uid        TEXT NOT NULL,
    token_code        TEXT NOT NULL REFERENCES dim_employee_bridge(token_code),
    entity_token      TEXT,
    supervisor_token  TEXT,
    employee_id       TEXT,
    department        TEXT,
    first_name_masked TEXT,
    last_name_masked  TEXT
);

-- Audit 1:1 row parity between Cleaned_Raw and Cleaned_Masked
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE r.token_code = m.token_code) AS matched_tokens,
    COUNT(*) FILTER (WHERE r.employee_id IS NOT DISTINCT FROM m.employee_id) AS identical_ids
FROM hris_cleaned_raw r
FULL OUTER JOIN hris_cleaned_masked m
    ON r.token_code = m.token_code;
"""

    return {
        "Python": python_code,
        "R": r_code,
        "Power BI (DAX)": powerbi_dax,
        "SQL": sql_code,
    }
