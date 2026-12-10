"""Claims volume forecasting with honest evaluation.

Two separate exercises, never mixed:
  REAL      IRDAI annual new health claims, FY 2014-15 .. 2024-25 (11 points). Trend models only.
  SYNTHETIC Insurer X monthly (36 points) and daily (1,096 points) claim intimations.

Every model is compared with a naive baseline on a chronological hold-out (no random splits).
Outputs: data/processed/forecast_metrics.csv, forecast_*.csv, forecast_summary.json

Usage: python -I src/forecasting.py <project_root>
"""
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.exponential_smoothing.ets import ETSModel
from statsmodels.tsa.holtwinters import ExponentialSmoothing, SimpleExpSmoothing

sys.path.insert(0, str(Path(__file__).resolve().parent))
from database import query  # noqa: E402

warnings.filterwarnings("ignore")


def metrics(actual, pred):
    a, p = np.asarray(actual, float), np.asarray(pred, float)
    err = a - p
    out = {"MAE": float(np.mean(np.abs(err))), "RMSE": float(np.sqrt(np.mean(err ** 2)))}
    out["MAPE_pct"] = float(np.mean(np.abs(err / a)) * 100) if np.all(a > 0) else None   # only when no zeros
    return out


# ----------------------------------------------------------------- model zoo (fit on train, forecast h)
def m_naive(train, h, **_):
    return np.repeat(train.iloc[-1], h)


def m_seasonal_naive(train, h, m=12, **_):
    last = train.iloc[-m:].values
    return np.array([last[i % m] for i in range(h)])


def m_drift(train, h, **_):
    slope = (train.iloc[-1] - train.iloc[0]) / (len(train) - 1)
    return train.iloc[-1] + slope * np.arange(1, h + 1)


def m_moving_average(train, h, window=3, **_):
    return np.repeat(train.iloc[-window:].mean(), h)


def m_ses(train, h, **_):
    return SimpleExpSmoothing(train.values, initialization_method="estimated").fit().forecast(h)


def m_holt(train, h, damped=False, **_):
    return ExponentialSmoothing(train.values, trend="add", damped_trend=damped, initialization_method="estimated").fit().forecast(h)


def m_holt_winters(train, h, m=12, **_):
    return ExponentialSmoothing(train.values, trend="add", seasonal="mul", seasonal_periods=m,
                                initialization_method="estimated").fit().forecast(h)


def m_arima(train, h, order=(1, 1, 1), seasonal_order=(0, 0, 0, 0), **_):
    return ARIMA(train.values, order=order, seasonal_order=seasonal_order, trend="t" if order[1] == 1 else "c").fit().forecast(h)


def evaluate(series, test_size, models, label, origin, freq):
    train, test = series.iloc[:-test_size], series.iloc[-test_size:]
    rows, preds = [], {"period": test.index.astype(str), "actual": test.values}
    for name, (fn, kw) in models.items():
        try:
            p = fn(train, test_size, **kw)
            preds[name] = p
            rows.append(dict(exercise=label, data_origin=origin, frequency=freq, model=name, train_points=len(train),
                             test_points=test_size, test_start=str(test.index[0]), test_end=str(test.index[-1]), **metrics(test, p)))
        except Exception as ex:  # record the failure rather than hide it
            rows.append(dict(exercise=label, data_origin=origin, frequency=freq, model=name, error=str(ex)[:120]))
    m = pd.DataFrame(rows)
    base = m.loc[m.model.str.startswith("Naive") | m.model.str.startswith("Seasonal naive"), "MAE"].min()
    m["MAE_vs_best_baseline_pct"] = 100 * (m.MAE / base - 1)
    return m, pd.DataFrame(preds)


def real_exercise():
    d = query("SELECT fiscal_year, new_claims FROM v_irdai_claims_development_annual ORDER BY fiscal_year")
    s = pd.Series(d.new_claims.values / 1e5, index=d.fiscal_year)           # lakh claims
    models = {"Naive (last year)": (m_naive, {}), "Drift": (m_drift, {}), "Holt linear trend": (m_holt, {}),
              "Holt damped trend": (m_holt, {"damped": True})}
    m, p = evaluate(s, 3, models, "IRDAI annual new health claims (lakh)", "REAL", "annual")
    # refit on all data for an indicative FY 2025-26 projection (no interval: too few points to be credible)
    best = m.dropna(subset=["MAE"]).sort_values("MAE").iloc[0].model
    fn, kw = models[best]
    nxt = float(fn(s, 1, **kw)[0])
    return m, p, {"series": s.round(2).to_dict(), "best_model": best, "fy2025_26_projection_lakh": round(nxt, 1)}


def syn_monthly_exercise():
    d = query("SELECT month, SUM(claims_received) n FROM v_syn_monthly_inflow GROUP BY month ORDER BY month")
    s = pd.Series(d.n.values.astype(float), index=pd.PeriodIndex(d.month, freq="M"))
    models = {"Naive (last month)": (m_naive, {}), "Seasonal naive (same month last year)": (m_seasonal_naive, {"m": 12}),
              "3-month moving average": (m_moving_average, {"window": 3}), "Simple exponential smoothing": (m_ses, {}),
              "Holt linear trend": (m_holt, {}), "Holt-Winters (multiplicative season)": (m_holt_winters, {"m": 12}),
              "ARIMA(1,1,1) with drift": (m_arima, {"order": (1, 1, 1)})}
    return evaluate(s, 12, models, "Insurer X monthly claim intimations", "SYNTHETIC", "monthly")


