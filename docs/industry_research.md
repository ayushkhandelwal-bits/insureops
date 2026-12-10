# Industry Research — Indian Health Insurance Claims Operations

Phase 1 deliverable, InsureOps. Prepared 10 Dec 2026.

Each statement is tagged:
**[F]** established fact from a primary source · **[R]** research/survey finding or secondary report · **[D]** derived by us from primary data (calculation shown in the data register) · **[H]** hypothesis · **[A]** project assumption.
Reference numbers [n] point to `references.md`.

---

## 1. Market structure (A)

- **[F]** Health premium (excl. PA & travel) FY 2024-25: **₹1,27,417 crore**, up **9.19%**, i.e. **41.4%** of all non-life premium — the largest non-life line, ahead of motor (₹99,093 cr). Split: public sector insurers ₹45,860 cr, private general insurers ₹43,144 cr, stand-alone health insurers (SAHIs) ₹38,414 cr. Source: IRDAI Annual Report 2024-25 as reported [7]. *Relevance:* health is now the biggest claims-operations workload in general insurance.
- **[F]** Incurred claims ratio, health FY 2024-25: **85.34%** overall, SAHIs **68.06%** [7]. *Relevance:* margins are thin, so claims cost and claims-handling cost both matter.
- **[F]** Three insurer types sell health: PSU general insurers, private general insurers, and SAHIs. Group health (mostly employer) is a large share of lives; individual products are sold through agents, brokers, banks and online [1, T58].

## 2. Business model and key concepts (B, Section 4A of brief)

An insurer collects **premium** in advance in exchange for paying covered medical costs up to the **sum insured**. It makes money when premium plus investment income exceeds **claims + expenses + commissions**. Key measures:

| Term | Plain meaning |
|---|---|
| Underwriting | Deciding whom to cover and at what price |
| Incurred claims ratio (ICR) / loss ratio | Claims incurred ÷ net earned premium |
| Claim frequency / severity | Claims per policy (or life) / average amount per claim |
| Claims outstanding | Claims intimated but not yet paid or rejected at a date |
| Repudiation | Whole claim rejected (e.g. exclusion, non-disclosure) |
| Disallowance / deduction | Part of a claim not paid (e.g. non-payable items, room-rent proportionate deduction) |
| Reinsurance | Insurer insuring part of its own risk with a reinsurer |
| TPA | Third-Party Administrator: IRDAI-licensed intermediary that services claims (cashless authorisation, bill audit, hospital network) for insurers |

Products: individual, family floater, group, senior citizen, critical illness (benefit-based: fixed payout on diagnosis), top-up / super top-up (pay above a deductible). Policy lifecycle: acquisition → quote → proposal → underwriting → issuance → premium → servicing → claim → renewal.

## 3. Claims process (D, E, F)

