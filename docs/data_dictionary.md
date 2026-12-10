# Data Dictionary

Two families of data. They are **never joined**.

| Family | Prefix | Origin | Grain |
|---|---|---|---|
| IRDAI Handbook statistics | `irdai_` | **REAL** (published by the regulator) | Annual, industry / insurer / state aggregates |
| Operational model of one fictional insurer | `syn_` | **SYNTHETIC** (generated, Phase 3) | Claim, event, day |

All `irdai_` tables are long format: one row = one published number. `value` is numeric (NULL where IRDAI printed a placeholder), `raw_value` keeps the cell text as published.

---

## irdai_t66_claims_development_ageing (6,435 rows)

Source: Handbook 2024-25 Table 66 (FY 2015-16 → 2024-25) plus FY 2014-15 from Handbook 2023-24 Table 66. Overlapping years in the two editions were compared cell by cell: 5,333 cells, **0 differences**.

| Column | Type | Description | Values / notes |
|---|---|---|---|
| fiscal_year | text | Indian financial year (Apr–Mar) | 2014-15 … 2024-25 (11) |
| section | text | Block of the table | Details of Claims Development; Ageing of Paid claims; Ageing of repudiated claims; Ageing of outstanding claims |
| line_item | text | Row label as published (whitespace cleaned) | 28 items, e.g. "New claims registered during the FY", "Claims outstanding between 1-3 months" |
| handling | text | Who serviced the claim | TPA, Direct (insurer in-house), Grand Total |
| claim_type | text | Settlement mode | 2014-15 & 2015-16: Cashless, Reimbursement, Benefit Based, Total. 2016-17 on: Only Cashless, Only Reimbursement, Both Cashless and Reimbursement, Benefit Based, Total. Grand Total rows carry Total only |
| measure | text | Number or Amount | Number = count of claims; Amount = ₹ lakh |
| value | real | Published value | Some counts are fractional (estimates) |
| raw_value | text | Cell text as published | |
| source_edition | text | Which handbook the row came from | Handbook 2023-24 (FY 2014-15 only) / Handbook 2024-25 |
| unit | text | | claims / INR lakh |
| data_origin | text | | REAL |

Definitions (IRDAI notes on the table): ageing of **paid** claims is counted from the date of **first intimation**; ageing of **repudiated and outstanding** claims from the date of **receipt of the last requirement**. "Claims Disallowed" (partial deductions, amount only) is reported from FY 2020-21. Penal interest = interest paid for delayed settlement.

Key: (fiscal_year, section, line_item, handling, claim_type, measure).

## irdai_t53_insurer_claims_status (2,116 rows)

Source: Handbook 2024-25 Table 53 "Status of Claims of General and Health Insurers", FY 2020-21 → 2024-25.

| Column | Type | Description |
|---|---|---|
| fiscal_year | text | 2020-21 … 2024-25 |
| insurer_group | text | Public Sector / Private Sector / Specialized / Stand-alone Health Insurers |
| insurer | text | Company name (footnote marks removed) or group total row |
| is_total_row | bool | True for "… Total" rows |
| block | text | "Number of Claims" or "Age Analysis of Number of Claims Paid (%)" |
| metric | text | O/S at start, intimated/booked, paid, repudiated, closed, O/S at end; or ageing bucket (<3 m, 3–6 m, 6 m–<1 y, 1–<3 y, 3–<5 y, ≥5 y) |
| value / raw_value | real / text | 96 placeholder cells ('-', '--') → NULL |
| unit | text | claims or % of claims paid |
| scope | text | **"Health only" for stand-alone health insurers; "All general lines" for others** |
| data_origin | text | REAL |

Caution: for multi-line general insurers this is motor + fire + health etc. Use only SAHI rows for health comparisons. "Claims closed" means closed without payment or repudiation.

## irdai_t62_insurer_segment_icr (4,963 rows)

Source: Handbook 2024-25 Table 62, health excl. PA & travel, FY 2015-16 → 2024-25.

| Column | Type | Description |
|---|---|---|
| fiscal_year | text | 2015-16 … 2024-25 |
| insurer_group, insurer, is_total_row | | as above; "Grand Total" = industry |
| segment | text | Normalised: Government schemes; Group (excl. government); Individual family floater; Individual (non-floater); Total |
| segment_as_published | text | Original heading (IRDAI renamed segments over the years) |
| metric | text | Net Earned Premium; Claims Incurred (Net); Incurred Claims Ratio |
| value | real | ₹ lakh, or ratio where 1.0 = 100% |
| unit, data_origin | | |

## irdai_t72_state_claim_settlement (3,700 rows)

Source: Handbook 2024-25 Table 72, FY 2020-21 → 2024-25. **Excludes government-sponsored schemes.**

| Column | Type | Description |
|---|---|---|
| fiscal_year | text | 2020-21 … 2024-25 |
| state | text | 36 States/UTs + "Total" |
| is_total_row | bool | |
| business | text | Individual Business; Group Business excl. Govt Sponsored Schemes |
| basis | text | Indemnity; Benefit Based; Total |
| settlement_mode | text | Cashless; Reimbursement; Both Cashless & Reimbursement; Benefit Based; Total |
| metric | text | claims_paid_count / claims_paid_amount |
| value | real | claims or ₹ lakh |

