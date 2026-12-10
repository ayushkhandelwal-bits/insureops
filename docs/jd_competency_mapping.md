# Competency Mapping: Business Consultant (Insurance)

Mapped to the competencies of a generic insurance Business Consultant role, as described in the project brief. Replace the left column with the exact wording of the target JD before an interview.

| Competency | Evidence in this project | Where to show it |
|---|---|---|
| Insurance domain knowledge | Health claim lifecycle, cashless vs reimbursement, TPA role, IRDAI SLAs (1 h / 3 h / 15 days), ICR, repudiation vs disallowance | `industry_research.md`, Overview page |
| Problem framing | Problem statement grounded in FY25 data (aged tail, new SLAs), with what is and is not knowable from public data | `problem_statement.md`, BRD §2 |
| Requirements gathering & documentation | BRD, FSD with traceability, user stories with acceptance criteria | `BRD.md`, `FSD.md` |
| Process mapping & improvement | AS-IS and TO-BE maps with pain points; wait-time decomposition; bottleneck analysis | `process_maps.md`, Process Analysis page |
| Data sourcing & quality | Real IRDAI tables parsed as published; quality report with PASS/WARN/FAIL; edition cross-check (0 differences) | `data_source_register.md`, `data_quality_report.md` |
| Data analysis (SQL, Python) | SQLite model with views; pandas analytics; 22 synthetic integrity checks | `database/schema.sql`, `src/analytics.py` |
| Forecasting & planning | Baselines vs models on hold-out; intervals; capacity identity simulation; FTE plan | Forecasting page, `methodology.md` |
| KPI design | KPI definitions with sources and formulas | BRD §7 |
| Stakeholder communication | 7-page app for non-technical users; plain-English recommendations; interview deck | App, `interview_prep.md` |
| Responsible use of AI | Text-to-SQL with guardrails, number grounding, refusals, 38 tests | AI page, `ai_assistant_test_results.md` |
| Judgement and integrity | Real vs synthetic labelling; limitations stated; no unmeasured impact claims | `limitations.md`, Recommendations page |
