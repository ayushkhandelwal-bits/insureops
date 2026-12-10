"""Analytical queries used by the app, the findings script and the AI assistant.

Each function returns a DataFrame and states its data origin in its name:
  real_*  -> IRDAI tables (REAL)
  syn_*   -> Insurer X (SYNTHETIC)
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from .database import query
except ImportError:  # run as a script
    from database import query

CUTOFF = "2026-03-31 23:59:59"
STAGE_ORDER = ["Pre-authorisation decision", "Final (discharge) authorisation", "Document verification",
               "Medical review / bill audit", "Claim decision", "Settlement payment"]


# ======================================================================= REAL
def real_development() -> pd.DataFrame:
    d = query("SELECT * FROM v_irdai_claims_development_annual ORDER BY fiscal_year")
    d["repudiation_rate_pct"] = 100 * d.claims_repudiated / (d.claims_paid + d.claims_repudiated)
    d["disallowed_pct_of_claimed_on_paid"] = 100 * d.disallowed_amount_cr / (d.paid_amount_cr + d.disallowed_amount_cr)
    d["avg_paid_claim_rs"] = d.paid_amount_cr * 1e7 / d.claims_paid
    d["new_claims_growth_pct"] = d.new_claims.pct_change() * 100
    return d


def real_ageing(claim_state: str = "Outstanding", measure: str = "Number", handling: str = "Grand Total",
                claim_type: str = "Total") -> pd.DataFrame:
    d = query("""SELECT fiscal_year, ageing_bucket, value FROM v_irdai_ageing
                 WHERE claim_state=? AND measure=? AND handling=? AND claim_type=? ORDER BY fiscal_year, ageing_bucket""",
              (claim_state, measure, handling, claim_type))
    d["share_pct"] = 100 * d.value / d.groupby("fiscal_year").value.transform("sum")
    return d


def real_channel_type(fiscal_year: str = "2024-25") -> pd.DataFrame:
    d = query("SELECT * FROM v_irdai_channel_type WHERE fiscal_year=?", (fiscal_year,))
    tot_new = d[d.claim_type == "Total"].new_claims.sum()
    d["share_of_new_claims_pct"] = 100 * d.new_claims / tot_new
    d["paid_within_1_month_pct"] = 100 * d.paid_within_1_month / d.claims_paid
    d["repudiation_rate_pct"] = 100 * d.claims_repudiated / (d.claims_paid + d.claims_repudiated)
    d["avg_paid_claim_rs"] = d.paid_amount_cr * 1e7 / d.claims_paid
    return d


def real_type_mix_trend() -> pd.DataFrame:
    """Share of new claims by settlement mode, FY 2016-17 onward (consistent classification)."""
    d = query("""SELECT fiscal_year, claim_type, SUM(new_claims) AS new_claims FROM v_irdai_channel_type
                 WHERE claim_type <> 'Total' AND fiscal_year >= '2016-17' GROUP BY 1, 2""")
    d["share_pct"] = 100 * d.new_claims / d.groupby("fiscal_year").new_claims.transform("sum")
    return d


def real_channel_trend() -> pd.DataFrame:
    d = query("""SELECT fiscal_year, handling, new_claims, claims_paid, paid_within_1_month, claims_repudiated
                 FROM v_irdai_channel_type WHERE claim_type='Total' ORDER BY fiscal_year""")
    d["paid_within_1_month_pct"] = 100 * d.paid_within_1_month / d.claims_paid
    d["share_of_new_claims_pct"] = 100 * d.new_claims / d.groupby("fiscal_year").new_claims.transform("sum")
    return d


def real_sahi(fiscal_year: str = "2024-25") -> pd.DataFrame:
    d = query("SELECT * FROM v_irdai_sahi_claims_status WHERE fiscal_year=? AND claims_intimated > 1000", (fiscal_year,))
    d["outstanding_pct_of_intimated"] = 100 * d.closing_outstanding / d.claims_intimated
    d["repudiation_rate_pct"] = 100 * d.claims_repudiated / (d.claims_paid + d.claims_repudiated)
    return d.sort_values("claims_intimated", ascending=False)


def real_icr_segments() -> pd.DataFrame:
    return query("SELECT fiscal_year, segment, net_earned_premium_cr, claims_incurred_cr, icr_pct FROM v_irdai_icr "
                 "WHERE insurer='Grand Total' ORDER BY fiscal_year, segment")


def real_state_cashless(fiscal_year: str = "2024-25") -> pd.DataFrame:
    d = query("SELECT state, settlement_mode, SUM(claims_paid) AS claims_paid, SUM(paid_amount_cr) AS paid_amount_cr "
              "FROM v_irdai_state_settlement WHERE fiscal_year=? GROUP BY 1, 2", (fiscal_year,))
    w = d.pivot_table(index="state", columns="settlement_mode", values="claims_paid", aggfunc="sum").fillna(0)
    ind = [c for c in ["Cashless", "Reimbursement", "Both Cashless & Reimbursement"] if c in w]
    w["indemnity_claims_paid"] = w[ind].sum(axis=1)
    w["cashless_share_pct"] = 100 * w["Cashless"] / w["indemnity_claims_paid"]
    return w.reset_index().sort_values("indemnity_claims_paid", ascending=False)


# ======================================================================= SYNTHETIC
@lru_cache(maxsize=1)
def _events() -> pd.DataFrame:
    e = query("SELECT * FROM v_syn_stage_durations")
    for c in ("event_start_time", "event_end_time"):
        e[c] = pd.to_datetime(e[c])
    return e


def syn_stage_summary(handled_by: str | None = None) -> pd.DataFrame:
    e = _events()
    e = e[e.event_status != "In progress"]
    if handled_by:
        e = e[e.handled_by == handled_by]
    g = e.groupby("stage").duration_hours
    s = pd.DataFrame({"events": g.size(), "mean_hours": g.mean(), "median_hours": g.median(),
                      "p90_hours": g.quantile(0.9)}).reindex(STAGE_ORDER).dropna(how="all")
    s["mean_days"] = s.mean_hours / 24
    s["median_days"] = s.median_hours / 24
    return s.reset_index()


def syn_sla_compliance() -> pd.DataFrame:
    e = _events()
    rows = []
    for stage, sla in [("Pre-authorisation decision", 1), ("Final (discharge) authorisation", 3)]:
        x = e[e.stage == stage]
        for hb, g in [("All", x)] + list(x.groupby("handled_by")):
            rows.append(dict(sla=f"{stage} <= {sla} h", handled_by=hb, cases=len(g), breaches=int(g.sla_breached.sum()),
                             breach_rate_pct=100 * g.sla_breached.mean()))
    r = syn_reimbursement_sla()
    for hb, g in [("All", r)] + list(r.groupby("handled_by")):
        rows.append(dict(sla="Non-cashless decision <= 15 days of last document", handled_by=hb, cases=len(g),
                         breaches=int(g.breached.sum()), breach_rate_pct=100 * g.breached.mean()))
    return pd.DataFrame(rows)


def syn_reimbursement_sla() -> pd.DataFrame:
    d = query("""
        SELECT c.claim_id, c.claim_type, c.handled_by, c.claim_status, c.decision_date, c.doc_queries,
               (SELECT MAX(e.event_start_time) FROM syn_claim_event e WHERE e.claim_id=c.claim_id
                  AND e.event_name IN ('Documents submitted','Additional documents received')) AS last_document
        FROM syn_claim c WHERE c.claim_type <> 'Cashless' AND c.decision_date IS NOT NULL""")
    d["days_last_doc_to_decision"] = (pd.to_datetime(d.decision_date) - pd.to_datetime(d.last_document)).dt.total_seconds() / 86400
    d["breached"] = d.days_last_doc_to_decision > 15
    return d


def syn_turnaround_by_queries() -> pd.DataFrame:
    d = query("SELECT claim_type, doc_queries, days_to_settlement FROM v_syn_claims WHERE claim_status='Settled'")
    d["doc_queries_band"] = pd.cut(d.doc_queries, [-1, 0, 1, 99], labels=["0 queries", "1 query", "2+ queries"])
    g = d.groupby(["claim_type", "doc_queries_band"], observed=True).days_to_settlement
    out = pd.DataFrame({"claims": g.size(), "median_days": g.median(), "mean_days": g.mean(),
                        "pct_within_30_days": g.apply(lambda x: 100 * (x <= 30).mean())}).reset_index()
    return out


def syn_turnaround_trend() -> pd.DataFrame:
    d = query("SELECT received_month, claim_type, days_to_settlement FROM v_syn_claims WHERE claim_status='Settled'")
    g = d.groupby(["received_month"]).days_to_settlement
    return pd.DataFrame({"median_days": g.median(), "pct_within_30_days": g.apply(lambda x: 100 * (x <= 30).mean()),
                         "claims": g.size()}).reset_index()


def syn_wait_decomposition() -> pd.DataFrame:
    """Where does a settled claim's time go? Mean days per segment (non-overlapping)."""
    d = query("""SELECT c.claim_id, c.claim_type, c.claim_received_date, c.documents_first_received, c.settlement_date,
                    (SELECT MAX(e.event_end_time) FROM syn_claim_event e WHERE e.claim_id=c.claim_id AND e.event_name='Document verification' AND e.event_status='Completed') AS doc_ok,
                    (SELECT MAX(e.event_end_time) FROM syn_claim_event e WHERE e.claim_id=c.claim_id AND e.event_name='Medical review / bill audit') AS med_done,
                    (SELECT MAX(e.event_end_time) FROM syn_claim_event e WHERE e.claim_id=c.claim_id AND e.event_name='Claim decision') AS decided
                 FROM syn_claim c WHERE c.claim_status='Settled' AND c.claim_received_date >= '2025-04-01'""")
    for c in ["claim_received_date", "documents_first_received", "doc_ok", "med_done", "decided", "settlement_date"]:
        d[c] = pd.to_datetime(d[c])
    seg = {
        "Before documents arrive (treatment + submission)": (d.documents_first_received - d.claim_received_date),
        "Document verification incl. queries": (d.doc_ok - d.documents_first_received),
        "Medical review / bill audit": (d.med_done - d.doc_ok),
        "Claim decision": (d.decided - d.med_done),
        "Settlement payment": (d.settlement_date - d.decided),
    }
    rows = []
    for ct, idx in [("All", d.index)] + list(d.groupby("claim_type").groups.items()):
        tot = sum(s.loc[idx].dt.total_seconds().mean() for s in seg.values())
        for k, s in seg.items():
            v = s.loc[idx].dt.total_seconds().mean()
            rows.append(dict(claim_type=ct, segment=k, mean_days=v / 86400, share_pct=100 * v / tot))
    return pd.DataFrame(rows)


