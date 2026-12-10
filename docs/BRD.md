# Business Requirements Document (BRD)

**Project:** InsureOps — Insurance Claims Intelligence & Operational Decision Support
**Version:** 1.0 · **Status:** Prototype for interview demonstration
**Data labels used throughout:** REAL (IRDAI published), SYNTHETIC (fictional Insurer X), MODEL (forecast), SIMULATED (scenario estimate)

## 1. Business context

Indian health insurance claim volumes grew from 97.5 lakh new claims in FY 2014-15 to 351.9 lakh in FY 2024-25 (REAL, IRDAI Handbook Table 66). Since 2024, IRDAI requires cashless pre-authorisation decisions within 1 hour and discharge authorisation within 3 hours (Master Circular on Health Insurance, 29 May 2024), and reimbursement decisions within 15 days of the last document, with interest at bank rate + 2% for delay (Master Circular on Protection of Policyholders' Interests, 5 Sep 2024).

Most claims are paid within a month, but a tail remains: in FY 2024-25, 14.1% of outstanding claims by count (22.3% by amount) were older than one month, and about 53,000 were older than six months (REAL).

## 2. Problem statement

Claims operations leaders cannot easily (a) benchmark their performance against regulator data, (b) see where claims wait inside their own process, or (c) translate expected claim inflow into backlog and staffing needs before SLAs are breached.

## 3. Objectives

| # | Objective | Measure of success (prototype) |
|---|---|---|
| O1 | Benchmark claims development and ageing against industry data | Real IRDAI KPIs and trends shown for FY15–FY25, reconciled to the Handbook |
| O2 | Identify process bottlenecks and SLA risk | Stage durations, SLA breach rates, query impact and backlog by department (synthetic) |
| O3 | Forecast claim inflow with tested accuracy | Every model compared with naive and seasonal-naive baselines on hold-out data |
| O4 | Estimate staffing for normal and stress scenarios | Backlog simulation and FTE requirement per scenario and month |
| O5 | Let non-technical users ask questions of the data safely | AI assistant answers only from validated SQL results, refuses unsupported questions |

## 4. Stakeholders

| Stakeholder | Interest | Uses |
|---|---|---|
| Head of Claims Operations | SLA compliance, backlog, staffing | Overview, Process Analysis, Forecasting |
| Claims team leads | Daily queues and ageing | Ageing, Process Analysis |
| TPA relationship manager | TPA vs direct performance | Claims Analytics |
| Workforce planning | Monthly FTE plan | Forecasting & Capacity |
| Compliance | Regulatory SLAs, grievances | Process Analysis, Recommendations |
| Senior management | Summary and decisions | Overview, Recommendations, AI assistant |

## 5. Scope

**In scope:** health insurance (excluding personal accident and travel) in India; IRDAI Handbook Tables 53, 62, 66, 72; a synthetic operation for process and capacity analysis; forecasting; scenario simulation; an AI assistant over approved views; a local Streamlit app.

**Out of scope:** claim adjudication or fraud scoring; real insurer or patient-level data; reasons for repudiation or deductions (not published by IRDAI); pricing and underwriting; other lines of business; production deployment.

## 6. Business requirements

| ID | Requirement | Priority |
|---|---|---|
| BR1 | Show annual industry claims development: opening, new, paid, repudiated, closing outstanding, by count and amount | Must |
| BR2 | Show IRDAI ageing buckets for paid, repudiated and outstanding claims, by count and amount | Must |
| BR3 | Compare TPA-handled and directly handled claims, and claim types (cashless, reimbursement, benefit) | Must |
| BR4 | Show stage durations and SLA breach rates for an insurer's process | Must |
| BR5 | Quantify the effect of document queries on turnaround | Must |
| BR6 | Show backlog, utilisation and bottlenecks by department | Must |
| BR7 | Forecast claim inflow with prediction intervals and hold-out accuracy versus baselines | Must |
| BR8 | Simulate backlog and FTE need under inflow, capacity, productivity and query-rate changes | Must |
| BR9 | Answer plain-English questions using only database results, with the SQL and data origin shown | Must |
| BR10 | Label every figure as REAL, SYNTHETIC, MODEL or SIMULATED, and never join real and synthetic records | Must |
| BR11 | Give recommendations with evidence, measurable outcomes and limitations | Should |
| BR12 | Run locally on free tools with no secrets in code | Must |

## 7. KPIs defined

| KPI | Definition | Source |
|---|---|---|
| Claim settlement within 1 month | Paid within 1 month of intimation ÷ claims paid | REAL T66 |
| Outstanding > 1 month | Outstanding claims older than 1 month (from last requirement) ÷ total outstanding | REAL T66 |
| Repudiation rate | Repudiated ÷ (paid + repudiated) | REAL T66 |
| Disallowed % | Disallowed amount ÷ amount claimed on paid claims | REAL T66 |
| Pre-auth SLA breach | Pre-authorisation decisions > 1 hour ÷ decisions | SYNTHETIC |
| Settled within 30 days | Claims settled ≤ 30 days from intimation ÷ settled | SYNTHETIC |
| First-pass query rate | Claims with ≥ 1 document query ÷ claims | SYNTHETIC |
| Utilisation | Claims processed ÷ processing capacity | SYNTHETIC |
| Peak backlog (days) | Maximum closing backlog ÷ average daily capacity | SIMULATED |
| Forecast MAE / MAPE | Mean absolute (percentage) error on hold-out periods | MODEL |

## 8. Assumptions and constraints

- IRDAI health claims statistics are annual and industry/insurer level; monthly or claim-level analysis requires synthetic data (assumptions in `assumptions.md`).
- The synthetic operation is calibrated to real ratios (cashless share, TPA share, repudiation rate, deductions), but its process behaviour is assumed.
- Free tools only; Gemini free tier is optional.

## 9. Risks

| Risk | Mitigation |
|---|---|
| Synthetic results mistaken for real evidence | Labels on every page, chart, answer and table; separate tables; never joined |
| AI assistant states invented numbers | SQL-only answers, number grounding check, refusal message, test suite |
| Forecast over-trusted | Baselines and hold-out metrics shown; intervals shown; annual real forecast labelled as a sense check |
| Published data inconsistencies | Data quality report lists every warning (e.g. roll-forward breaks, implausible penal interest) |

## 10. Benefits (to be validated)

Expected benefits are hypotheses for a pilot on real insurer data: fewer document queries, a smaller aged tail, staffing ahead of seasonal peaks, and faster answers to management questions. No savings are claimed from synthetic results.
