import plotly.express as px
import streamlit as st

import bootstrap  # noqa: F401  (adds src/ to the import path)
import analytics as a
from ui import SERIES, kpi, page, source, style

page("Claims Ageing", "How long claims take to be paid, rejected, or remain outstanding, using IRDAI's own ageing buckets", ["REAL"])

c = st.columns(4)
state = c[0].selectbox("Claims", ["Outstanding", "Paid", "Repudiated"])
measure = c[1].selectbox("Measure", ["Number", "Amount"], format_func=lambda m: "Count of claims" if m == "Number" else "Amount (₹)")
handling = c[2].selectbox("Handled by", ["Grand Total", "TPA", "Direct"], format_func=lambda h: "All" if h == "Grand Total" else h)
ctype_opts = ["Total"] if handling == "Grand Total" else ["Total", "Only Cashless", "Only Reimbursement", "Benefit Based"]
ctype = c[3].selectbox("Claim type", ctype_opts)


@st.cache_data(show_spinner=False)
def load(state, measure, handling, ctype):
    return a.real_ageing(state, measure, handling, ctype)


d = load(state, measure, handling, ctype)
if d.empty:
    st.warning("IRDAI does not publish this combination.")
    st.stop()
basis = "first intimation" if state == "Paid" else "receipt of the last requirement"
latest = d.fiscal_year.max()
L = d[d.fiscal_year == latest].set_index("ageing_bucket")
k = st.columns(4)
kpi(k[0], f"Total, FY {latest}", f"{L.value.sum()/1e5:,.2f} lakh" if measure == "Number" else f"₹{L.value.sum()/100:,.0f} cr")
kpi(k[1], "Under 1 month", f"{L.share_pct.iloc[0]:.1f}%")
kpi(k[2], "Over 1 month", f"{100-L.share_pct.iloc[0]:.1f}%")
over6 = L.share_pct.iloc[3:].sum()
kpi(k[3], "Over 6 months", f"{over6:.1f}%",
    f"≈ {L.value.iloc[3:].sum():,.0f} claims" if measure == "Number" else f"≈ ₹{L.value.iloc[3:].sum()/100:,.0f} cr")

f = px.bar(d, x="fiscal_year", y="share_pct", color="ageing_bucket", title=f"Ageing of {state.lower()} claims by year (% of {'count' if measure=='Number' else 'amount'})",
           color_discrete_sequence=SERIES, category_orders={"ageing_bucket": sorted(d.ageing_bucket.unique())})
st.plotly_chart(style(f, height=420, ytitle="%"), width="stretch")
st.caption(f"Ageing measured from {basis} (IRDAI definition). Some published bucket counts are fractional, i.e. estimates.")

l, r = st.columns(2)
with l:
    tail = d[d.ageing_bucket >= "2."].groupby("fiscal_year").share_pct.sum().reset_index()
    f2 = px.line(tail, x="fiscal_year", y="share_pct", markers=True, title="Share older than 1 month (%)", color_discrete_sequence=SERIES)
    st.plotly_chart(style(f2, legend=False, ytitle="%"), width="stretch")
with r:
    if state == "Outstanding":
        cmp = []
        for m in ["Number", "Amount"]:
            x = a.real_ageing("Outstanding", m, handling, ctype)
            x = x[x.ageing_bucket >= "2."].groupby("fiscal_year").share_pct.sum().reset_index()
            x["basis"] = "By count" if m == "Number" else "By amount"
            cmp.append(x)
        import pandas as pd
        cm = pd.concat(cmp)
        f3 = px.line(cm, x="fiscal_year", y="share_pct", color="basis", markers=True,
                     title="Outstanding over 1 month: count vs amount (%)", color_discrete_sequence=SERIES)
        st.plotly_chart(style(f3, ytitle="%"), width="stretch")
        st.caption("When the amount line sits above the count line, older outstanding claims are larger than average.")
    else:
        st.markdown("##### Latest year detail")
        st.dataframe(L.reset_index()[["ageing_bucket", "value", "share_pct"]].round(1), hide_index=True, width="stretch")

with st.expander("Data table"):
    st.dataframe(d.pivot(index="fiscal_year", columns="ageing_bucket", values="value").round(0), width="stretch")
source("IRDAI Handbook Table 66 (REAL). Amounts in the table are ₹ lakh.")