- **[F]** **Cashless:** insured is treated at a network hospital; hospital sends a pre-authorisation request to the insurer/TPA; insurer approves an amount; at discharge the hospital sends the final bill for **final (discharge) authorisation**; insurer/TPA settles with the hospital. **Reimbursement:** insured pays the hospital, then submits documents; insurer assesses and pays the insured.
- **[F]** Since the IRDAI Master Circular on Health Insurance (29 May 2024): pre-authorisation decision **within 1 hour**, discharge authorisation **within 3 hours** (excess hospital charges caused by delay borne by the insurer from shareholders' funds), systems in place by **31 Jul 2024**, aim for **100% cashless**, insurers/TPAs to **collect documents from the hospital** instead of the policyholder, and **no repudiation without approval of a claims review committee** [2, 3].
- **[F]** Reimbursement claims: decide **within 15 days** of claim submission (earlier rule: 30 days from last document). Late settlement attracts **interest at bank rate + 2%** from intimation date. Policyholder Protection Master Circular, 5 Sep 2024 [4].

```mermaid
flowchart LR
  A[Admission at network hospital] --> B[Hospital/TPA desk sends pre-auth request]
  B --> C{Insurer/TPA review<br/>SLA 1 hour}
  C -- query --> B
  C -- approve / partial --> D[Treatment]
  C -- deny --> R[Reimbursement route or<br/>claims review committee]
  D --> E[Final bill + discharge summary]
  E --> F{Final authorisation<br/>SLA 3 hours}
  F -- deductions explained --> G[Patient discharged]
  G --> H[Hospital submits documents]
  H --> I[Bill audit / medical scrutiny]
  I --> J[Settlement to hospital]
  J --> K[Claim closed; outstanding cleared]
```

Stakeholders per stage: hospital insurance desk, TPA (pre-auth doctors, bill auditors), insurer claims team and medical team, claims review committee, finance (payment), policyholder, IRDAI (rules, data returns), Ombudsman (disputes).

## 4. What the real data says about claims performance (G, H)

From IRDAI Handbook 2024-25, Table 66 (all insurers, health excl. PA & travel) [1]:

| FY | New claims (lakh) | Paid (lakh) | Repudiated (lakh) | Closing O/S (lakh) | Amount paid (₹ cr) | Disallowed (₹ cr) |
|---|---|---|---|---|---|---|
| 2015-16 | 92.2 | 80.4 | 10.4 | 7.1 | 21,759 | n/r |
| 2019-20 | 183.8 | 167.7 | 15.2 | 16.1 | 40,026 | n/r |
| 2020-21 | 151.4 | 140.3 | 12.4 | 14.7 | 43,355 | 8,917 |
| 2023-24 | 307.9 | 268.6 | 36.4 | 20.7 | 83,493 | 15,100 |
| 2024-25 | 351.9 | 326.0 | 29.5 | 17.1 | 94,248 | 18,521 |

Observations:
1. **[D] Volume growth:** new claims rose **3.8×** in nine years (~**16% a year** compound) to **3.52 crore** in 2024-25 (dip in 2020-21 = COVID deferral of elective care).
2. **[D] Speed is mostly good:** 87.3% of claims paid in 2024-25 were paid **within one month** of first intimation (up from 77.7% in 2019-20). 85.9% of year-end outstanding claims were less than a month old.
3. **[D] But there is a persistent tail:** 14.1% of year-end outstanding claims (~2.4 lakh) were older than one month, and ~3.1% (~53,000) older than six months, measured from the *last requirement* date, so real customer waiting time is longer.
4. **[D] Partial deductions are large:** ₹18,521 cr disallowed vs ₹94,248 cr paid in 2024-25. On paid claims, roughly 16% of the claimed amount was not paid. This is a cost-control lever for insurers and a top dispute driver for customers.
5. **[D] Repudiation:** 29.5 lakh claims (₹11,412 cr) rejected in 2024-25; 8.3% of decided claims. 2023-24 was a spike (36.4 lakh), with 21.9% of those rejections taking 6–12 months.
6. **[D] Mix:** 57% of new claims were cashless-only, 38% reimbursement-only, 4% benefit-based; **68% are handled through TPAs**.
7. **[D] TPA vs direct (association, not causation):** 82% of TPA-handled paid claims were paid within a month vs 98% of directly handled ones (2024-25). Insurer mix differs between channels (large PSU insurers rely more on TPAs), so this cannot be read as "TPAs are slower".
8. **[F]** A Lok Sabha reply (24 Jul 2026) summarised FY 2024-25 as 3.26 crore claims, **87% settled, 8% repudiated, ~5% pending**, and confirmed IRDAI **does not collect insurer-wise reasons for rejection** [5].

## 5. Operational bottlenecks and customer evidence (I)

- **[F]** Bima Bharosa grievances FY 2024-25: **2,57,790** (up ~20%); claims are ~**69%** of general/health grievances. Ombudsman: 53,184 complaints, **~64% health** [5].
- **[R]** LocalCircles survey (Mar 2026, 54,000+ responses, 323 districts): about **4 in 10** claimants said claims were rejected or only partly settled; reports of hours-long waits for discharge approval and repeated document requests [8]. Self-selected online survey — indicative, not representative.
- **[R]** NHA/IRDAI's National Health Claims Exchange (NHCX) exists because claims move across **multiple disconnected portals** between hospitals, TPAs and insurers, causing delays; 33+ insurers onboarded by early 2025 [9]. This is direct support for the "fragmented information across stakeholders" part of the hypothesis.
- **[F]** Largest TPA (Medi Assist) processed ~**8.9 million** claims in FY25 [10]. Scale shows why workload planning matters.

## 6. Regulation and SLA summary (J)

| Event | Timeline | Source |
|---|---|---|
| Cashless pre-authorisation decision | ≤ 1 hour | Master Circular on Health, 29 May 2024 [2] |
| Final discharge authorisation | ≤ 3 hours (else insurer bears extra charges) | same |
| Reimbursement claim decision (no investigation) | ≤ 15 days from submission | PPHI Master Circular, 5 Sep 2024 [4] |
| Delay penalty | Bank rate + 2% interest from intimation | [4] |
| Grievance resolution | ≤ 14 days | [4] |
| Rejection governance | Only with claims review committee approval | [2] |

## 7. Digital transformation (K)

Industry moves: NHCX standard claims exchange [9]; TPA automation and AI for fraud and adjudication (Medi Assist reports AI fraud models, ~41% of queries self-served) [10]; IRDAI's push to 100% cashless and Bima Sugam. Our project does not compete with these; it shows the **analysis and planning layer** a consultant would use to assess an operation.

## 8. Existing solutions (L)

| Existing capability | Example products (checked) | What they do | Gap we can illustrate |
|---|---|---|---|
| Core claims management | Guidewire ClaimCenter [11] | Intake → workplans → reserving → payment → closure; rules-based assignment; embedded AI guidance | Product page does not cover forecasting or capacity planning; P&C focus |
| Health claims adjudication / TPA platforms | Medi Assist and other TPA systems [10] | Pre-auth, bill audit, fraud models, hospital network | Internal to each TPA; insurer sees a partial view when claims are split across TPAs and in-house |
| Process mining | Celonis (Claims Management Control Center by Apolix) [12] | Actual vs intended flow, deviations, leakage root cause, throughput | Enterprise-scale; needs clean event logs; not a staffing plan |
| Back-office workforce management | Verint WFM / Operations Manager [13], NICE | Volume forecasting, backlog visibility, staffing what-ifs; insurance case studies (16–20% capacity gains, vendor-reported) | Generic, not linked to IRDAI regulatory buckets or claim-development metrics |
| Regulatory / industry reporting | IRDAI handbook, insurer public disclosures | Historical annual aggregates | Backward-looking, annual, no stage detail |
| Exchange / interoperability | NHCX [9] | Standardised claim messages between hospitals, TPAs, insurers | Plumbing, not decision support |

**Conclusion:** every individual capability exists commercially. InsureOps is **not new**. The legitimate opportunity is a small, transparent demonstration that **links** (1) regulator-level claims-development and ageing evidence, (2) stage-level SLA/bottleneck analysis, and (3) backlog and capacity scenarios, in one consultant-style decision-support view, with an NL query layer that never invents numbers.

## 9. Assessment of the initial hypothesis

> "Insurers have records but struggle to turn historical claims data into forward-looking operational decisions, especially when information is fragmented across stakeholders and stages."

- **Supported:** fragmentation across hospital/TPA/insurer is documented (NHCX rationale [9]); 68% of claims go through TPAs [1]; tightened SLAs raise the cost of poor visibility [2, 4]; claims dominate grievances [5].
- **Not supported by public evidence:** that insurers *lack* forecasting or planning. Large insurers and TPAs buy WFM and analytics tools [13]. We cannot claim an industry-wide capability gap.
- **Contradicted in part:** headline speed is good and improving (87% paid within a month). The problem is the **tail** and the **compliance pressure under rising volume**, not universal slowness.
- **Stronger, adjacent problem the data reveals:** partial deductions (₹18.5k cr) and repudiations (₹11.4k cr) and their disputes. Root-cause analysis is **not possible** with public data (no reasons collected [5]), so we note it as a limitation and future scope rather than the core problem.

See `problem_statement.md` for the recommended framing.
