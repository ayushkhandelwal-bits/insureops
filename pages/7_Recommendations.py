import pandas as pd
import streamlit as st

import bootstrap  # noqa: F401  (adds src/ to the import path)
import analytics as a
from config import PROCESSED
from ui import badges, page

page("Business Recommendations", "What the evidence suggests an operations team should do, how to measure it, and what it cannot prove")
st.markdown("Every figure below is computed live from the project data. Recommendations built on synthetic evidence are "
            "hypotheses to test on an insurer's own data, not proven results.")


@st.cache_data(show_spinner=False)
def evidence():
    dev = a.real_development()
    on = a.real_ageing("Outstanding", "Number")
    oa = a.real_ageing("Outstanding", "Amount")
    ch = a.real_channel_type()
    sla = a.syn_sla_compliance()
    byq = a.syn_turnaround_by_queries()
    bott = a.syn_bottleneck_table()
    scen = pd.read_csv(PROCESSED / "capacity_scenarios.csv").set_index("scenario")
    plan = pd.read_csv(PROCESSED / "capacity_monthly_staff_plan.csv")
    reasons = a.syn_query_reasons()
    return dev, on, oa, ch, sla, byq, bott, scen, plan, reasons


dev, on, oa, ch, sla, byq, bott, scen, plan, reasons = evidence()
fy = dev.fiscal_year.iloc[-1]
last = dev.iloc[-1]
o_n = on[on.fiscal_year == fy].set_index("ageing_bucket").share_pct
o_a = oa[oa.fiscal_year == fy].set_index("ageing_bucket").share_pct
over1_n, over1_a = 100 - o_n.iloc[0], 100 - o_a.iloc[0]
over6_claims = on[(on.fiscal_year == fy)].set_index("ageing_bucket").value.iloc[3:].sum()
tpa = ch[(ch.handling == "TPA") & (ch.claim_type == "Total")].iloc[0]
dirc = ch[(ch.handling == "Direct") & (ch.claim_type == "Total")].iloc[0]
cq = byq[byq.claim_type == "Cashless"].set_index("doc_queries_band").pct_within_30_days
dv = bott.set_index("department").loc["Document Verification"]
A, D = scen.iloc[0], scen.iloc[3]
gapA = plan[plan.scenario == scen.index[0]].groupby("month").gap_fte.sum()
pre = sla[(sla.handled_by != "All") & sla.sla.str.startswith("Pre")].set_index("handled_by").breach_rate_pct
top_reason = reasons.iloc[0]

