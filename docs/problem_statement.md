# Problem Statement and Proposed Solution — InsureOps

Phase 1 recommendation, 10 Dec 2026. Awaiting approval before Phase 2.

## 1. Recommended problem statement

> **Indian health insurers and their TPAs must process a claims volume that has grown ~16% a year (3.5 crore new claims in FY 2024-25) under much tighter regulatory turnaround rules (1-hour pre-authorisation, 3-hour discharge, 15-day reimbursement decisions, interest for delay). Published IRDAI data shows that most claims are settled within a month, but a persistent tail of aged outstanding claims remains and the data is only annual and industry-level. Operations leaders therefore need a way to (a) read regulator-level claims development and ageing as a benchmark, (b) see where inside their own process claims wait, and (c) translate expected inflow into backlog and staffing decisions before SLA breaches happen.**

InsureOps demonstrates this with real IRDAI aggregates for (a) and a clearly labelled, calibrated synthetic operation for (b) and (c).

### What changed from the original hypothesis
- Kept: fragmentation across hospital / TPA / insurer, and the value of forward-looking planning.
- Narrowed: the problem is **compliance and backlog risk in the tail under rising volume**, not that claims are generally slow (87% are paid within a month).
- Not claimed: that insurers lack analytics tools. Commercial tools exist; we show a focused, transparent combination.
- Parked: root causes of repudiation and partial deductions (₹30k cr a year combined) — the most material financial issue, but **no public data on reasons exists**, so it is listed as future scope.

## 2. Evidence (details and citations in `industry_research.md`)

| # | Evidence | Type | Source |
|---|---|---|---|
| 1 | New health claims 97.5 lakh (2014-15) → 351.9 lakh (2024-25), +261% | Derived from primary | IRDAI Handbook T66 |
| 2 | 1-hour / 3-hour cashless SLAs, 15-day reimbursement, bank rate + 2% delay interest | Regulation | IRDAI Master Circulars May & Sep 2024 |
| 3 | 14% of year-end outstanding claims older than 1 month; ~53,000 older than 6 months (from last requirement) | Derived from primary | T66 |
| 4 | 68% of claims handled through TPAs; TPA-handled claims less often paid within a month (82% vs 98%) — association only | Derived from primary | T66 |
| 5 | Claims are ~69% of general/health grievances; health 64% of Ombudsman complaints | Official statistic (reported) | Lok Sabha reply Jul 2026, CIO |
| 6 | Multiple disconnected claim portals motivated NHCX | Government initiative | NHA / IRDAI |
| 7 | ~4 in 10 survey claimants report rejection/partial settlement; discharge delays | Survey (indicative) | LocalCircles Mar 2026 |

## 3. Scope

**In scope:** health insurance (excl. PA & travel); claims development, ageing, cashless vs reimbursement, TPA vs direct (real, annual, industry-level); stage-level TAT and bottlenecks, SLA risk, monthly/daily inflow forecasting, backlog and capacity scenarios (synthetic, labelled); NL-to-SQL assistant over both, with provenance.

**Out of scope:** fraud detection, underwriting/pricing, claim-level prediction of rejection, insurer-specific claims about real companies' internal operations, life and motor.

## 4. Data feasibility (summary of `data_source_register.md`)

| Need | Source | Status |
|---|---|---|
| Claims development and ageing, 2015-16 → 2024-25 | IRDAI Handbook 2024-25, Table 66 | **Have it.** 5,949 tidy values, QC done |
| Insurer-wise claim status and ageing | Handbook T53 | Have it (all-lines caveat for multi-line insurers) |
| Business context, ICR by segment | T58, T62 | Have it |
| State-wise settlement, cashless vs reimbursement | T72 | Have it |
| IRDAI sample claim-level data | irdaindia.org | **Dead links (404)**; only a 2010 web-archive copy exists |
| Dataful claims development | dataful.in | Sign-in wall; redundant because we have the IRDAI original |
| Stage timestamps, capacity, daily inflow | none public | **Synthetic**, calibrated to T66 aggregates |

