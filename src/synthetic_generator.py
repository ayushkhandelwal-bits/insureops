"""Synthetic claims operation for ONE FICTIONAL health insurer ("Insurer X").

Everything this script writes is SYNTHETIC. It is not insurer data. It exists because no
public source publishes claim-level event logs, staffing or daily inflow (see
docs/data_source_register.md, S5). Every assumption is listed in docs/assumptions.md and in
the ASSUMPTIONS dict below; calibration targets come from IRDAI Handbook 2024-25 Table 66.

Design: day-by-day queue simulation. Claims arrive, go through hour-level cashless
authorisations, then through four back-office queues with finite daily capacity. Waiting
time therefore comes from workload vs capacity, not from a hard-coded delay, and the
event log and the capacity table are consistent by construction.

Usage: python -I src/synthetic_generator.py <project_root> [seed]
"""
import sys
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ASSUMPTIONS = {
    # period and volume
    "start": "2023-04-01", "end": "2026-03-31",           # three financial years; data cut-off = end
    "base_daily_claims": 62,                              # FY24 average intimations per day for Insurer X (scale choice)
    "annual_growth": 0.16,                                # IRDAI T66: new claims CAGR FY16-FY25 ~16%
    "month_factor": {1: 0.95, 2: 0.92, 3: 0.97, 4: 0.96, 5: 0.98, 6: 1.00, 7: 1.08, 8: 1.13,
                     9: 1.15, 10: 1.07, 11: 0.98, 12: 0.94},   # monsoon vector-borne disease peak (assumption)
    "weekday_factor": [1.08, 1.04, 1.02, 1.01, 1.00, 0.95, 0.80],  # Mon..Sun
    "dispersion_k": 25,                                   # negative-binomial overdispersion
    "outbreak": ("2024-09-01", "2024-10-15", 0.22),       # one-off +22% surge (illustrates stress), assumption
    # mix (IRDAI T66 FY25: only-cashless 57%, only-reimbursement 38%, benefit 4%, TPA 68%)
    "claim_type_mix": {"Cashless": 0.58, "Reimbursement": 0.37, "Benefit": 0.05},
    "tpa_share": 0.68,
    # amounts (IRDAI T66 FY25: avg paid ~Rs 28,900 per claim)
    "amount_median": {"Cashless": 21000, "Reimbursement": 14000, "Benefit": 45000},
    "amount_sigma": 0.9,
    # decisions (IRDAI T66 FY25 repudiation share of decided claims 5.7-13.2% by channel/type)
    "repudiation_p": {"Cashless": 0.065, "Reimbursement": 0.105, "Benefit": 0.09},
    "deduction_mean": 0.16,                               # T66 FY25: disallowed ~16% of claimed on paid claims
    # cashless authorisation (hours)
    "preauth_median_h": 0.38, "preauth_sigma": 0.6, "preauth_query_p": 0.12,
    "discharge_median_h": 1.25, "discharge_sigma": 0.5,
    "night_weekend_slowdown": 1.35, "tpa_auth_factor": 1.12,
    "los_mean_days": 3.2,
    # documents
    "hospital_doc_days": (1, 8),                         # cashless: hospital sends final documents
    "customer_doc_days": (1, 15),                         # reimbursement: customer submits after discharge
    "incomplete_docs_p": {"TPA": 0.30, "In-house": 0.26}, # first submission incomplete
    "incomplete_again_p": 0.35,                           # share of resubmissions still incomplete
    "query_response_days": (2, 14),
    # back-office productivity (claims per FTE per working day) and planning
    "productivity": {"Document Verification": 15, "Medical Review": 13, "Claims Approval": 32, "Settlement": 48},
    "planning_buffer": 1.10, "absence_p": 0.07, "saturday_capacity": 0.5,
    "hiring_lag_quarters": 1,
}

QUERY_REASONS = ["Discharge summary missing", "Itemised bill missing", "Investigation reports missing",
                 "KYC / bank details missing", "Prescription / doctor's note missing"]
QUERY_REASON_P = [0.28, 0.24, 0.20, 0.16, 0.12]   # assumption (illustrative mix)
DEPTS = ["Document Verification", "Medical Review", "Claims Approval", "Settlement"]
STAKEHOLDER = {"Intake": "Insurer", "Pre-authorisation": None, "Final Authorisation": None,
               "Document Verification": None, "Medical Review": "Insurer medical team",
               "Claims Approval": "Insurer claims team", "Settlement": "Insurer finance"}
