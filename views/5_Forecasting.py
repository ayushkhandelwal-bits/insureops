import json

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import bootstrap  # noqa: F401  (adds src/ to the import path)
import capacity_planning as cp
from config import PROCESSED
from ui import SERIES, badges, kpi, page, q, source, style

page("Forecasting & Capacity Planning", "Expected claims inflow, tested against simple baselines, turned into backlog and staffing estimates",
     ["REAL", "SYNTHETIC", "MODEL", "SIMULATED"])


@st.cache_data(show_spinner=False)
def files():
    rd = lambda n: pd.read_csv(PROCESSED / n)  # noqa: E731
    return (rd("forecast_metrics.csv"), rd("forecast_holdout_real_annual.csv"), rd("forecast_syn_monthly_next6.csv"),
            rd("forecast_syn_daily_next90.csv"), rd("capacity_scenarios.csv"), rd("capacity_monthly_staff_plan.csv"),
            json.loads((PROCESSED / "forecast_summary.json").read_text()))


metrics, hold_real, mf, df90, scen, plan, summ = files()


def metric_table(ex):
    m = metrics[metrics.exercise == ex][["model", "MAE", "RMSE", "MAPE_pct", "MAE_vs_best_baseline_pct", "test_start", "test_end"]]
    m = m.rename(columns={"MAPE_pct": "MAPE %", "MAE_vs_best_baseline_pct": "MAE vs best baseline %", "test_start": "Test from", "test_end": "Test to"})
    st.dataframe(m.sort_values("MAE").round(2), hide_index=True, width="stretch")


tab1, tab2, tab3 = st.tabs(["Industry (annual, real)", "Insurer X inflow (synthetic)", "Capacity scenarios (simulated)"])

# ----------------------------------------------------------------- 1. real annual
with tab1:
    badges(["REAL", "MODEL"])
    ra = summ["real_annual"]
    s = pd.Series(ra["series"])
    k = st.columns(3)
    kpi(k[0], "New claims FY 2024-25", f"{s.iloc[-1]:,.1f} lakh")
    kpi(k[1], "FY 2025-26 projection", f"{ra['fy2025_26_projection_lakh']:,.1f} lakh", f"best model on hold-out: {ra['best_model']}")
    best = metrics[(metrics.data_origin == "REAL") & (metrics.model == ra["best_model"])].iloc[0]
    kpi(k[2], "Hold-out error (MAPE)", f"{best.MAPE_pct:.1f}%", f"tested on FY {best.test_start} to {best.test_end}")
    fig = go.Figure()
    fig.add_scatter(x=s.index, y=s.values, name="Actual", mode="lines+markers", line_color=SERIES[0])
    for i, c in enumerate([c for c in hold_real.columns if c not in ("period", "actual")]):
        fig.add_scatter(x=hold_real.period, y=hold_real[c], name=c, mode="lines+markers", line=dict(color=SERIES[i + 1], dash="dot"))
    fig.update_layout(title="New health claims per year (lakh): actual and hold-out forecasts")
    st.plotly_chart(style(fig, ytitle="lakh claims"), width="stretch")
    metric_table(metrics[metrics.data_origin == "REAL"].exercise.iloc[0])
    st.caption("Only 11 annual points exist, so this is a sense check, not a planning forecast. FY 2020-21 (COVID) depresses the series. "
               "Models were trained on FY 2014-15 to 2021-22 and tested on the last 3 years.")
    source("IRDAI Handbook Table 66 (REAL); forecasts are MODEL outputs.")

# ----------------------------------------------------------------- 2. synthetic inflow
with tab2:
    badges(["SYNTHETIC", "MODEL"])
    hist = q("SELECT month, SUM(claims_received) AS claims FROM v_syn_monthly_inflow GROUP BY month ORDER BY month")
    k = st.columns(3)
    kpi(k[0], "Next 30 days (from 1 Apr 2026)", f"{summ['syn_daily_next30_total']:,.0f} claims",
        f"80% range {summ['syn_daily_next30_lo80']:,.0f} to {summ['syn_daily_next30_hi80']:,.0f}")
    kpi(k[1], "Apr–Sep 2026 total", f"{mf.forecast.sum():,.0f} claims", "monthly seasonal model")
    peak = mf.loc[mf.forecast.idxmax()]
    kpi(k[2], "Peak month", f"{pd.Period(peak.month).strftime('%b %Y')}", f"{peak.forecast:,.0f} claims expected")
    fig = go.Figure()
    fig.add_scatter(x=list(mf.month) + list(mf.month[::-1]), y=list(mf.hi80) + list(mf.lo80[::-1]), fill="toself",
                    fillcolor="rgba(244,114,48,0.15)", line=dict(width=0), name="80% interval", hoverinfo="skip")
    fig.add_scatter(x=hist.month, y=hist.claims, name="Actual (synthetic)", mode="lines+markers", line_color=SERIES[0])
    fig.add_scatter(x=mf.month, y=mf.forecast, name="Forecast", mode="lines+markers", line=dict(color=SERIES[1], dash="dash"))
    fig.update_layout(title="Insurer X claims received per month, with 6-month forecast")
    st.plotly_chart(style(fig, ytitle="claims", height=400), width="stretch")
    st.markdown("##### Hold-out test: last 12 months (Apr 2025 to Mar 2026)")
    metric_table(metrics[(metrics.data_origin == "SYNTHETIC") & (metrics.frequency == "monthly")].exercise.iloc[0])
    with st.expander("Daily view: next 90 days and daily hold-out test"):
        d = df90.copy()
        fig = go.Figure()
        fig.add_scatter(x=list(d.day) + list(d.day[::-1]), y=list(d.hi80) + list(d.lo80[::-1]), fill="toself",
                        fillcolor="rgba(37,125,224,0.12)", line=dict(width=0), name="80% interval", hoverinfo="skip")
        fig.add_scatter(x=d.day, y=d.forecast, name="Forecast", mode="lines", line_color=SERIES[0])
        fig.update_layout(title="Daily claims forecast (weekly pattern)")
        st.plotly_chart(style(fig, ytitle="claims per day"), width="stretch")
        metric_table(metrics[(metrics.data_origin == "SYNTHETIC") & (metrics.frequency == "daily")].exercise.iloc[0])
    st.caption("Baselines (naive, seasonal naive, moving average) are always reported; a model is only used if it beats them on data it has not seen.")