### Implication for forecasting
Real data gives **10 annual points** per series. That is enough to describe trends and test naive vs drift vs Holt linear trend on a 2–3 year holdout, but **not** enough for seasonal models (Holt-Winters, SARIMA) or meaningful confidence in multi-step forecasts. Monthly forecasting and model comparison (naive, seasonal naive, moving average, ETS, Holt-Winters, ARIMA with chronological backtest, MAE/RMSE/MAPE vs baseline) will be shown on **synthetic** monthly inflow and labelled as such.

## 5. Proposed solution architecture

```mermaid
flowchart TB
  subgraph Sources
    R1[IRDAI Handbook xlsx<br/>T53, T58, T62, T66, T72]:::real
    S1[Synthetic generator<br/>documented assumptions,<br/>calibrated to T66]:::syn
  end
  subgraph Pipeline [Python]
    I[ingest + tidy<br/>src/data_ingestion.py]
    Q[quality checks<br/>roll-forward, continuity,<br/>bucket sums, plausibility]
    G[generate synthetic tables<br/>seeded, reproducible]
  end
  subgraph DB [SQLite insureops.db]
    RT[(irdai_* tables<br/>REAL, annual aggregate)]
    ST[(syn_* tables<br/>SYNTHETIC: claims, policy,<br/>hospital, events, capacity)]
    V[labelled views<br/>v_irdai_*, v_syn_*]
  end
  subgraph Analytics
    A1[Claims development & ageing]
    A2[Stage TAT, bottlenecks, SLA risk]
    A3[Forecasting with backtest]
    A4[Backlog & capacity scenarios]
  end
  subgraph App [Streamlit, local]
    P[7 pages]
    AI[AI Data Assistant<br/>NL -> schema -> SQL -> validator<br/>-> read-only run -> answer + provenance]
  end
  R1 --> I --> Q --> RT
  S1 --> G --> ST
  RT --> V
  ST --> V
  V --> A1 & A2 & A3 & A4 --> P
  V --> AI
  classDef real fill:#e8f0fb,stroke:#1f4e79
  classDef syn fill:#fbf3e8,stroke:#8a5a00
```

Key design rules:
1. **Two separate data families, never joined.** Real tables are industry annual aggregates; synthetic tables are one fictional insurer. Every view and every chart carries `data_origin` = REAL or SYNTHETIC.
2. **Synthetic calibration targets come from real data** (e.g. 57% cashless, 68% TPA-handled, ~87% paid within a month, ~8% repudiation, ~16% amount disallowed), documented in `assumptions.md`. Calibration is the only link between the two.
3. **Keep IRDAI's ageing buckets** for real data. Synthetic data can use day-level SLA buckets because it has timestamps.
4. **AI assistant:** Google Gemini (free tier) via an API key in an environment variable (`GEMINI_API_KEY`), never hardcoded; SQL validator allows only `SELECT` on an allow-list of views, adds `LIMIT`, sets a timeout, and opens the DB read-only. A deterministic fallback answers ~15 common questions without an LLM. If no table can answer, it says so and names the missing fields.
5. **Stack (all free and open source):** Python, pandas, NumPy, statsmodels, SQLite, Plotly, Streamlit, Mermaid. No paid services, Docker or cloud. Runs locally.

## 6. Success measures for the build
- Real-data figures in the app reconcile exactly to Handbook T66 (automated test).
- Forecasts reported against a naive baseline on a chronological holdout.
- Capacity scenarios satisfy closing = opening + incoming − processed every day.
- AI assistant: 15–20 test questions incl. 3–5 unanswerable ones; zero numbers without a traceable query.

## 7. Limitations to state upfront
- Real data is annual, industry-wide, partly estimated (fractional counts) and has a few reconciliation breaks and one implausible line (penal interest 2024-25).
- Outstanding/repudiated ageing starts at the **last requirement**, hiding pre-document delays.
- All process, capacity and intervention results come from synthetic data and are illustrations of method, not findings about any real insurer.
