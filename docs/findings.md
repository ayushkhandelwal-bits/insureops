# Findings

Every number below comes from code in this repository (`src/analytics.py`, `src/forecasting.py`, `src/capacity_planning.py`) run on `database/insureops.db`. The findings are grouped by **what kind of evidence** they are.

| Tag | Meaning |
|---|---|
| **[REAL]** | Observed in IRDAI published data |
| **[SYN]** | Observed in the synthetic operation of fictional Insurer X: it shows how the method works, not facts about the industry |
| **[MODEL]** | Forecast output, with tested accuracy |
| **[SIM]** | Simulated scenario under stated assumptions |
| **[VALIDATE]** | Recommendation that needs real-world validation |

---

## 1. Observed in real IRDAI data (Handbook Table 66, health excl. PA & travel, all insurers)

**R1. Volume has nearly quadrupled.** New claims went from 97.5 lakh (FY15) to 351.9 lakh (FY25), +14.3% in FY25 alone. The only fall was FY21 (COVID, −17.6%), followed by +58.7% in FY22. [REAL]

**R2. Speed has improved, but a tail remains.** 87.3% of FY25 paid claims were paid within one month of intimation (77.7% in FY20). At year-end FY25, 85.9% of outstanding claims (by count) were under a month old, up from 63.4% in FY15. [REAL]

**R3. The tail is bigger by value than by count.** In FY25, 14.1% of outstanding claims by **count** were over a month old, but 22.3% by **amount** were. Older claims are larger ones. About 53,000 claims (3.1%) were over six months old. These ages run from the *last requirement* date, so the customer's real wait is longer. [REAL]

**R4. Partial deductions are a big lever.** ₹18,521 cr was disallowed in FY25, against ₹94,248 cr paid. On claims that were paid, 16.4% of the amount claimed was not paid. This share has stayed at 15–18% since IRDAI began reporting it (FY21). Separately, ₹11,412 cr of claims was repudiated (8.3% of decided claims; the FY24 spike was 11.9%). [REAL]

**R5. TPAs handle two-thirds of claims, and their claims are paid more slowly.** 68% of FY25 new claims went through TPAs. 82.2% of TPA-handled paid claims were paid within a month, against 98.4% of directly handled ones. The gap has existed every year since FY15. **This is an association, not a cause**: the insurers that rely on TPAs (mainly the public sector) differ from those that don't. [REAL]

**R6. Cashless is the majority but has plateaued.** Only-cashless claims were 37.7% of new claims in FY17, 55% by FY19, and 57.0% in FY25. Benefit-based claims rose to 4.1%. The IRDAI goal of 100% cashless is far off. [REAL]

**R7. Group health runs at a high loss ratio.** FY25 incurred claims ratio was 92.4% for group (excl. government), 78.8% for individual family floater and 75.3% for individual non-floater (Handbook T62 basis; industry 87.0%). [REAL]

**R8. Large stand-alone health insurers differ a lot.** FY25 year-end outstanding claims as a % of claims intimated ranged from 0.7% to 9.9% among the five large SAHIs, and repudiation from 3.1% to 13.6% (Table 53). Differences in product mix and reporting may explain part of this; it is a prompt for questions, not a ranking. [REAL]

## 2. Observed in the synthetic operation (Insurer X, FY24–FY26) [SYN]

**S1. Document queries drive delay.** 27.7% of claims had at least one incomplete-document query. Settled claims with no query: 99.9% settled within 30 days (cashless). With one query: 92.6%. With two or more: 30.9%. Reimbursement claims with 2+ queries: 22.8%.

**S2. Most of a claim's time is spent before the back office starts.** For FY26 settled claims, 47% of the time to settlement passes before documents first arrive (treatment and submission), and 28% in document verification including queries. Medical review, decision and payment take about 1.3 days each.

**S3. Document Verification is the constraint.** It has the highest utilisation (89%), the largest average backlog (106 items) and the highest peak (822).

**S4. The backlog is seasonal because staffing lags demand.** Monthly 30-day performance drops from ~92% to 82–86% in September each year, when monsoon-season inflow meets staffing planned on the previous quarter. This pattern follows from assumptions A4 and D4: it shows the mechanism, not proof that real insurers behave this way.

**S5. The 1-hour pre-authorisation SLA is the most frequently breached.** 20.6% of pre-authorisations went over 1 hour (TPA 21.5%, in-house 18.8%), mostly where a query went back to the hospital or the request arrived at night. The 3-hour discharge SLA was breached 9.3% of the time. No non-cashless decision exceeded 15 days from the last document.

**S6. Query reasons (illustrative mix):** missing discharge summary 28%, itemised bill 24%, investigation reports 20%, KYC/bank details 16%, prescription 12%.

## 3. Forecasts [MODEL]

**F1. Real annual series (11 points).** On a 3-year hold-out (FY23–FY25), the drift model (MAE 27.6 lakh, MAPE 8.4%) beat naive (64.8 lakh) and Holt (53.7 lakh). The drift projection for FY26 is ~377 lakh new claims. With only 8 training points and a COVID break, this is a direction, not a precise forecast. No interval is shown because one would not be credible.

