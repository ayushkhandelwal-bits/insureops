import streamlit as st

import bootstrap  # noqa: F401  (adds src/ to the import path)
import analytics as a
from ui import badges, kpi, line, page, source

page("Business Overview", "Why claims operations matter, what this project examines, and what the data shows", ["REAL", "SYNTHETIC"])


@st.cache_data(show_spinner=False)
def load():
    return a.real_development(), a.real_ageing("Outstanding", "Number"), a.real_ageing("Outstanding", "Amount"), a.real_channel_trend()


dev, age_n, age_a, ch = load()
last, prev = dev.iloc[-1], dev.iloc[-2]
fy = last.fiscal_year

st.subheader(f"Indian health insurance claims, FY {fy} (industry, excl. PA & travel)")
c = st.columns(5)
kpi(c[0], "New claims registered", f"{last.new_claims/1e5:,.1f} lakh", f"{last.new_claims_growth_pct:+.1f}% vs FY {prev.fiscal_year}")
kpi(c[1], "Claims paid", f"{last.claims_paid/1e5:,.1f} lakh", f"₹{last.paid_amount_cr:,.0f} cr paid")
o = age_n[age_n.fiscal_year == fy]
over1 = 100 - o[o.ageing_bucket == "1. < 1 month"].share_pct.iloc[0]
kpi(c[2], "Outstanding at year end", f"{last.closing_outstanding_claims/1e5:,.1f} lakh", f"{over1:.1f}% older than 1 month")
kpi(c[3], "Repudiated", f"{last.claims_repudiated/1e5:,.1f} lakh", f"{last.repudiation_rate_pct:.1f}% of decided claims")
kpi(c[4], "Disallowed (deductions)", f"₹{last.disallowed_amount_cr:,.0f} cr", f"{last.disallowed_pct_of_claimed_on_paid:.1f}% of claimed on paid claims")
source("IRDAI Handbook on Indian Insurance Statistics 2024-25, Table 66 (REAL)")

left, right = st.columns([1.1, 1])
with left:
    f = line(dev, "fiscal_year", ["new_claims", "claims_paid"], title="New and paid health claims per year (count)")
    f.for_each_trace(lambda t: t.update(name={"new_claims": "New claims", "claims_paid": "Claims paid"}[t.name]))
    st.plotly_chart(f, width="stretch")
with right:
    st.markdown("#### Business problem")
    st.markdown(
        f"Claims volume has grown from **{dev.new_claims.iloc[0]/1e5:,.0f} lakh** (FY {dev.fiscal_year.iloc[0]}) to "
        f"**{last.new_claims/1e5:,.0f} lakh** (FY {fy}). Since 2024, IRDAI requires cashless pre-authorisation within **1 hour**, "
        "discharge authorisation within **3 hours**, and reimbursement decisions within **15 days**, with interest for delay.\n\n"
        "Most claims are now settled within a month, but a tail of aged claims remains, and IRDAI publishes only annual, industry-level figures. "
        "Operations teams need to (a) benchmark against regulator data, (b) see where their own claims wait, and "
        "(c) turn expected inflow into backlog and staffing decisions **before** SLAs are breached.")
    st.markdown("#### Objective")
    st.markdown("Show, with real industry data and a clearly labelled synthetic operation, how claims development analysis, "
                "process analytics, forecasting and capacity planning support operational decisions.")

st.markdown("---")
c1, c2 = st.columns(2)
with c1:
    st.markdown("#### Data sources")
    badges(["REAL"])
    st.markdown("- IRDAI Handbook 2024-25 & 2023-24: Table 66 claims development & ageing (FY15–FY25), Table 53 insurer claim status, "
                "Table 62 ICR by segment, Table 72 state-wise settlement.")
    badges(["SYNTHETIC"])
    st.markdown("- Fictional **Insurer X**, FY24–FY26: 86k claims, ~680k process events, daily department capacity. "
                "Generated because no public claim-level event data exists, and calibrated to IRDAI ratios (cashless share, TPA share, repudiation, deductions).")
    st.caption("The two are never joined. Every chart and answer shows its data origin.")
with c2:
    st.markdown("#### Methodology")
    st.markdown("1. Industry research and problem validation\n2. Data acquisition, quality checks, data dictionary\n"
                "3. SQLite model with separate real / synthetic tables\n4. Claims development & ageing analysis (real)\n"
                "5. Stage-level process & SLA analysis (synthetic)\n6. Forecasting with baseline comparison\n"
                "7. Capacity scenarios & intervention test\n8. AI assistant: natural language → validated SQL → answer with provenance")

st.markdown("---")
st.markdown("#### Key findings")
import pandas as pd  # noqa: E402
from config import PROCESSED  # noqa: E402
_sc = pd.read_csv(PROCESSED / "capacity_scenarios.csv")
A, D = _sc.iloc[0], _sc.iloc[3]
_fm = pd.read_csv(PROCESSED / "forecast_metrics.csv")
fbest = _fm[(_fm.data_origin == "SYNTHETIC") & (_fm.frequency == "monthly")].sort_values("MAE").iloc[0]
pct = lambda a, b: 100 * (b - a) / a  # noqa: E731
growth = pct(dev.new_claims.iloc[0], last.new_claims)
amt_over1 = 100 - age_a[(age_a.fiscal_year == fy) & (age_a.ageing_bucket == "1. < 1 month")].share_pct.iloc[0]
chl = ch[ch.fiscal_year == fy].set_index("handling")
st.markdown(
    f"- **[REAL]** New health claims grew **{growth:.0f}%** from FY {dev.fiscal_year.iloc[0]} to FY {fy} ({dev.new_claims.iloc[0]/1e5:,.1f} → {last.new_claims/1e5:,.1f} lakh).\n"
    f"- **[REAL]** {over1:.1f}% of year-end outstanding claims are over a month old by count, but **{amt_over1:.1f}% by amount**: older claims are larger.\n"
    f"- **[REAL]** TPAs handle {chl.loc['TPA','share_of_new_claims_pct']:.0f}% of claims. {chl.loc['TPA','paid_within_1_month_pct']:.1f}% of TPA-handled paid claims "
    f"were paid within a month, against {chl.loc['Direct','paid_within_1_month_pct']:.1f}% handled directly (association, not cause).\n"
    f"- **[REAL]** Deductions (₹{last.disallowed_amount_cr:,.0f} cr) are larger than repudiations (₹{last.repudiated_amount_cr:,.0f} cr).\n"
    "- **[SYNTHETIC]** In Insurer X, incomplete documents are the main driver of delay, and Document Verification is the constrained stage (see *Operational Process Analysis*).\n"
    f"- **[MODEL]** The monthly inflow forecast is {-fbest.MAE_vs_best_baseline_pct:.1f}% more accurate (MAE) than the best simple baseline on a 12-month hold-out (MAPE {fbest.MAPE_pct:.1f}%).\n"
    f"- **[SIMULATED]** A document completeness check at intake (query rate {A.first_query_rate_pct:.1f}% → {D.first_query_rate_pct:.0f}%) cuts the peak document-verification backlog by "
    f"**{pct(A.doc_verification_peak_backlog, D.doc_verification_peak_backlog):.0f}%** and days above 2 days of backlog by **{pct(A.days_with_backlog_over_2_days, D.days_with_backlog_over_2_days):.0f}%**, "
    f"with {pct(A.additional_staff_required, D.additional_staff_required):.0f}% fewer extra hires (+{D.additional_staff_required:.0f} vs +{A.additional_staff_required:.0f} FTE). See *Forecasting & Capacity*.")