RECS = [
    dict(title="1. Measure document completeness at first submission", origins=["REAL", "SYNTHETIC", "SIMULATED"],
         issue="Claims that need document queries take far longer and drive most of the aged tail.",
         evidence=f"Real (FY {fy}): {over1_n:.1f}% of outstanding claims are older than 1 month, ≈{over6_claims:,.0f} older than 6 months. "
                  f"Synthetic: cashless claims settled within 30 days fall from {cq.iloc[0]:.0f}% (no query) to {cq.iloc[-1]:.0f}% (2+ queries); "
                  f"document verification runs at {dv.utilisation_pct:.0f}% utilisation; top query reason is '{top_reason.reason}' ({top_reason.share_pct:.0f}%).",
         implication="Rework in document verification consumes capacity and pushes claims past the 15-day reimbursement SLA.",
         action="A completeness checklist at intake (hospital desk and customer upload), with first-pass completeness tracked by hospital, TPA and channel.",
         outcome=f"Simulation: cutting the query rate from {A.first_query_rate_pct:.0f}% to {D.first_query_rate_pct:.0f}% lowers the peak doc-verification backlog "
                 f"from {A.doc_verification_peak_backlog:,.0f} to {D.doc_verification_peak_backlog:,.0f} claims ({100*(D.doc_verification_peak_backlog/A.doc_verification_peak_backlog-1):.0f}%), cuts extra hires from +{A.additional_staff_required:.0f} to +{D.additional_staff_required:.0f} FTE, and raises estimated 30-day settlement "
                 f"from {A.est_pct_settled_within_30_days_excl_queue}% to {D.est_pct_settled_within_30_days_excl_queue}%. KPI: first-pass completeness %, queries per claim.",
         limits="The query effect is from synthetic data. Pilot with a few hospitals and compare against a control group before rollout."),
    dict(title="2. Plan staffing on the inflow forecast, not last quarter's volume", origins=["SYNTHETIC", "MODEL", "SIMULATED"],
         issue="Back-office teams sized on past volume fall behind every monsoon season.",
         evidence=f"Synthetic: document-verification peak backlog {dv.peak_backlog:,.0f} claims in the seasonal peak. Forecast model beats seasonal-naive on a 12-month hold-out. "
                  f"Scenario A (current {A.current_staff_total:.0f} FTE): peak backlog ≈ {A.doc_verification_peak_backlog_days} days of capacity.",
         implication="Without forward planning, SLAs slip exactly when claim volume is highest.",
         action="A monthly staffing plan from the 6-month forecast, with flexible or cross-trained staff for Jul–Sep.",
         outcome=f"Model estimate: {A.staff_required_total:.0f} FTE needed (+{A.additional_staff_required:.0f}); monthly gap peaks at +{gapA.max():.0f} FTE in "
                 f"{pd.Period(gapA.idxmax()).strftime('%b %Y')}. KPI: peak backlog ≤ 2 days of capacity; forecast MAPE tracked monthly.",
         limits="Productivity rates are assumptions; calibrate with the insurer's time-and-motion data."),
    dict(title="3. Monitor ageing by value as well as count", origins=["REAL"],
         issue="Count-based ageing hides the financial exposure of older claims.",
         evidence=f"Real (FY {fy}): older than 1 month is {over1_n:.1f}% of outstanding claims by count but {over1_a:.1f}% by amount.",
         implication="Older outstanding claims are larger than average, so reserve and complaint risk sit in the tail.",
         action="A weekly aged-claim review for claims over 30 days old, ranked by amount, with an owner per claim.",
         outcome="KPI: outstanding > 30 days by count and by amount; number of claims > 6 months.",
         limits="Industry-level data only; an insurer must apply this to its own claim register."),
    dict(title="4. Track pre-authorisation SLA by handler and hour", origins=["SYNTHETIC"],
         issue="The 1-hour cashless pre-authorisation SLA is tight; breaches concentrate in queried and off-hours cases.",
         evidence=f"Synthetic: pre-authorisation breach rate {pre.get('TPA', float('nan')):.1f}% for TPA vs {pre.get('In-house', float('nan')):.1f}% in-house.",
         implication="Each breach risks hospital escalation, customer complaints and regulatory scrutiny.",
         action="An hourly SLA dashboard and night/weekend cover based on arrival patterns.",
         outcome="KPI: % pre-authorisations decided within 1 hour, by handler and hour of day.",
         limits="Breach rates here are generated; validate with real authorisation logs."),
    dict(title="5. Ask TPAs for stage-level timestamps", origins=["REAL"],
         issue="Real data shows a clear TPA vs direct gap but cannot explain it.",
         evidence=f"Real (FY {fy}): paid within 1 month {tpa.paid_within_1_month_pct:.1f}% (TPA) vs {dirc.paid_within_1_month_pct:.1f}% (direct); "
                  f"TPAs handle {tpa.share_of_new_claims_pct:.0f}% of new claims.",
         implication="Without stage data, the insurer cannot tell whether the gap is mix, hospital network or process.",
         action="Add stage-level event data (or NHCX message timestamps) to TPA service-level agreements.",
         outcome="KPI: stage durations per TPA, reported monthly.",
         limits="The gap may reflect claim mix (TPAs handle more cashless hospital claims), not TPA performance. No causal claim is made."),
]

for r in RECS:
    with st.container(border=True):
        st.markdown(f"### {r['title']}")
        badges(r["origins"])
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"**Issue.** {r['issue']}\n\n**Evidence.** {r['evidence']}\n\n**Business implication.** {r['implication']}")
        with c2:
            st.markdown(f"**Recommended improvement.** {r['action']}\n\n**Measurable outcome.** {r['outcome']}\n\n**Limitations.** {r['limits']}")

st.markdown("---")
st.markdown("#### What these recommendations cannot claim")
st.markdown("- Industry-wide savings or the causal effect of TPAs.\n"
            "- Reasons for repudiation or deductions (IRDAI does not publish them by insurer or claim).\n"
            "- Any real insurer's process performance: process figures come from synthetic Insurer X.\n\n"
            "**Next step for a real engagement:** run the same pipeline on 24–36 months of the insurer's own claim event log, "
            "replace the synthetic tables, and re-test the forecast and scenarios.")