CHANNELS = {"Cashless": (["Hospital insurance desk"], [1.0]),
            "Reimbursement": (["Mobile app", "Email", "Branch", "Call centre"], [0.45, 0.25, 0.15, 0.15]),
            "Benefit": (["Mobile app", "Email", "Branch", "Call centre"], [0.40, 0.30, 0.20, 0.10])}

# State weights: share of claims paid by state, IRDAI T72 FY 2024-25 (REAL, used only for calibration)
CITY_BY_STATE = {
    "Maharashtra": ["Mumbai", "Pune", "Nagpur", "Nashik"], "Tamil Nadu": ["Chennai", "Coimbatore", "Madurai"],
    "Karnataka": ["Bengaluru", "Mysuru", "Hubballi"], "Delhi": ["New Delhi"], "Gujarat": ["Ahmedabad", "Surat", "Vadodara"],
    "Telangana": ["Hyderabad", "Warangal"], "Uttar Pradesh": ["Lucknow", "Noida", "Kanpur"], "Haryana": ["Gurugram", "Faridabad"],
    "West Bengal": ["Kolkata", "Howrah"], "Kerala": ["Kochi", "Thiruvananthapuram"], "Andhra Pradesh": ["Visakhapatnam", "Vijayawada"],
    "Rajasthan": ["Jaipur", "Jodhpur"], "Madhya Pradesh": ["Indore", "Bhopal"], "Punjab": ["Ludhiana", "Amritsar"],
    "Odisha": ["Bhubaneswar"], "Bihar": ["Patna"],
}


def state_weights(root: Path):
    t = pd.read_csv(root / "data/processed/irdai_t72_state_claim_settlement.csv")
    t = t[(t.fiscal_year == "2024-25") & (t.metric == "claims_paid_count") & (t.basis == "Total") & (~t.is_total_row)]
    w = t.groupby("state").value.sum()
    w = w[w.index.isin(CITY_BY_STATE)]
    return (w / w.sum()).to_dict()


def make_hospitals(rng, sw):
    rows, hid = [], 1
    for state, share in sw.items():
        n = max(3, int(round(share * 400)))
        for _ in range(n):
            city = rng.choice(CITY_BY_STATE[state])
            cat = rng.choice(["Multi-speciality", "Single-speciality", "Nursing home", "Day-care centre"], p=[0.38, 0.22, 0.30, 0.10])
            rows.append(dict(hospital_id=f"H{hid:04d}", hospital_name=f"Fictional Hospital {hid:04d}", city=city, state=state,
                             hospital_category=cat, is_network=int(rng.random() < 0.85)))
            hid += 1
    return pd.DataFrame(rows)


def make_policies(rng, n, start):
    types = ["Individual", "Family Floater", "Group", "Senior Citizen", "Top-up / Super top-up"]
    p = rng.choice(types, size=n, p=[0.22, 0.30, 0.38, 0.06, 0.04])
    si_choices = {"Individual": [3e5, 5e5, 10e5], "Family Floater": [5e5, 10e5, 15e5, 25e5], "Group": [2e5, 3e5, 5e5],
                  "Senior Citizen": [3e5, 5e5, 10e5], "Top-up / Super top-up": [10e5, 20e5, 50e5]}
    rate = {"Individual": 0.035, "Family Floater": 0.040, "Group": 0.030, "Senior Citizen": 0.070, "Top-up / Super top-up": 0.006}
    si = np.array([rng.choice(si_choices[t]) for t in p])
    ps = pd.Timestamp(start) - pd.to_timedelta(rng.integers(0, 365, n), unit="D")
    prem = np.round(si * np.array([rate[t] for t in p]) * rng.lognormal(0, 0.18, n), -1)
    return pd.DataFrame(dict(policy_id=[f"P{i:06d}" for i in range(1, n + 1)], customer_id=[f"C{i:06d}" for i in range(1, n + 1)],
                             policy_type=p, sum_insured=si, policy_start_date=ps.date, policy_end_date=(ps + pd.DateOffset(years=1) - pd.Timedelta(days=1)).date,
                             premium_amount=prem))


def daily_inflow(rng, A):
    days = pd.date_range(A["start"], A["end"], freq="D")
    t = (days - days[0]).days.values / 365.0
    lam = A["base_daily_claims"] * (1 + A["annual_growth"]) ** t
    lam *= np.array([A["month_factor"][m] for m in days.month]) * np.array([A["weekday_factor"][w] for w in days.weekday])
    o0, o1, bump = A["outbreak"]
    lam *= np.where((days >= o0) & (days <= o1), 1 + bump, 1.0)
    k = A["dispersion_k"]
    counts = rng.poisson(rng.gamma(k, lam / k))
    return days, counts


