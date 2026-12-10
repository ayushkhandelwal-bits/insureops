"""Backlog and capacity scenarios for Insurer X (SYNTHETIC, simulated estimates).

Core identity, applied per department per day:
    closing_backlog = opening_backlog + incoming - processed,   processed = min(opening + incoming, capacity)

Inputs come from the synthetic database (staffing, productivity, backlog at 31 Mar 2026) and the
daily inflow forecast (src/forecasting.py). Outputs are model estimates under stated assumptions,
not observed outcomes.

Usage: python -I src/capacity_planning.py <project_root>
"""
import json
import math
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from database import query  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEPTS = ["Document Verification", "Medical Review", "Claims Approval", "Settlement"]
PRODUCTIVITY = {"Document Verification": 15, "Medical Review": 13, "Claims Approval": 32, "Settlement": 48}  # assumptions.md D1
WEEKDAY_CAPACITY = [1, 1, 1, 1, 1, 0.5, 0]      # Mon..Sun, assumptions.md D2
ABSENCE = 0.07                                  # assumptions.md D3
RESUBMISSION_INCOMPLETE = 0.35                  # assumptions.md C6
REPUDIATION = 0.08                              # share of decided claims not sent to settlement


@dataclass
class Scenario:
    name: str
    inflow_change_pct: float = 0.0          # applied to forecast inflow
    capacity_change_pct: float = 0.0        # e.g. -15 = attrition / absence spike
    efficiency_pct: float = 100.0           # productivity per FTE relative to baseline
    first_query_rate: float | None = None   # None = use observed rate; lower = completeness check at intake
    extra_staff: dict = field(default_factory=dict)
    label: str = "SIMULATED"


def baseline_inputs(root: Path = ROOT):
    db = root / "database" / "insureops.db"
    last = query("SELECT department, planned_staff, closing_backlog FROM syn_capacity_daily WHERE date=(SELECT MAX(date) FROM syn_capacity_daily)", db_path=db)
    q = query("""SELECT AVG(n>0) AS first_query_rate, AVG(n) AS queries_per_claim FROM
                 (SELECT c.claim_id, c.doc_queries n FROM syn_claim c WHERE c.claim_received_date >= '2025-04-01' AND c.claim_status <> 'Outstanding')""", db_path=db).iloc[0]
    within = query("""SELECT CASE WHEN doc_queries=0 THEN '0' WHEN doc_queries=1 THEN '1' ELSE '2+' END AS band,
                             AVG(julianday(settlement_date)-julianday(claim_received_date) <= 30) AS p30,
                             AVG(julianday(settlement_date)-julianday(claim_received_date)) AS mean_days
                      FROM syn_claim WHERE claim_status='Settled' AND claim_received_date >= '2025-04-01' GROUP BY band""", db_path=db)
    # 6-month daily path from the monthly seasonal model, so the horizon includes the monsoon peak
    fc = pd.read_csv(root / "data" / "processed" / "forecast_syn_daily_from_monthly_next6.csv", parse_dates=["day"])
    return dict(staff=dict(zip(last.department, last.planned_staff)), backlog=dict(zip(last.department, last.closing_backlog)),
                first_query_rate=float(q.first_query_rate), queries_per_claim=float(q.queries_per_claim),
                p30_by_band=dict(zip(within.band, within.p30)), days_by_band=dict(zip(within.band, within.mean_days)), forecast=fc)


def rework_multiplier(first_rate: float) -> float:
    """Expected document-verification passes per claim = 1 + expected number of queries."""
    return 1 + first_rate / (1 - RESUBMISSION_INCOMPLETE)


def simulate(sc: Scenario, base: dict, horizon: int = 183) -> pd.DataFrame:
    fc = base["forecast"].iloc[:horizon]
    inflow = fc.forecast.values * (1 + sc.inflow_change_pct / 100)
    q = base["first_query_rate"] if sc.first_query_rate is None else sc.first_query_rate
    load = {"Document Verification": rework_multiplier(q), "Medical Review": 1.0, "Claims Approval": 1.0, "Settlement": 1 - REPUDIATION}
    rows = []
    backlog = dict(base["backlog"])
    for i, day in enumerate(fc.day):
        wd = WEEKDAY_CAPACITY[day.weekday()]
        for d in DEPTS:
            staff = base["staff"][d] + sc.extra_staff.get(d, 0)
            cap = staff * (1 - ABSENCE) * (1 + sc.capacity_change_pct / 100) * PRODUCTIVITY[d] * sc.efficiency_pct / 100 * wd
            incoming = inflow[i] * load[d]
            opening = backlog[d]
            processed = min(opening + incoming, cap)
            closing = opening + incoming - processed
            backlog[d] = closing
            rows.append(dict(scenario=sc.name, day=day.date(), department=d, staff=staff, capacity=cap, incoming=incoming,
                             opening_backlog=opening, processed=processed, closing_backlog=closing))
    out = pd.DataFrame(rows)
    out["data_origin"] = "SIMULATED (synthetic inputs)"
    return out


