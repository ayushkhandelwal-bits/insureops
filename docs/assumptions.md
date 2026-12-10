# Assumptions — Synthetic Operational Data (Insurer X)

**Everything in the `syn_*` tables is SYNTHETIC.** It describes one fictional insurer, "Insurer X". It is not, and must never be presented as, data from a real insurer, TPA or hospital. Hospital names are "Fictional Hospital NNNN"; IDs are generated.

Why synthetic data exists: no public source publishes claim-level event timestamps, document queries, staffing or daily inflow (see `data_source_register.md`, S5). The brief asks for stage-level, SLA and capacity analysis, so we model them, document every assumption, and calibrate where real aggregates exist.

Generator: `src/synthetic_generator.py` (seed 42, fully reproducible). Values below are the `ASSUMPTIONS` dictionary in that file.

## 1. Period and volume

| # | Assumption | Value | Basis |
|---|---|---|---|
| A1 | Period | 1 Apr 2023 – 31 Mar 2026 (FY24–FY26), cut-off 31 Mar 2026 | Three full financial years give 36 monthly points for forecasting |
| A2 | Scale | ~62 claim intimations/day in FY24 | Scale choice only (a mid-size book); ratios matter, not size |
| A3 | Growth | 16% a year | **Calibrated:** IRDAI T66 new-claims CAGR FY16→FY25 ≈ 16% |
| A4 | Monthly seasonality | Peak Jul–Oct (+7% to +15%), trough Feb (−8%) | **Assumption:** monsoon vector-borne illness. Not verified with public monthly claims data, which doesn't exist |
| A5 | Weekday pattern | Mon +8% … Sun −20% | Assumption: elective admissions and intimations cluster early in the week |
| A6 | Randomness | Negative binomial (k = 25) | Real inflow is more variable than Poisson |
| A7 | One-off surge | +22% from 1 Sep to 15 Oct 2024 | Assumption, to test the operation under stress (e.g. dengue outbreak) |

## 2. Claim mix and amounts

| # | Assumption | Value | Basis |
|---|---|---|---|
| B1 | Claim type | 58% cashless, 37% reimbursement, 5% benefit-based | **Calibrated:** T66 FY25 57% / 38% / 4% (+1% mixed) |
| B2 | Handled by TPA | 68% | **Calibrated:** T66 FY25 |
| B3 | Claim amount | Log-normal, median ₹21k cashless / ₹14k reimbursement / ₹45k benefit, σ = 0.9, capped at sum insured | **Calibrated** to T66 FY25 average paid ≈ ₹28,900 (synthetic mean ₹29,277) |
| B4 | Geography | 16 large states, weighted by claims paid | **Calibrated:** T72 FY25 state shares |
| B5 | Policy types | Group 38%, Family floater 30%, Individual 22%, Senior 6%, Top-up 4%; sum insured ₹2–50 lakh | Assumption, broadly consistent with T58 segment mix |
| B6 | Cashless only at network hospitals; 85% of hospitals are network | | Business rule / assumption |

## 3. Process and timings

| # | Stage | Assumption | Basis |
|---|---|---|---|
| C1 | Pre-authorisation (cashless) | Log-normal, median 0.38 h × factors; 12% get a query to the hospital (+1–6 h) | Assumption; SLA 1 h from IRDAI Master Circular May 2024 |
| C2 | Final discharge authorisation | Log-normal, median 1.25 h × factors | Assumption; SLA 3 h (same circular) |
| C3 | Factors | ×1.35 at night (20:00–08:00) and Sundays; ×1.12 when handled by TPA | Assumption (illustrative, not evidence that TPAs are slower) |
| C4 | Length of stay | Geometric, mean 3.2 days | Assumption |
| C5 | Documents | Cashless: hospital sends 1–8 days after discharge. Reimbursement: customer submits 1–15 days after discharge | Assumption |
| C6 | Incomplete documents | First submission incomplete: TPA 30%, in-house 26%; resubmission still incomplete 35%; customer/hospital replies in 2–14 days. Query reasons: discharge summary 28%, itemised bill 24%, investigation reports 20%, KYC/bank 16%, prescription 12% | Assumption. Brief requires repeated requests; IRDAI reports no such statistic |
| C7 | Back-office stages | Document verification → Medical review / bill audit → Claim decision → Settlement payment, each a FIFO queue with finite daily capacity | Model design |
| C8 | Decision | Repudiation: cashless 6.5%, reimbursement 10.5%, benefit 9% | **Calibrated:** T66 FY25 range 5.7–13.2%; synthetic overall 8.3% vs IRDAI 8.3% |
| C9 | Partial deduction | Beta distribution, mean 16% of claimed (0 for benefit claims) | **Calibrated:** T66 FY25 disallowed ≈ 16% of claimed on paid claims; synthetic 14.3% |
| C10 | Reimbursement SLA | Decision within 15 days of the last document received | IRDAI PPHI Master Circular Sep 2024. **Interpretation:** we start the clock at the last document, which is also how IRDAI ages outstanding claims |

## 4. Capacity

| # | Assumption | Value |
|---|---|---|
| D1 | Productivity (claims per FTE per working day) | Doc verification 15, Medical review 13, Approval 32, Settlement 48; daily noise ±8% |
| D2 | Working pattern | Mon–Fri full, Saturday 50%, Sunday closed |
| D3 | Absence | Each FTE absent 7% of days (binomial) |
| D4 | Staffing plan | Set quarterly from the **previous quarter's** average inflow, +10% buffer (one-quarter hiring lag) |

D4 is deliberate: planning on last quarter's volume is a common practice, and with growth plus seasonality it produces backlog build-ups in Q3 (monsoon) each year. This is the operational problem the forecasting and capacity module addresses. It is an assumption, not an observed fact about any insurer.

## 5. Calibration results (synthetic vs IRDAI FY25)

| Measure | Synthetic | IRDAI FY25 (T66) |
|---|---|---|
| Cashless share | 58.2% | 57.1% |
| TPA share | 67.9% | 68.0% |
| Repudiated % of decided | 8.3% | 8.3% |
| Deduction % of claimed (settled) | 14.3% | ~16% |
| Average claim amount | ₹29,277 | ~₹28,900 (avg paid) |
| Settled within 30 days | 91.0% | 87.3% (paid within 1 month) |

Insurer X is on average slightly faster than the industry, but its seasonal backlog peaks (Sep–Oct) push monthly 30-day performance well below average. It is one fictional company, not a benchmark.

## 6. What the synthetic data must not be used for

- Any statement about real insurers, TPAs or hospitals.
- Industry-level conclusions (use `irdai_*` tables).
- "Savings" claims: intervention results are model outputs under these assumptions.
- Joining with IRDAI tables. The only link is that some parameters were calibrated to IRDAI aggregates.
