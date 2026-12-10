# Methodology

## 1. Pipeline

```mermaid
flowchart LR
  A[IRDAI Handbook xlsx] -->|browser extraction, cell-for-cell| B[data/raw/irdai/*.csv]
  B -->|src/data_ingestion.py| C[data/processed/irdai_*.csv]
  C -->|src/data_quality.py| Q[docs/data_quality_report.md]
  C -->|calibration targets only| G[src/synthetic_generator.py]
  G --> S[data/synthetic/syn_*.csv]
  C & S -->|src/database.py + schema.sql| D[(database/insureops.db)]
  D --> V[src/validate_synthetic.py]
  D --> F[src/forecasting.py]
  F --> P[src/capacity_planning.py]
  D & F & P --> APP[Streamlit app + AI assistant]
```

Run `python run_pipeline.py` to rebuild everything from the raw extracts.

## 2. Real-data analysis
- Tidy long format, one row per published number; no published value is edited.
- Ratios are derived explicitly: repudiation rate = repudiated ÷ (paid + repudiated); paid-within-1-month = bucket ÷ paid; disallowed share = disallowed ÷ (paid + disallowed).
- IRDAI ageing buckets are kept as published (<1 m, 1–3 m, 3–6 m, 6–12 m, 1–2 y, >2 y), with their different start points (first intimation vs last requirement).
- Claim-type comparisons start in FY17 because the classification changed.
- TPA vs direct differences are reported as associations.

## 3. Synthetic operation
Day-by-day queue simulation (see `assumptions.md`). Delay comes from workload vs capacity and from document queries, not from hard-coded waiting times. The event log and the capacity table come from the same simulation, so they reconcile by construction (validated).

## 4. Process analysis
- Stage duration = event end − event start (start = work item reaches the stage, so queue wait is included).
- SLAs: pre-authorisation ≤ 1 h, discharge ≤ 3 h (May 2024 circular); non-cashless decision ≤ 15 days from the last document (Sep 2024 circular, our interpretation).
- Time decomposition for settled claims: intimation → first documents → verification complete → medical review → decision → payment.
- Bottleneck = stage with the highest utilisation and backlog. We don't infer causes from correlation; query count vs turnaround is shown as an association inside a model in which we know the mechanism.

## 5. Forecasting
- Chronological hold-out only: real annual 3 years; synthetic monthly 12 months; synthetic daily 56 days.
- Baselines: naive and seasonal naive. Candidates: moving average, simple exponential smoothing, Holt, Holt-Winters, ARIMA(1,1,1) with drift.
- Metrics: MAE, RMSE, and MAPE (only when the actuals contain no zeros).
- A model is called better only if it beats the best baseline on the hold-out. Results are in `data/processed/forecast_metrics.csv`.
- Final models are refitted on all data. Prediction intervals come from ETS state-space models (statsmodels `ETSModel`).

## 6. Capacity planning
- Per department per day: processed = min(opening + incoming, capacity); closing = opening + incoming − processed.
- Incoming: forecast claims × stage load factor. Document verification load = 1 + first-query rate ÷ (1 − 0.35), the expected number of passes.
- Capacity = staff × (1 − absence 7%) × productivity × efficiency × weekday factor.
- Staff required = smallest staffing that keeps the backlog within 2 days of capacity. Monthly plan = FTE at 85% target utilisation.
- Scenarios: normal, +20% inflow, −15% capacity, completeness-check intervention, and +20% inflow with the intervention. These are deterministic expected-value simulations.

## 7. AI assistant
Natural-language question → intent and schema context → SQL generation (Gemini, or a deterministic rule set without a key) → validation (SELECT-only, allow-listed views, single statement, LIMIT) → read-only execution → answer built from the result table, with the SQL, data origin and period shown. Details in `FSD.md`.