def staff_required(sc: Scenario, base: dict, horizon: int = 183, target_backlog_days: float = 2.0) -> dict:
    """Smallest staff per department whose backlog never exceeds `target_backlog_days` of average daily capacity
    (roughly: no claim waits more than ~2 working days in that queue)."""
    need = {}
    for d in DEPTS:
        lo = base["staff"][d]
        for extra in range(0, 40):
            s2 = Scenario(**{**asdict(sc), "extra_staff": {**sc.extra_staff, d: sc.extra_staff.get(d, 0) + extra}})
            sim = simulate(s2, base, horizon)
            x = sim[sim.department == d]
            avg_cap = x.capacity[x.capacity > 0].mean()
            if x.closing_backlog.max() <= target_backlog_days * avg_cap:
                need[d] = lo + sc.extra_staff.get(d, 0) + extra
                break
        else:
            need[d] = None
    return need


def summarise(sc: Scenario, base: dict, horizon: int = 183) -> dict:
    sim = simulate(sc, base, horizon)
    dv = sim[sim.department == "Document Verification"]
    q = base["first_query_rate"] if sc.first_query_rate is None else sc.first_query_rate
    p0, p1, p2 = 1 - q, q * (1 - RESUBMISSION_INCOMPLETE), q * RESUBMISSION_INCOMPLETE
    pb, db = base["p30_by_band"], base["days_by_band"]
    req = staff_required(sc, base, horizon)
    cur = {d: base["staff"][d] + sc.extra_staff.get(d, 0) for d in DEPTS}
    return dict(
        scenario=sc.name, label=sc.label, horizon_days=horizon,
        expected_incoming_claims=round(float(sim[sim.department == "Claims Approval"].incoming.sum())),
        doc_verification_workload=round(float(dv.incoming.sum())),
        doc_verification_opening_backlog=round(float(dv.opening_backlog.iloc[0])),
        doc_verification_closing_backlog=round(float(dv.closing_backlog.iloc[-1])),
        doc_verification_peak_backlog=round(float(dv.closing_backlog.max())),
        doc_verification_utilisation_pct=round(float(100 * dv.processed.sum() / dv.capacity.sum()), 1),
        doc_verification_peak_backlog_days=round(float(dv.closing_backlog.max() / dv.capacity[dv.capacity > 0].mean()), 1),
        doc_verification_avg_wait_days=round(float((dv.closing_backlog / dv.capacity[dv.capacity > 0].mean()).mean()), 1),
        days_with_backlog_over_2_days=int((dv.closing_backlog > 2 * dv.capacity[dv.capacity > 0].mean()).sum()),
        total_closing_backlog=round(float(sim.groupby("department").closing_backlog.last().sum())),
        first_query_rate_pct=round(100 * q, 1),
        est_pct_settled_within_30_days_excl_queue=round(100 * (p0 * pb["0"] + p1 * pb["1"] + p2 * pb["2+"]), 1),
        est_mean_days_to_settle=round(p0 * db["0"] + p1 * db["1"] + p2 * db["2+"], 1),
        current_staff_total=sum(cur.values()),
        staff_required_total=sum(v for v in req.values() if v) if all(req.values()) else None,
        additional_staff_required=(sum(req.values()) - sum(cur.values())) if all(req.values()) else None,
        staff_required_by_department=req,
    )


def monthly_staff_plan(sc: Scenario, base: dict, target_utilisation: float = 0.85) -> pd.DataFrame:
    """FTE needed per department per forecast month at a target utilisation (forward-looking plan)."""
    sim = simulate(sc, base)
    sim["month"] = pd.to_datetime(sim.day).dt.strftime("%Y-%m")
    sim["wd"] = pd.to_datetime(sim.day).dt.weekday.map(lambda w: WEEKDAY_CAPACITY[w])
    g = sim.groupby(["month", "department"]).agg(incoming=("incoming", "sum"), workdays=("wd", "sum"), staff=("staff", "first")).reset_index()
    g["fte_required"] = g.apply(lambda r: math.ceil(r.incoming / (r.workdays * PRODUCTIVITY[r.department] * (1 - ABSENCE)
                                                                  * (1 + sc.capacity_change_pct / 100) * sc.efficiency_pct / 100 * target_utilisation)), axis=1)
    g["gap_fte"] = g.fte_required - g.staff
    g["scenario"] = sc.name
    return g


SCENARIOS = [
    Scenario("A. Normal operating conditions"),
    Scenario("B. Claims inflow +20%", inflow_change_pct=20),
    Scenario("C. Processing capacity -15%", capacity_change_pct=-15),
    Scenario("D. Intervention: completeness check at intake", first_query_rate=0.15),
    Scenario("E. +20% inflow with intervention", inflow_change_pct=20, first_query_rate=0.15),
]


def main(root: Path):
    base = baseline_inputs(root)
    res = [summarise(s, base) for s in SCENARIOS]
    plans = pd.concat([monthly_staff_plan(s, base) for s in SCENARIOS], ignore_index=True)
    plans.to_csv(root / "data" / "processed" / "capacity_monthly_staff_plan.csv", index=False)
    print(plans[plans.scenario.str.startswith("A.")].pivot(index="month", columns="department", values="gap_fte"))
    df = pd.DataFrame(res)
    df.to_csv(root / "data" / "processed" / "capacity_scenarios.csv", index=False)
    meta = {k: v for k, v in base.items() if k != "forecast"}
    (root / "data" / "processed" / "capacity_baseline.json").write_text(json.dumps(meta, indent=2, default=float))
    pd.set_option("display.width", 250)
    print(json.dumps(meta, indent=2, default=float))
    print(df.drop(columns=["staff_required_by_department"]).T.to_string())


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT)