# ----------------------------------------------------------------- 3. scenarios
with tab3:
    badges(["SIMULATED"])
    st.markdown("Each day, per department: **closing backlog = opening backlog + incoming − processed**, where processed is capped by "
                "staff × productivity. Inflow is the Apr–Sep 2026 forecast above. Results are estimates under the assumptions in docs/assumptions.md.")

    @st.cache_resource(show_spinner=False)
    def base():
        return cp.baseline_inputs()

    B = base()
    st.markdown("##### Predefined scenarios")
    t = scen[["scenario", "expected_incoming_claims", "doc_verification_peak_backlog", "doc_verification_peak_backlog_days",
              "est_pct_settled_within_30_days_excl_queue", "current_staff_total", "staff_required_total", "additional_staff_required"]]
    t.columns = ["Scenario", "Claims expected", "Peak doc-verification backlog", "Peak backlog (days of capacity)",
                 "Est. settled ≤30 days %", "Current FTE", "FTE needed", "Additional FTE"]
    st.dataframe(t, hide_index=True, width="stretch")
    st.caption("FTE needed = smallest team per department whose queue never exceeds 2 days of its own capacity over the 6 months.")

    st.markdown("##### Try your own scenario")
    c = st.columns(4)
    inflow = c[0].slider("Claims inflow change %", -30, 50, 0, 5)
    capch = c[1].slider("Capacity change % (attrition, absence)", -40, 20, 0, 5)
    eff = c[2].slider("Productivity per FTE %", 70, 130, 100, 5)
    qr = c[3].slider("Claims with a document query %", 5, 45, int(round(100 * B["first_query_rate"])), 1)

    @st.cache_data(show_spinner="Running simulation…")
    def run(inflow, capch, eff, qr):
        s = cp.Scenario("Custom", inflow_change_pct=inflow, capacity_change_pct=capch, efficiency_pct=eff, first_query_rate=qr / 100)
        return cp.summarise(s, B), cp.simulate(s, B), cp.monthly_staff_plan(s, B)

    res, sim, mplan = run(inflow, capch, eff, qr)
    k = st.columns(4)
    kpi(k[0], "Claims expected (6 months)", f"{res['expected_incoming_claims']:,}")
    kpi(k[1], "Peak doc-verification backlog", f"{res['doc_verification_peak_backlog']:,}", f"≈ {res['doc_verification_peak_backlog_days']} days of capacity")
    kpi(k[2], "FTE needed", f"{res['staff_required_total']}" if res["staff_required_total"] else "> model range",
        f"{res['additional_staff_required']:+d} vs {res['current_staff_total']} today" if res["additional_staff_required"] is not None else "")
    kpi(k[3], "Est. settled ≤ 30 days", f"{res['est_pct_settled_within_30_days_excl_queue']}%", "from document-query mix; excludes queue delay")
    l, r = st.columns([1.4, 1])
    with l:
        f = px.line(sim, x="day", y="closing_backlog", color="department", title="Simulated closing backlog by department (claims)",
                    color_discrete_sequence=SERIES)
        st.plotly_chart(style(f, ytitle="claims"), width="stretch")
    with r:
        p = mplan.pivot(index="month", columns="department", values="gap_fte")
        st.markdown("**Monthly FTE gap at 85% utilisation** (positive = short)")
        st.dataframe(p, width="stretch")
        st.caption("Read with the backlog chart: a short month builds a queue that later months must clear.")
    source("Simulation on SYNTHETIC inputs (Insurer X). Outputs are SIMULATED estimates, not observed outcomes.")