def syn_daily_exercise(test_days=56):
    d = query("SELECT day, SUM(claims_received) n FROM v_syn_daily_inflow GROUP BY day ORDER BY day")
    s = pd.Series(d.n.values.astype(float), index=pd.DatetimeIndex(d.day))
    s = s.asfreq("D", fill_value=0)
    models = {"Naive (yesterday)": (m_naive, {}), "Seasonal naive (same weekday last week)": (m_seasonal_naive, {"m": 7}),
              "7-day moving average": (m_moving_average, {"window": 7}),
              "Holt-Winters (weekly season)": (m_holt_winters, {"m": 7})}
    return evaluate(s.iloc[-400:], test_days, models, "Insurer X daily claim intimations", "SYNTHETIC", "daily"), s


def daily_forecast(s: pd.Series, horizon=90):
    """Final model on all data: ETS(A,Ad,M) with weekly seasonality, 80% and 95% prediction intervals by simulation."""
    s = s.iloc[-400:].asfreq("D")
    model = ETSModel(s, error="add", trend="add", damped_trend=True, seasonal="mul", seasonal_periods=7).fit(disp=False)
    pr = model.get_prediction(start=s.index[-1] + pd.Timedelta(days=1), end=s.index[-1] + pd.Timedelta(days=horizon))
    f80 = pr.summary_frame(alpha=0.20)
    f95 = pr.summary_frame(alpha=0.05)
    idx = pd.date_range(s.index[-1] + pd.Timedelta(days=1), periods=horizon, freq="D")
    return pd.DataFrame({"day": idx.date, "forecast": f80["mean"].values, "lo80": f80["pi_lower"].values, "hi80": f80["pi_upper"].values,
                         "lo95": f95["pi_lower"].values, "hi95": f95["pi_upper"].values, "data_origin": "SYNTHETIC",
                         "model": "ETS(A,Ad,M) weekly seasonality, fit on last 400 days"})


def monthly_forecast(horizon=6):
    """Final monthly model on all 36 months: ETS(A,A,M) (Holt-Winters family, the best on hold-out),
    with prediction intervals; then split into days with the observed weekday profile."""
    d = query("SELECT month, SUM(claims_received) n FROM v_syn_monthly_inflow GROUP BY month ORDER BY month")
    s = pd.Series(d.n.values.astype(float), index=pd.PeriodIndex(d.month, freq="M").to_timestamp())
    s = s.asfreq("MS")
    model = ETSModel(s, error="add", trend="add", seasonal="mul", seasonal_periods=12).fit(disp=False)
    start, end = s.index[-1] + pd.offsets.MonthBegin(1), s.index[-1] + pd.offsets.MonthBegin(horizon)
    pr = model.get_prediction(start=start, end=end)
    f80, f95 = pr.summary_frame(alpha=0.20), pr.summary_frame(alpha=0.05)
    monthly = pd.DataFrame({"month": f80.index.strftime("%Y-%m"), "forecast": f80["mean"].values,
                            "lo80": f80["pi_lower"].values, "hi80": f80["pi_upper"].values,
                            "lo95": f95["pi_lower"].values, "hi95": f95["pi_upper"].values,
                            "model": "ETS(A,A,M) monthly, 12-month seasonality, fit on 36 months", "data_origin": "SYNTHETIC"})
    dd = query("SELECT day, SUM(claims_received) n FROM v_syn_daily_inflow WHERE day >= '2025-04-01' GROUP BY day")
    dd["wd"] = pd.to_datetime(dd.day).dt.weekday
    prof = dd.groupby("wd").n.mean()
    rows = []
    for r in monthly.itertuples():
        days = pd.date_range(r.month + "-01", periods=pd.Period(r.month).days_in_month, freq="D")
        w = prof.loc[days.weekday].values
        w = w / w.sum()
        for day, share in zip(days, w):
            rows.append(dict(day=day.date(), forecast=r.forecast * share, lo80=r.lo80 * share, hi80=r.hi80 * share, month=r.month))
    daily = pd.DataFrame(rows)
    daily["data_origin"] = "SYNTHETIC"
    return monthly, daily


def main(root: Path):
    out = root / "data" / "processed"
    m1, p1, real_info = real_exercise()
    m2, p2 = syn_monthly_exercise()
    (m3, p3), daily = syn_daily_exercise()
    fc = daily_forecast(daily)
    metrics_all = pd.concat([m1, m2, m3], ignore_index=True)
    metrics_all.to_csv(out / "forecast_metrics.csv", index=False)
    p1.to_csv(out / "forecast_holdout_real_annual.csv", index=False)
    p2.to_csv(out / "forecast_holdout_syn_monthly.csv", index=False)
    p3.to_csv(out / "forecast_holdout_syn_daily.csv", index=False)
    fc.to_csv(out / "forecast_syn_daily_next90.csv", index=False)
    mf, mfd = monthly_forecast(6)
    mf.to_csv(out / "forecast_syn_monthly_next6.csv", index=False)
    mfd.to_csv(out / "forecast_syn_daily_from_monthly_next6.csv", index=False)
    summary = {"real_annual": real_info,
               "syn_daily_next30_total": round(float(fc.forecast.iloc[:30].sum()), 0),
               "syn_daily_next30_lo80": round(float(fc.lo80.iloc[:30].sum()), 0),
               "syn_daily_next30_hi80": round(float(fc.hi80.iloc[:30].sum()), 0),
               "forecast_start": str(fc.day.iloc[0]),
               "syn_monthly_next6": mf[["month", "forecast", "lo80", "hi80"]].round(0).to_dict(orient="records"), "note_interval": "30-day band = sum of daily 80% bounds (conservative, ignores correlation)"}
    (out / "forecast_summary.json").write_text(json.dumps(summary, indent=2))
    pd.set_option("display.width", 200)
    print(metrics_all[["exercise", "model", "MAE", "RMSE", "MAPE_pct", "MAE_vs_best_baseline_pct"]].round(2).to_string(index=False))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