## Raw files kept for audit (`data/raw/irdai/`)

`hb2425_table{53,58,62,66,72,77}_*.csv`, `hb2324_table66_*.csv` — cell-for-cell extraction of the published Excel sheets. Tables 58 (policies, lives, premium) and 77 (TPA network hospitals) are kept raw for context; they are not modelled yet.

---

## Synthetic tables (`syn_`) — SYNTHETIC, Insurer X (fictional)

Generated by `src/synthetic_generator.py` (seed 42). Assumptions: `assumptions.md`. Every row has `data_origin = 'SYNTHETIC'`.

### syn_policy (45,759 rows) — PK policy_id
| Column | Type | Description |
|---|---|---|
| policy_id | text | P000001… |
| customer_id | text | C000001… (one customer per policy) |
| policy_type | text | Individual, Family Floater, Group, Senior Citizen, Top-up / Super top-up |
| sum_insured | real | ₹ |
| policy_start_date / policy_end_date | date | One-year term |
| premium_amount | real | ₹, annual |

### syn_hospital (401 rows) — PK hospital_id
| Column | Type | Description |
|---|---|---|
| hospital_id, hospital_name | text | H0001, "Fictional Hospital 0001" |
| city, state | text | Real Indian city/state names, weighted by IRDAI T72 |
| hospital_category | text | Multi-speciality, Single-speciality, Nursing home, Day-care centre |
| is_network | int | 1 = network (cashless allowed) |

### syn_claim (86,284 rows) — PK claim_id, FK policy_id, hospital_id
| Column | Type | Description |
|---|---|---|
| claim_id | text | CLM0000001… |
| claim_type | text | Cashless, Reimbursement, Benefit |
| handled_by | text | TPA, In-house |
| claim_amount / approved_amount | real | ₹ claimed / ₹ approved (0 if repudiated, NULL if undecided) |
| claim_status | text | Settled, Repudiated, Outstanding (at 31 Mar 2026) |
| claim_received_date | timestamp | Intimation |
| claim_channel | text | Hospital insurance desk, Mobile app, Email, Branch, Call centre |
| city, state | text | Of the hospital |
| admission_date, discharge_date | timestamp | |
| documents_first_received | timestamp | First document submission |
| decision_date, settlement_date | timestamp | NULL until reached |
| current_stage | text | Closed, a back-office department, or Awaiting documents |
| doc_queries | int | Number of incomplete-document queries raised |

### syn_claim_event (679,507 rows) — PK event_id, FK claim_id
| Column | Type | Description |
|---|---|---|
| event_name | text | Claim intimation; Pre-authorisation decision; Final (discharge) authorisation; Documents submitted; Document verification; Additional documents received; Medical review / bill audit; Claim decision; Settlement payment |
| assigned_department | text | Intake, Pre-authorisation, Final Authorisation, Document Verification, Medical Review, Claims Approval, Settlement |
| assigned_stakeholder | text | TPA, Insurer claims team, Insurer medical team, Insurer finance, Hospital, Policyholder |
| event_start_time | timestamp | When the work item reached the stage (queue entry) |
| event_end_time | timestamp | Completion; NULL if In progress at cut-off |
| event_status | text | Completed, Query raised, In progress |
| remarks | text | e.g. "Discharge summary missing", "Approved with deductions" |
| additional_information_requested | int | 1 if a query was raised |
| sla_hours | real | 1 (pre-authorisation), 3 (discharge authorisation), else NULL |
| sla_breached | int | 1 if duration > sla_hours |

Note: the 15-day reimbursement SLA is measured from the last document received to the claim decision across several events, so it is computed in analytics (`src/analytics.py`), not stored on one event.

### syn_capacity_daily (4,384 rows) — PK (date, department)
| Column | Type | Description |
|---|---|---|
| date | date | 1 Apr 2023 – 31 Mar 2026 |
| department | text | Document Verification, Medical Review, Claims Approval, Settlement |
| planned_staff / available_staff | int | Rostered FTE / present FTE |
| daily_processing_capacity | int | Claims that can be processed that day |
| claims_received / claims_processed | int | Work items in / out |
| opening_backlog / closing_backlog | int | Queue length; closing = opening + received − processed (enforced by CHECK constraint) |

## Views

| View | Origin | Purpose |
|---|---|---|
| v_irdai_claims_development_annual | REAL | Industry annual development, counts and ₹ crore |
| v_irdai_ageing | REAL | Ageing buckets (IRDAI definitions) by year, channel, type |
| v_irdai_channel_type | REAL | TPA vs direct × claim type |
| v_irdai_sahi_claims_status | REAL | Stand-alone health insurers, health-only |
| v_irdai_icr | REAL | ICR by insurer and segment (%) |
| v_irdai_state_settlement | REAL | State × business × settlement mode |
| v_syn_claims | SYNTHETIC | Claim with policy type, hospital category, fiscal year, age, days to settlement |
| v_syn_stage_durations | SYNTHETIC | Work stages with duration in hours and SLA flags |
| v_syn_daily_inflow / v_syn_monthly_inflow | SYNTHETIC | Inflow series for forecasting |
| v_syn_capacity | SYNTHETIC | Daily capacity with utilisation |
| v_syn_open_claims | SYNTHETIC | Claims outstanding at cut-off with age |