def syn_open_claims_ageing() -> pd.DataFrame:
    d = query("SELECT current_stage, claim_type, age_days, claim_amount FROM v_syn_open_claims")
    d["age_bucket"] = pd.cut(d.age_days, [-1, 7, 15, 30, 60, 1e9], labels=["0-7 days", "8-15 days", "16-30 days", "31-60 days", ">60 days"])
    return d


def syn_backlog_monthly() -> pd.DataFrame:
    d = query("SELECT * FROM v_syn_capacity")
    d["month"] = d.date.str[:7]
    g = d.groupby(["month", "department"]).agg(received=("claims_received", "sum"), processed=("claims_processed", "sum"),
                                               capacity=("daily_processing_capacity", "sum"),
                                               avg_backlog=("closing_backlog", "mean"), month_end_backlog=("closing_backlog", "last"),
                                               avg_staff=("available_staff", "mean")).reset_index()
    g["utilisation_pct"] = 100 * g.processed / g.capacity
    return g


def syn_bottleneck_table() -> pd.DataFrame:
    """Per back-office stage: median queue wait, mean backlog, peak backlog, utilisation."""
    s = syn_stage_summary().set_index("stage")
    cap = query("SELECT department, AVG(closing_backlog) b, MAX(closing_backlog) mb, "
                "SUM(claims_processed)*1.0/SUM(daily_processing_capacity) u FROM syn_capacity_daily GROUP BY department")
    m = {"Document Verification": "Document verification", "Medical Review": "Medical review / bill audit",
         "Claims Approval": "Claim decision", "Settlement": "Settlement payment"}
    cap["stage"] = cap.department.map(m)
    cap = cap.set_index("stage")
    out = s.join(cap, how="inner")
    out = out.rename(columns={"b": "mean_backlog", "mb": "peak_backlog", "u": "utilisation"})
    out["utilisation_pct"] = 100 * out.utilisation
    return out.reset_index()[["stage", "department", "events", "median_days", "mean_days", "p90_hours", "mean_backlog", "peak_backlog", "utilisation_pct"]]


def syn_query_reasons() -> pd.DataFrame:
    return query("""SELECT remarks AS reason, COUNT(*) AS queries, ROUND(100.0*COUNT(*)/SUM(COUNT(*)) OVER (),1) AS share_pct
                    FROM syn_claim_event WHERE event_status='Query raised' GROUP BY remarks ORDER BY queries DESC""")
