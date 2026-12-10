# Functional Specification Document (FSD)

**Project:** InsureOps · **Version:** 1.0 · Traces to `BRD.md` requirement IDs (BR1–BR12)

## 1. System overview

A local Streamlit application over a single SQLite database. A Python pipeline ingests IRDAI tables, runs quality checks, generates the synthetic Insurer X operation, builds the database, validates it, and produces forecast and scenario outputs. Pages read only through approved views and helper functions.

## 2. Functional requirements

| ID | Function | Detail | BR |
|---|---|---|---|
| FR1 | IRDAI ingestion | Parse Handbook Tables 53, 62, 66, 72 as published (multi-row headers, placeholders kept in `raw_value`), tidy long format, FY 2014-15 from the 2023-24 edition | BR1–BR3 |
| FR2 | Data quality checks | Totals, sums of buckets, TPA + Direct = Total, roll-forward continuity, negatives, duplicates; outcome PASS/WARN/FAIL in `data_quality_report.md` | BR10 |
| FR3 | Synthetic generation | Policies, fictional hospitals, claims, event log, daily department capacity; FIFO queue simulation; seed 42 | BR4–BR6 |
| FR4 | Synthetic validation | 22 integrity checks (keys, dates in order, capacity identity) plus calibration to real ratios | BR10 |
| FR5 | Database | `database/schema.sql`: `irdai_*` and `syn_*` tables with keys and CHECK constraints; views per analysis; `model_*` output tables | All |
| FR6 | Claims analytics page | FY range filter; KPIs; development, amount, cashless mix, TPA vs direct, ICR charts | BR1, BR3 |
| FR7 | Ageing page | Filters: claim state, measure, handler, claim type; stacked ageing; >1 month trend; count vs amount | BR2 |
| FR8 | Process analysis page | Process flow; SLA breach by handler; time decomposition; query impact; query reasons; bottleneck table; backlog by department; open claims by age | BR4–BR6 |
| FR9 | Forecasting | Baselines (naive, seasonal naive, drift, moving average) and models (SES, Holt, Holt-Winters, ARIMA, ETS); chronological hold-out; MAE, RMSE, MAPE; 80/95% intervals | BR7 |
| FR10 | Capacity simulation | Daily per department: closing = opening + incoming − processed, processed = min(opening + incoming, capacity); scenarios A–E; FTE needed so backlog ≤ 2 days of capacity; monthly plan at 85% utilisation; interactive sliders | BR8 |
| FR11 | AI assistant | Out-of-scope check → text-to-SQL (Gemini, or rules without a key) → validation → execution → grounded answer + SQL + table + chart + origin badges | BR9 |
| FR12 | SQL safety | Single SELECT/WITH only; forbidden keywords; allow-list of views and model tables; SQLite authorizer; read-only connection; outer LIMIT 1000; 5 s timeout; `customer_id` blocked | BR9, BR12 |
| FR13 | Labelling | REAL/SYNTHETIC/MODEL/SIMULATED badges on every page and answer; sidebar legend | BR10 |
| FR14 | Recommendations page | Five recommendations, each with issue, evidence (computed live), implication, action, measurable outcome, limitations | BR11 |
| FR15 | Configuration | `GEMINI_API_KEY`, `GEMINI_MODEL` from environment or local `.env`; nothing hard-coded | BR12 |

## 3. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR1 | Runs locally on Python 3.11+ with free packages only; no cloud or Docker |
| NFR2 | Pages load in under ~15 s on a laptop (cached queries) |
| NFR3 | The assistant cannot modify data (read-only connection; tested) |
| NFR4 | Reproducible: `run_pipeline.py` rebuilds all outputs from raw files with a fixed seed |
| NFR5 | Minimal visual design: white background, navy text, one blue accent, validated colour palette |

## 4. Data model (summary)

| Object | Origin | Grain |
|---|---|---|
| `irdai_claims_development` | REAL | FY × section × line item × handler × claim type × measure |
| `irdai_insurer_claims_status` | REAL | FY × insurer × item |
| `irdai_insurer_segment_icr` | REAL | FY × insurer × segment |
| `irdai_state_claim_settlement` | REAL | FY × state × business × mode × measure |
| `syn_policy`, `syn_hospital`, `syn_claim` | SYNTHETIC | one row per entity |
| `syn_claim_event` | SYNTHETIC | one row per claim stage event |
| `syn_capacity_daily` | SYNTHETIC | day × department |
| `model_*` | MODEL / SIMULATED | forecasts, metrics, scenarios, staff plan |

