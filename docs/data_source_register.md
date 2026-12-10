# Data Source Register — InsureOps (Phase 1)

Status as of 10 Dec 2026. Every entry below was actually checked; nothing is assumed from a description.

Legend: **Verified** = file downloaded and inspected. **Blocked** = tried, could not obtain (reason given). **Reference** = methodology idea only, not a data source.

---

## S1. IRDAI Handbook on Indian Insurance Statistics 2024-25 — **Verified (primary source)**

| Item | Detail |
|---|---|
| Publisher | IRDAI, Reports & Statistics → Handbooks |
| URL | https://irdai.gov.in/handbook-of-indian-insurance (file "Handbook on Indian Insurance Statistics 2024-25.zip", 6.3 MB, posted 03-02-2026) |
| Contents | 7 Excel workbooks: Index, Part I (life), Part II (general & health insurers, tables 39–57), Part III (health, tables 58–80), Part IV, Part V, Summary |
| Licence | No explicit open-data licence found on irdai.gov.in. Treated as publicly published government statistics; used for non-commercial research with attribution. **Assumption, re-check before any commercial use.** |
| Extracted so far | Tables 66, 53, 58, 62, 72, 77 → `data/raw/irdai/hb2425_*.csv` (cell values as published, no edits) |

### S1-T66. Details of Claims Development and Ageing — Health (excl. travel & PA)

File: `data/raw/irdai/hb2425_table66_claims_development_ageing.csv` (wide, as published) → `data/processed/t66_long.csv` (tidy, 5,949 rows) via `src/parse_table66.py`.

**Grain (verified):** one value = fiscal year × line item × handling channel × claim type × measure.

| Dimension | Values |
|---|---|
| fiscal_year | 10 years: 2015-16 … 2024-25 (annual only, no months) |
| section | Claims development; Ageing of paid; Ageing of repudiated; Ageing of outstanding |
| line_item (28) | Opening O/S, New registered, Paid, Disallowed (from 2020-21), Repudiated, Closing O/S, Penal interest; 6 ageing buckets × 3 sections + totals |
| handling | Through TPAs / Directly by insurer / Grand total |
| sub_category | 2015-16: Cashless, Reimbursement, Benefit-based, Total. From 2016-17: Only Cashless, Only Reimbursement, Both, Benefit-based, Total |
| measure | Number (claims count) and Amount (₹ lakh) |

**Ageing buckets are IRDAI's own:** <1 month, 1–3 m, 3–6 m, 6–12 m, 1–2 yrs, >2 yrs. Paid-claim ageing runs from first intimation; repudiated and outstanding ageing runs from **receipt of the last requirement** (so document-chasing time before that is not visible). We will keep these buckets and not force 0–7/8–15/16–30-day buckets onto them.

**What it is not:** industry-wide aggregate. No insurer, state, month, product or claim-level detail. It cannot be joined to anything at claim level.

**Quality checks run:**

| Check | Result |
|---|---|
| Non-numeric cells | 0 |
| Roll-forward (opening + new − paid − repudiated = closing), counts, grand total | Exact for 2015-16, 2020-21 → 2024-25; off by −518 (2016-17) and ±1–2 (2017-18 → 2019-20) |
| Roll-forward, amounts (incl. disallowed) | Exact 2021-22 → 2024-25; 2020-21 off by ₹549 cr; pre-2020-21 amounts don't reconcile because "Disallowed" was not reported |
| Closing O/S (t) = Opening O/S (t+1) | Small breaks every year to 2022-23 (e.g. 10.34 lakh vs 10.13 lakh, 2016-17→17-18); exact for 2023-24→24-25. Likely restatements |
| Ageing buckets sum to totals | Exact in all years |
| Fractional claim counts | 284 cells (e.g. ageing of paid claims 2024-25) → some bucket counts are estimated/apportioned by IRDAI or insurers. Treat bucket counts as approximate |
| Plausibility | **Penal interest 2024-25 = ₹22,103 cr on 37,898 claims** — implausible (bigger than all repudiations). 2022-23 ₹2,997 cr also suspicious. Flag as probable reporting error; exclude from headline analysis |
| Classification change | 2015-16 uses a 3-way claim-type split; later years 4-way. Compare cashless/reimbursement trends from 2016-17 only |

### S1b. Handbook 2023-24, Table 66 — Verified (Phase 2)
Downloaded from the same IRDAI page to obtain FY 2014-15. Overlapping years were compared with the 2024-25 edition cell by cell: 5,333 cells, 0 differences, so IRDAI did not restate earlier years between editions. FY 2014-15 closing O/S (6.50 lakh) does not match FY 2015-16 opening O/S (5.67 lakh).

Full automated checks for all tables: `docs/data_quality_report.md`.

### S1-T53. Status of Claims of General & Health Insurers (insurer-wise) — Verified, extracted
Insurer × year (2020-21 → 2024-25): claims O/S at start, intimated, paid, repudiated, closed, O/S at end, and age analysis (% of paid) <3 m, 3–6 m, 6 m–1 y, 1–3 y, 3–5 y, ≥5 y. **Caveat:** for multi-line general insurers this covers all lines (motor, fire etc.), not just health. Stand-alone health insurers (SAHIs) rows are health-only and comparable. Useful for insurer benchmarking only with that caveat.