**F2. Synthetic monthly (36 points).** On a 12-month hold-out, Holt-Winters with multiplicative seasonality had MAE 222 claims/month (MAPE 8.2%), 23% better than seasonal naive (287). ARIMA(1,1,1) with drift was second (MAE 242). Simple smoothing and moving averages did worse than the baseline.

**F3. Synthetic daily.** Over a 56-day hold-out, Holt-Winters with weekly seasonality was only 10% better than naive (MAE 15.2 vs 16.8 claims/day). Day-level noise dominates. Expected intake for the next 30 days (from 1 Apr 2026) is ~2,485 claims; the monthly model gives 2,552 for April (80% interval 2,395–2,698).

**F4. Six-month outlook.** Monthly intake is forecast to rise from 2,552 (Apr 2026) to 3,750 (Sep 2026) because of growth plus the monsoon peak.

## 4. Capacity scenarios, Apr–Sep 2026, current staff of 32 FTE [SIM]

| Scenario | Doc-verification peak backlog | Peak backlog (days of work) | Days with >2 days backlog | FTE needed* | Gap |
|---|---|---|---|---|---|
| A. Normal | 1,554 | 9.3 | 48 | 39 | +7 |
| B. Inflow +20% | 5,699 | 34.3 | 141 | 45 | +13 |
| C. Capacity −15% | 4,326 | 30.6 | 129 | 44 | +12 |
| D. Completeness check at intake (first-query rate 27.7% → 15%) | 417 | 2.5 | 5 | 37 | +5 |
| E. +20% inflow with intervention | 2,123 | 12.8 | 72 | 42 | +10 |

\*Smallest staffing that keeps every department's backlog within 2 days of its capacity over the horizon.

**C1.** If staffing stays at the March level, the backlog builds from June and peaks in September (Scenario A). The monthly plan calls for +3 FTE by May, +7 by July and +14 by September, at 85% target utilisation.

**C2.** Under these assumptions, cutting first-submission document queries from 27.7% to 15% lowers document-verification workload by 14% (26,428 → 22,811 items). Peak backlog falls from 1,554 to 417, and FTE needed drops by 2. It also raises the estimated share of claims settled within 30 days from 91.4% to 95.3% (based on the observed relationship between query count and turnaround, excluding queue effects).

## 5. Recommendations [VALIDATE]

1. **Measure document completeness at first submission** as a KPI by hospital, TPA and channel. Evidence: R3 and R5 (real), S1 and S3 (synthetic). Expected outcome: fewer queries and a smaller aged tail. Test on a pilot before any rollout.
2. **Plan staffing on the forecast, not the last quarter.** Evidence: S4, C1. Expected outcome: September backlog within 2 days. Validate against the insurer's own inflow history.
3. **Monitor ageing by value as well as count**, and run an aged-claim review for claims over 30 days old. Evidence: R3.
4. **Track the pre-authorisation SLA by hour of day and query flag.** Evidence: S5. Validate with real authorisation logs.
5. **Ask TPAs for stage-level data** (or use NHCX messages) so the R5 gap can be explained rather than just observed.

What these recommendations cannot claim: industry-wide savings, causal effects of TPAs, or reasons for repudiation and deduction, which IRDAI does not publish.

## 6. Headline results (percentages, for summaries)

Computed from `data/processed/capacity_scenarios.csv`, `forecast_metrics.csv` and Table 66. The label after each line says what kind of number it is.

| Result | Value | Calculation | Type |
|---|---|---|---|
| Growth in new health claims, FY15 → FY25 | +261% (97.5 → 351.9 lakh) | (351.85 − 97.46) / 97.46 | REAL |
| Outstanding claims older than 1 month, FY25 | 14.1% by count, 22.3% by amount | IRDAI ageing buckets | REAL |
| Paid within 1 month: TPA vs direct, FY25 | 82.2% vs 98.4% (TPAs handle 68% of claims) | T66 by handler | REAL |
| Forecast error vs best baseline (12-month hold-out) | 22.7% lower MAE (221.5 vs 286.8); MAPE 8.2% | Holt-Winters vs seasonal naive | MODEL (synthetic series) |
| Intake completeness check (query rate 27.7% → 15%) vs normal conditions: peak document-verification backlog | −73% (1,554 → 417 claims; 9.3 → 2.5 days of capacity) | Scenario D vs A | SIMULATED |
| Same: days with backlog above 2 days of capacity | −90% (48 → 5 of 183 days) | Scenario D vs A | SIMULATED |
| Same: total backlog at end of horizon | −42% (2,851 → 1,664) | Scenario D vs A | SIMULATED |
| Same: extra staff needed | −29% (+7 → +5 FTE) | Scenario D vs A | SIMULATED |
| Same: estimated claims settled within 30 days | +3.9 pp (91.4% → 95.3%) | query-mix model | SIMULATED |
| +20% claims inflow vs normal: peak backlog | +267% (1,554 → 5,699); staff need 39 → 45 FTE | Scenario B vs A | SIMULATED |
| AI assistant test suite | 38 / 38 pass (100%), incl. 10 SQL attacks and 5 required refusals | tests/test_ai_assistant.py | TEST |

Simulated results come from a model of a fictional insurer. They show the size of effect the method can detect, not a measured outcome at a real insurer.
