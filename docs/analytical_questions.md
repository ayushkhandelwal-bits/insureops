# Analytical Questions Supported by the Data

Phase 2 output. Each question is tagged with the table that answers it, or with why it cannot be answered from real data.

## A. Answerable from REAL IRDAI data

| # | Question | Table | Grain / caveat |
|---|---|---|---|
| A1 | How many health claims were registered, paid, repudiated and outstanding each year, FY15–FY25? | t66 | Industry, annual |
| A2 | How has the year-end outstanding stock (count and ₹) changed? | t66 | Small restatement breaks before FY22 |
| A3 | What share of paid claims was paid within 1 month, 1–3 months, etc.? | t66 | IRDAI buckets; paid ageing from first intimation |
| A4 | How old is the year-end outstanding stock, and is the >6-month tail shrinking? | t66 | Ageing from last requirement |
| A5 | How quickly are repudiations decided? | t66 | FY24 spike in 6–12 month repudiations |
| A6 | Cashless vs reimbursement mix of new claims, paid claims, repudiations | t66 | Compare from FY 2016-17 (classification change) |
| A7 | TPA-handled vs directly handled: volume share, speed, repudiation rate | t66 | Association only; insurer mix differs by channel |
| A8 | How much was disallowed (partial deductions) and how does it compare with amount paid? | t66 | FY 2020-21 onward, amount only |
| A9 | Average claim size paid, by channel and type | t66 | Amount ÷ count |
| A10 | Stand-alone health insurers: claims intimated, paid, repudiated, outstanding, % paid within 3 months | t53 | Health-only for SAHIs; all lines for other insurers |
| A11 | Incurred claims ratio by insurer and segment (group, individual, government) | t62 | Handbook basis; a few negative NEP cells |
| A12 | State-wise claims paid, cashless vs reimbursement, individual vs group | t72 | Excludes government schemes; FY21–FY25 |

## B. Answerable only from SYNTHETIC data (clearly labelled)

| # | Question | Why not real |
|---|---|---|
| B1 | Stage-wise turnaround (intimation → pre-auth → documents → medical review → approval → settlement) | No public event-level data |
| B2 | How many claims breach the 1-hour / 3-hour / 15-day SLAs, and where? | Same |
| B3 | Number of document queries / repeated requests per claim | Same |
| B4 | Pending workload by department/team | Same |
| B5 | Next 30/90-day claims inflow forecast with confidence intervals | Real series is annual (11 points) |
| B6 | Backlog and staff needed under +20% inflow or −15% capacity | No capacity data published |
| B7 | Effect of an intervention (e.g. document completeness check at intake) on backlog and SLA risk | Simulated scenario only |

## C. Not answerable — assistant must say so

| Question | Missing data |
|---|---|
| Why are claims repudiated / disallowed (reason codes)? | IRDAI does not collect insurer-wise reasons (Lok Sabha reply, Jul 2026) |
| Which hospitals cause most delays? | No hospital-level claim data public |
| Claim-level fraud or rejection prediction | No claim-level real data |
| Monthly or quarterly real claims volumes | Not published for health claims |
| Customer age, diagnosis, product-level claims experience | Not in these tables (Table 58 has policies/lives/premium by segment only) |
| Comparing a real insurer with the synthetic insurer | Different, unrelated data sets |

## D. Forecasting feasibility on real data

- Series available: annual new claims, paid, outstanding (11 points, FY15–FY25), with a COVID break in FY21.
- Feasible: descriptive growth (CAGR), naive / drift / Holt linear trend, compared on a 3-year chronological holdout with MAE and RMSE. Report the result even if the baseline wins.
- Not feasible: seasonal models (no sub-annual data), ARIMA with meaningful order selection (too few points). Monthly forecasting comparison runs on synthetic data and is labelled.