### S1-T58 / T62. Health policies, lives, premium; NEP, incurred claims, ICR (insurer-wise × segment) — Verified, extracted
Insurer × year × segment (Govt schemes, Group, Individual family floater, Individual other). Gives business context and loss-ratio benchmarking.

### S1-T72. State-wise claim settlement under health — Verified, extracted
State × year (2020-21 →) × Individual/Group × Cashless/Reimbursement/Both/Benefit: count and amount settled. Supports geography and cashless-penetration views.

### S1-T77. Network hospitals enrolled by TPAs — Verified, extracted
TPA × year: network hospitals at start, additions, removals, end. Context only.

Not yet extracted but available in the same file: Table 67/68 (state-wise health business), Table 80 (state-wise network providers by insurer), Table 104 (channel-wise health business), Part II Table 56 (grievances).

---

## S2. IRDAI Sample Data portal (irdaindia.org/sampledata.html) — **Blocked: files no longer exist**

| Item | Detail |
|---|---|
| Page | Still online; lists 6 health files (Policy F15A_1/2, Member F15B_1/2, Claims F15C_1/2) and 6 motor files, "50,000 records" each |
| What happened | All 12 `.zip` links return **HTTP 404 Not Found** (tested 10 Dec 2026 from a real browser). irdaindia.org is IRDAI's legacy FrontPage site |
| Archive | The Internet Archive holds a copy of F15C_1.zip captured **19 June 2010**. I did not open it (it needs your OK to use archive.org) |
| Assessment | Even if recovered, these are c.2010 sample files for IRDAI/IIB data-submission formats, ~15 years old, and of unknown masking. Schema, linkability and anonymisation are **unverified** and must not be described in the project until inspected |

---

## S3. Dataful — "Year and Details of Claims Development and Aging – Health" (dataset 21027) — **Partly verified (metadata only)**

| Item | Detail |
|---|---|
| URL | https://dataful.in/datasets/21027/ |
| Status | Download buttons open a sign-in/registration wall. Not downloaded |
| Verified metadata | 3,215 rows × 8 columns; 2014-15 → 2024-25; yearly; updated 05 Aug 2026; source "Handbook on Indian Insurance Statistics" (IRDAI) |
| Columns | fiscal_year (11 distinct), category (7), category_major (26), category_minor (3), sub_category (7), no_of_policies, amount (₹ lakh), unit |
| Grain | Same as S1-T66 in long form: year × section × line item × handling × claim type. 3,215 rows ≈ 11 years × ~290 cells, **not 3,215 time periods** |
| Labelling issue | Column `no_of_policies` actually holds **number of claims** (preview rows match T66 claim counts exactly, e.g. 2024-25 TPA cashless opening O/S 1,213,703) |
| Licence | Not stated on the page |
| Decision | Not needed: S1 is the primary source for the same table. FY 2014-15 was taken from Handbook 2023-24 Table 66 (Phase 2), so our coverage now matches Dataful (FY15–FY25) |

---

## S4. GitHub references — **Reference only, not data sources**

| Repo | What it is | Data | Licence | Use for InsureOps |
|---|---|---|---|---|
| happyinsurance/india-health-insurance-claims | Insurer × year claim settlement ratios, ICR, complaints per 10k claims (FY24–FY26) | Aggregated, compiled from IRDAI handbook/annual report and insurer disclosures by a broker (commercial interest) | CC BY 4.0 | Cross-check only; we use IRDAI originals |
| TaranSchlich/Robotic-Process-Automation---Process-Mining | PM4Py process mining of a claims event log (22,625 claims, 131,233 events, 6 activities: FNOL → Close) | Motor-style event log; source and real/synthetic status not stated | None shown | Idea for event-log schema and directly-follows / bottleneck views |
| jamiejamajam/motor-insurance-claims-analysis | UK motor claims frequency/severity vs rainfall; Python → SQLite → SQL; strong data-quality write-up | "Supplied" dataset (126,471 records), UK, source not public | None shown | Good model for documentation and QC style. Not insurance-India data |

---

## S5. Data we need but no public source provides — **Synthetic, to be generated in Phase 3**

| Missing variable | Why needed | Public availability |
|---|---|---|
| Claim-level stage timestamps (intimation, pre-auth, documents, medical review, approval, settlement) | Stage-wise TAT, bottlenecks, 1-hour / 3-hour / 15-day SLA tracking | None. IRDAI publishes only annual aggregates; event logs are insurer/TPA internal |
| Document deficiency / query raised count | Rework and "last requirement" delay | None |
| Team, staff, daily capacity | Capacity planning | None |
| Daily / monthly claims inflow | Short-horizon forecasting | None at monthly grain for health claims |
| Reasons for repudiation / disallowance | Root cause of leakage and disputes | None. Government told Parliament (Jul 2026) IRDAI does not collect insurer-wise rejection reasons |

The synthetic generator will be **calibrated to published aggregates** (e.g. cashless share, % paid within a month, repudiation rate, TPA share) and stored in separately named tables (`syn_*`) with a `data_origin = 'SYNTHETIC'` flag. It will never be joined to IRDAI tables.