Full column definitions: `data_dictionary.md`.

## 5. AI assistant behaviour

| Situation | Behaviour |
|---|---|
| Question answerable from approved views | One SELECT; answer text whose numbers all appear in the result; SQL, table, chart and origin shown |
| Question needs data not held (e.g. rejection reasons, fraud, monthly IRDAI figures) | Reply: "The current dataset does not contain sufficient information to answer this question." plus what data would be needed |
| LLM produces SQL that fails validation | Refused with the reason; nothing is run |
| LLM answer text contains a number not in the result | Replaced by a deterministic table summary |
| What-if question (e.g. +20% inflow) | Runs the capacity model and labels the result SIMULATED |
| No API key | Rule engine answers the common questions; others get the refusal message |

## 6. User stories and acceptance criteria

**US1 — Industry benchmark.** As a Head of Claims, I want to see how industry claims volume, settlement and outstanding claims have moved since FY 2014-15, so that I can benchmark my company.
- Given the Claims Analytics page, when I choose a FY range, then KPIs and charts update to that range.
- Values for FY 2024-25 match IRDAI Handbook Table 66.
- The page shows the REAL badge and the source table.

**US2 — Ageing tail.** As a claims team lead, I want outstanding claims by age bucket, by count and by amount, so that I can size the aged backlog.
- I can filter by claim state, handler and claim type.
- A combination IRDAI does not publish shows a message, not an empty chart.
- The ageing basis (first intimation vs last requirement) is stated.

**US3 — SLA risk.** As a compliance manager, I want pre-authorisation, discharge and 15-day decision SLA breach rates by handler, so that I can target the worst areas.
- Breach rates are shown for TPA, in-house and all.
- The page states that data is synthetic and cites the IRDAI circulars defining the SLAs.

**US4 — Document queries.** As an operations manager, I want to see how document queries affect turnaround, so that I can decide whether to invest in intake checks.
- Settled-within-30-days is shown for 0, 1 and 2+ queries by claim type.
- Query reasons are ranked by share.

**US5 — Bottleneck.** As an operations manager, I want backlog and utilisation by department, so that I know where claims queue.
- A table ranks departments by utilisation, mean and peak backlog.
- I can see a monthly backlog trend per department.

**US6 — Forecast.** As a workforce planner, I want a 6-month claims forecast with uncertainty and tested accuracy, so that I can plan staff.
- The forecast shows 80% intervals.
- A table compares each model with naive and seasonal-naive baselines on hold-out data.

**US7 — Scenario.** As a Head of Claims, I want to change inflow, capacity, productivity and query rate and see backlog and FTE need, so that I can prepare for stress conditions.
- Moving a slider re-runs the simulation and updates KPIs, the backlog chart and the monthly FTE gap.
- Results are labelled SIMULATED.

**US8 — Ask the data.** As a senior manager, I want to ask questions in plain English and get answers I can trust, so that I do not need SQL.
- Every answer shows the SQL that was run and the data origin.
- An unsupported question returns the standard refusal message.
- The assistant cannot change the database (tested).

**US9 — Recommendations.** As a consultant, I want recommendations tied to evidence and measurable outcomes, so that the client can test them.
- Each recommendation lists issue, evidence, implication, action, outcome KPI and limitations.
- Numbers on the page are computed from the data, not typed in.

## 7. Test summary

| Area | Test | Result |
|---|---|---|
| Real data | Quality checks (`data_quality_report.md`) | PASS on totals and bucket sums; WARNs documented |
| Synthetic data | 22 integrity checks | 22/22 PASS |
| Forecasting | Hold-out vs baselines | Monthly Holt-Winters MAE 22.7% below seasonal naive |
| AI assistant | 25 questions, 10 SQL attacks, read-only write test, 2 grounding tests | 38/38 pass (`ai_assistant_test_results.md`) |
| App | Each page rendered headless (Streamlit AppTest), assistant buttons and scenario slider exercised | No exceptions |
