# Limitations

## Real data
1. **Annual, industry-level only.** There is no monthly, insurer-by-stage or claim-level detail, and no reasons for repudiation or deduction.
2. **Ageing definitions differ.** Paid claims are aged from first intimation; outstanding and repudiated claims from the last requirement. Time spent chasing documents before the last requirement is invisible.
3. **Reported numbers have quality issues.** 328 fractional counts (estimates), small roll-forward and continuity breaks before FY22, and implausible penal-interest amounts in FY23 and FY25 (₹22,103 cr in FY25). We flag these and exclude them from headlines (`data_quality_report.md`).
4. **Table 53 scope.** It covers all lines for multi-line general insurers; only stand-alone health insurer rows are health-only.
5. **Basis differences.** Handbook ICR (87.0% FY25) differs from the Annual Report figure (85.34%). We cite the source used for each number.
6. **No explicit open licence** was found on irdai.gov.in. We treat the data as public statistics used with attribution, for non-commercial demonstration.
7. **The IRDAI sample claim-level data is no longer available** (all links return 404).

## Synthetic data
8. Insurer X is fictional. Stage-level findings show the **method**. They are not evidence about real insurers, TPAs or hospitals.
9. Several parameters are assumptions without a public benchmark: seasonality, query rates, productivity, hiring lag and SLA timings. Changing them changes the findings. The seasonal backlog, for example, follows directly from assumptions A4 and D4.
10. Calibration matches industry ratios, not any single insurer's operation.
11. The most recent months are right-censored. Claims received in Feb–Mar 2026 that are still open are excluded from "settled within 30 days", which flatters those months.

## Models
12. The real annual forecast has 8 training points and a COVID break, so it shows direction only.
13. Capacity scenarios are deterministic expected values. They ignore day-to-day randomness, priority rules and skill mix, so real backlogs would be more volatile.
14. The intervention effect (15% query rate) is an assumption about what a completeness check could achieve. Its benefit is estimated from the model's own query/turnaround relationship and would need a pilot to confirm.

## AI assistant
15. The LLM can misread a question. Mitigations: SQL is shown, results come only from executed queries, validation blocks unsafe SQL, and the assistant refuses questions that the schema can't answer. The free Gemini tier has rate limits; without a key, a smaller deterministic question set is used.