def hours(rng, median, sigma):
    return float(rng.lognormal(np.log(median), sigma))


def off_hours(ts):
    return ts.hour < 8 or ts.hour >= 20 or ts.weekday() == 6


def generate(root: Path, seed: int = 42):
    A = ASSUMPTIONS
    rng = np.random.default_rng(seed)
    sw = state_weights(root)
    hospitals = make_hospitals(rng, sw)
    net_h = hospitals[hospitals.is_network == 1]
    policies = make_policies(rng, 60000, A["start"])
    days, counts = daily_inflow(rng, A)
    end_ts = pd.Timestamp(A["end"]) + pd.Timedelta(hours=23, minutes=59)

    claims, events = [], []
    arrivals = {}            # date -> list of (claim_idx, dept, ts)
    ev_id = [0]

    def add_event(ci, name, dept, stake, s, e, status, remarks="", info=0, sla=None):
        ev_id[0] += 1
        breached = None
        if sla is not None and e is not None:
            breached = int((e - s).total_seconds() / 3600 > sla)
        events.append(dict(event_id=f"E{ev_id[0]:08d}", claim_id=claims[ci]["claim_id"], event_name=name, assigned_department=dept,
                           assigned_stakeholder=stake, event_start_time=s, event_end_time=e, event_status=status, remarks=remarks,
                           additional_information_requested=info, sla_hours=sla, sla_breached=breached))

    current_day = [None]

    def enqueue(ci, dept, ts):
        d = ts.normalize() + pd.Timedelta(days=1) if ts.hour >= 17 else ts.normalize()
        if current_day[0] is not None and d <= current_day[0]:
            d = current_day[0] + pd.Timedelta(days=1)     # work finished today is picked up tomorrow
        if d > end_ts:
            claims[ci]["_pending"] = (dept, ts)
            return
        arrivals.setdefault(d, []).append((ci, dept, ts))

    # ---------------------------------------------------------- arrivals and front-end
    cid = 0
    types = list(A["claim_type_mix"])
    for day, n in zip(days, counts):
        for _ in range(n):
            cid += 1
            ct = rng.choice(types, p=list(A["claim_type_mix"].values()))
            handled = "TPA" if rng.random() < A["tpa_share"] else "In-house"
            pol = policies.iloc[rng.integers(len(policies))]
            hosp = (net_h if ct == "Cashless" else hospitals).sample(1, random_state=int(rng.integers(1e9))).iloc[0]
            amt = min(float(rng.lognormal(np.log(A["amount_median"][ct]), A["amount_sigma"])), float(pol.sum_insured))
            amt = round(max(amt, 1500), -1)
            chan = rng.choice(CHANNELS[ct][0], p=CHANNELS[ct][1])
            hr = int(rng.choice(np.arange(24), p=np.array([1, 1, 1, 1, 1, 2, 3, 5, 7, 8, 9, 9, 8, 7, 7, 6, 6, 5, 4, 3, 2, 2, 1, 1]) / 100))
            intimation = day + pd.Timedelta(hours=hr, minutes=int(rng.integers(60)))
            los = max(1, int(rng.geometric(1 / A["los_mean_days"])))
            stake_auth = "TPA" if handled == "TPA" else "Insurer claims team"
            c = dict(claim_id=f"CLM{cid:07d}", policy_id=pol.policy_id, hospital_id=hosp.hospital_id, claim_type=ct,
                     handled_by=handled, claim_amount=amt, approved_amount=None, claim_status="Outstanding",
                     claim_received_date=intimation, claim_channel=chan, city=hosp.city, state=hosp.state,
                     admission_date=None, discharge_date=None, decision_date=None, settlement_date=None, current_stage="Intake",
                     doc_queries=0, _stake=stake_auth)
            claims.append(c)
            ci = len(claims) - 1
            add_event(ci, "Claim intimation", "Intake", "Policyholder / hospital", intimation, intimation, "Completed", remarks=chan)

            if ct == "Cashless":
                adm = intimation
                c["admission_date"] = adm
                f = A["tpa_auth_factor"] if handled == "TPA" else 1.0
                f *= A["night_weekend_slowdown"] if off_hours(adm) else 1.0
                dur = hours(rng, A["preauth_median_h"] * f, A["preauth_sigma"])
                q = rng.random() < A["preauth_query_p"]
                if q:
                    dur += float(rng.uniform(1, 6))
                add_event(ci, "Pre-authorisation decision", "Pre-authorisation", stake_auth, adm, adm + pd.Timedelta(hours=dur),
                          "Completed", remarks="Query to hospital" if q else "", info=int(q), sla=1.0)
                disc_req = adm + pd.Timedelta(days=los, hours=float(rng.uniform(-3, 3)))
                c["discharge_date"] = disc_req
                f2 = (A["tpa_auth_factor"] if handled == "TPA" else 1.0) * (A["night_weekend_slowdown"] if off_hours(disc_req) else 1.0)
                d2 = hours(rng, A["discharge_median_h"] * f2, A["discharge_sigma"])
                add_event(ci, "Final (discharge) authorisation", "Final Authorisation", stake_auth, disc_req, disc_req + pd.Timedelta(hours=d2),
                          "Completed", sla=3.0)
                docs = disc_req + pd.Timedelta(days=int(rng.integers(*A["hospital_doc_days"])), hours=float(rng.uniform(0, 8)))
                add_event(ci, "Documents submitted", "Intake", "Hospital", docs, docs, "Completed")
            else:
                adm = intimation - pd.Timedelta(days=int(rng.integers(0, 4)))
                c["admission_date"] = adm
                c["discharge_date"] = adm + pd.Timedelta(days=los)
                lag = int(rng.integers(*A["customer_doc_days"])) if ct == "Reimbursement" else int(rng.integers(1, 10))
                docs = max(c["discharge_date"], intimation) + pd.Timedelta(days=lag, hours=float(rng.uniform(0, 8)))
                add_event(ci, "Documents submitted", "Intake", "Policyholder", docs, docs, "Completed")
            c["_docs_ts"] = docs
            c["_first_docs_ts"] = docs
            enqueue(ci, "Document Verification", docs)

    # ---------------------------------------------------------- staffing plan (quarterly, lagged)
    inflow = pd.Series(counts, index=days)
    q_avg = inflow.resample("QS-APR").mean()
    plan = {}
    for dept in DEPTS:
        rework = 1 + (np.mean(list(A["incomplete_docs_p"].values())) * 1.4 if dept == "Document Verification" else 0)
        share = 1 - 0.08 * (dept == "Settlement")          # repudiated claims skip settlement
        for i, qs in enumerate(q_avg.index):
            ref = q_avg.iloc[max(0, i - A["hiring_lag_quarters"])]     # staff planned on last quarter's volume
            need = ref * 7 / 5.5 * share * rework / A["productivity"][dept] / (1 - A["absence_p"]) * A["planning_buffer"]
            plan[(dept, qs)] = max(2, int(np.ceil(need)))

    # ---------------------------------------------------------- back-office queues
    queues = {d: deque() for d in DEPTS}
    cap_rows = []
    work_days = pd.date_range(A["start"], A["end"], freq="D")
    for d in work_days:
        current_day[0] = d
        todays = arrivals.pop(d, [])
        qs = q_avg.index[q_avg.index <= d][-1]
        for dept in DEPTS:
            opening = len(queues[dept])
            new = [(ci, ts) for (ci, dd, ts) in todays if dd == dept]
            queues[dept].extend(new)
            arrived_today = len(new)
            staff_planned = plan[(dept, qs)]
            if d.weekday() == 6:
                staff = 0
            else:
                staff = int(rng.binomial(staff_planned, 1 - A["absence_p"]))
            prod = A["productivity"][dept] * float(rng.normal(1.0, 0.08))
            cap = int(round(staff * prod * (A["saturday_capacity"] if d.weekday() == 5 else 1.0)))
            processed = 0
            while queues[dept] and processed < cap:
                ci, ts = queues[dept].popleft()
                processed += 1
                start = max(ts, d + pd.Timedelta(hours=9))
                done = d + pd.Timedelta(hours=float(rng.uniform(10, 18.5)))
                if done < start:
                    done = start + pd.Timedelta(minutes=int(rng.integers(10, 90)))
                c = claims[ci]
                c["current_stage"] = dept
                if dept == "Document Verification":
                    p_inc = A["incomplete_docs_p"][c["handled_by"]] if c["doc_queries"] == 0 else A["incomplete_again_p"]
                    if c["claim_type"] == "Benefit":
                        p_inc *= 0.6
                    if rng.random() < p_inc:
                        c["doc_queries"] += 1
                        add_event(ci, "Document verification", dept, c["_stake"] if c["_stake"] == "TPA" else "Insurer claims team",
                                  ts, done, "Query raised", remarks=rng.choice(QUERY_REASONS, p=QUERY_REASON_P), info=1)
                        resp = done + pd.Timedelta(days=int(rng.integers(*A["query_response_days"])), hours=float(rng.uniform(0, 6)))
                        add_event(ci, "Additional documents received", "Intake", "Hospital" if c["claim_type"] == "Cashless" else "Policyholder",
                                  resp, resp, "Completed")
                        c["_docs_ts"] = resp
                        enqueue(ci, dept, resp)
                        continue
                    add_event(ci, "Document verification", dept, c["_stake"] if c["_stake"] == "TPA" else "Insurer claims team", ts, done, "Completed")
                    enqueue(ci, "Medical Review", done)
                elif dept == "Medical Review":
                    add_event(ci, "Medical review / bill audit", dept, "TPA" if c["handled_by"] == "TPA" else STAKEHOLDER[dept], ts, done, "Completed")
                    enqueue(ci, "Claims Approval", done)
                elif dept == "Claims Approval":
                    rep = rng.random() < A["repudiation_p"][c["claim_type"]]
                    c["decision_date"] = done
                    if rep:
                        c["claim_status"], c["approved_amount"] = "Repudiated", 0.0
                        add_event(ci, "Claim decision", dept, STAKEHOLDER[dept], ts, done, "Completed", remarks="Repudiated")
                        c["current_stage"] = "Closed"
                    else:
                        ded = 0.0 if c["claim_type"] == "Benefit" else float(rng.beta(1.3, 1.3 / A["deduction_mean"] - 1.3))
                        c["approved_amount"] = round(c["claim_amount"] * (1 - ded), -1)
                        add_event(ci, "Claim decision", dept, STAKEHOLDER[dept], ts, done, "Completed",
                                  remarks="Approved in full" if ded < 0.01 else "Approved with deductions")
                        enqueue(ci, "Settlement", done)
                else:
                    add_event(ci, "Settlement payment", dept, STAKEHOLDER[dept], ts, done, "Completed",
                              remarks="Paid to hospital" if c["claim_type"] == "Cashless" else "Paid to policyholder")
                    c["claim_status"], c["settlement_date"], c["current_stage"] = "Settled", done, "Closed"
            cap_rows.append(dict(date=d.date(), department=dept, planned_staff=staff_planned, available_staff=staff,
                                 daily_processing_capacity=cap, claims_received=arrived_today, claims_processed=processed,
                                 opening_backlog=opening, closing_backlog=len(queues[dept])))

    # ---------------------------------------------------------- open work at cut-off
    for dept in DEPTS:
        for (ci, ts) in queues[dept]:
            add_event(ci, {"Document Verification": "Document verification", "Medical Review": "Medical review / bill audit",
                           "Claims Approval": "Claim decision", "Settlement": "Settlement payment"}[dept], dept,
                      STAKEHOLDER[dept] or ("TPA" if claims[ci]["handled_by"] == "TPA" else "Insurer claims team"), ts, None, "In progress")
            claims[ci]["current_stage"] = dept
    for c in claims:
        if "_pending" in c:
            c["current_stage"] = "Awaiting documents"

    cl = pd.DataFrame(claims)
    first_docs = cl.pop("_first_docs_ts")
    for col in ["_stake", "_docs_ts", "_pending"]:
        if col in cl:
            cl.pop(col)
    cl["documents_first_received"] = first_docs
    cl["data_origin"] = "SYNTHETIC"
    ev = pd.DataFrame(events)
    ev["data_origin"] = "SYNTHETIC"
    cap = pd.DataFrame(cap_rows)
    cap["data_origin"] = "SYNTHETIC"
    hospitals["data_origin"] = "SYNTHETIC"
    used = set(cl.policy_id)
    policies = policies[policies.policy_id.isin(used)].copy()
    policies["data_origin"] = "SYNTHETIC"
    return dict(syn_policy=policies, syn_hospital=hospitals, syn_claim=cl, syn_claim_event=ev, syn_capacity_daily=cap)


def main(root: Path, seed: int):
    out = root / "data/synthetic"
    out.mkdir(parents=True, exist_ok=True)
    tables = generate(root, seed)
    for name, df in tables.items():
        df.to_csv(out / f"{name}.csv", index=False)
        print(f"{name}: {len(df):,} rows")


if __name__ == "__main__":
    r = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
    main(r, int(sys.argv[2]) if len(sys.argv) > 2 else 42)
