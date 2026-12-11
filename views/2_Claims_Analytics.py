import plotly.express as px
import streamlit as st

import bootstrap  # noqa: F401  (adds src/ to the import path)
import analytics as a
from ui import SERIES, bar, kpi, line, page, source, style

page("Claims Analytics", "Industry claims development: volumes, settlement mode, TPA vs direct handling, deductions", ["REAL"])


@st.cache_data(show_spinner=False)
def load():
    return a.real_development(), a.real_type_mix_trend(), a.real_channel_trend(), a.real_icr_segments()


dev, mix, ch, icr = load()
years = dev.fiscal_year.tolist()
f1, f2 = st.columns([2, 1])
y0, y1 = f1.select_slider("Financial years", options=years, value=(years[0], years[-1]))
sel = [y for y in years if y0 <= y <= y1]
d = dev[dev.fiscal_year.isin(sel)]
last = d.iloc[-1]

c = st.columns(4)
kpi(c[0], f"New claims, FY {last.fiscal_year}", f"{last.new_claims/1e5:,.1f} lakh",
    f"CAGR {((last.new_claims/d.new_claims.iloc[0])**(1/max(len(d)-1,1))-1)*100:.1f}% over selected years" if len(d) > 1 else "")
kpi(c[1], "Claims paid", f"{last.claims_paid/1e5:,.1f} lakh", f"₹{last.paid_amount_cr:,.0f} cr")
kpi(c[2], "Outstanding at year end", f"{last.closing_outstanding_claims/1e5:,.1f} lakh", f"₹{last.closing_outstanding_amount_cr:,.0f} cr")
kpi(c[3], "Average paid claim", f"₹{last.avg_paid_claim_rs:,.0f}", "paid amount ÷ claims paid")

l, r = st.columns(2)
with l:
    m = d.melt("fiscal_year", ["claims_paid", "claims_repudiated", "closing_outstanding_claims"], "measure", "claims")
    m["measure"] = m.measure.map({"claims_paid": "Paid", "claims_repudiated": "Repudiated", "closing_outstanding_claims": "Outstanding at year end"})
    st.plotly_chart(line(m, "fiscal_year", "claims", "measure", "How claims were resolved each year (count)"), width="stretch")
with r:
    m2 = d.melt("fiscal_year", ["paid_amount_cr", "disallowed_amount_cr", "repudiated_amount_cr"], "measure", "amount_cr").dropna()
    m2["measure"] = m2.measure.map({"paid_amount_cr": "Paid", "disallowed_amount_cr": "Disallowed (deductions)", "repudiated_amount_cr": "Repudiated"})
    st.plotly_chart(bar(m2, "fiscal_year", "amount_cr", "measure", "Claim amounts: paid, disallowed, repudiated (₹ crore)", barmode="group"),
                    width="stretch")
    st.caption("Disallowed amounts are reported from FY 2020-21 only.")

st.markdown("#### Cashless vs reimbursement")
mx = mix[mix.fiscal_year.isin(sel)]
f = px.bar(mx, x="fiscal_year", y="share_pct", color="claim_type", title="Share of new claims by settlement mode (%)",
           color_discrete_sequence=SERIES, category_orders={"claim_type": ["Only Cashless", "Only Reimbursement", "Both Cashless and Reimbursement", "Benefit Based"]})
st.plotly_chart(style(f, ytitle="% of new claims"), width="stretch")
st.caption("From FY 2016-17 (IRDAI changed the classification that year).")

st.markdown("#### TPA-handled vs directly handled")
cc = ch[ch.fiscal_year.isin(sel)]
l, r = st.columns(2)
with l:
    st.plotly_chart(line(cc, "fiscal_year", "paid_within_1_month_pct", "handling", "Paid claims settled within 1 month of intimation (%)"),
                    width="stretch")
with r:
    st.plotly_chart(line(cc, "fiscal_year", "share_of_new_claims_pct", "handling", "Share of new claims (%)"), width="stretch")
fy_pick = st.selectbox("Detail for year", sel[::-1])
t = a.real_channel_type(fy_pick)
t = t[["handling", "claim_type", "new_claims", "share_of_new_claims_pct", "paid_within_1_month_pct", "repudiation_rate_pct", "avg_paid_claim_rs", "disallowed_amount_cr"]]
st.dataframe(t.round(1), hide_index=True, width="stretch")
st.info("This is an association, not a cause. The insurers that rely on TPAs (largely public sector) differ in product mix and scale from those that handle claims in-house.")

st.markdown("#### Incurred claims ratio by segment")
ic = icr[icr.fiscal_year.isin(sel) & (icr.segment != "Total")]
st.plotly_chart(line(ic, "fiscal_year", "icr_pct", "segment", "Incurred claims ratio (%), industry"), width="stretch")
source("IRDAI Handbook 2024-25 Tables 66 and 62; FY 2014-15 from Handbook 2023-24 (REAL). ICR uses the Handbook basis (FY25 industry 87.0%; the Annual Report quotes 85.34%).")
