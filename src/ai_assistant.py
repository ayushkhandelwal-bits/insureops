"""AI Data Assistant: natural-language questions -> validated SQL -> data-backed answers.

Flow: question -> (1) out-of-scope check -> (2) Gemini text-to-SQL, or deterministic rules when no key
-> (3) sql_validator (SELECT-only, allow-list, limits, read-only) -> (4) execute -> (5) answer text whose
numbers must all appear in the result table (else a plain deterministic summary is used) -> provenance.

The assistant never answers from its own knowledge. If no approved table can answer, it says so.

Environment variables (never hard-coded):
  GEMINI_API_KEY   free key from Google AI Studio (optional)
  GEMINI_MODEL     model id, default below; copy the current Flash id from AI Studio if it changes
"""
from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from database import DB_PATH, connect_readonly  # noqa: E402
from sql_validator import ALLOWED_OBJECTS, SQLValidationError, objects_used, run_safe  # noqa: E402

DEFAULT_MODEL = "gemini-3-flash-preview"
NO_DATA_MESSAGE = "The current dataset does not contain sufficient information to answer this question."

# ----------------------------------------------------------------------------- schema knowledge
VIEW_DOCS = {
    "v_irdai_claims_development_annual": ("REAL", "IRDAI Handbook Table 66, FY 2014-15 to 2024-25",
        "Industry health claims (excl. PA & travel) per fiscal year: opening/closing outstanding claims, new, paid, repudiated "
        "counts; amounts in Rs crore (columns ending _cr). Disallowed amount from 2020-21."),
    "v_irdai_ageing": ("REAL", "IRDAI Handbook Table 66, FY 2014-15 to 2024-25",
        "Ageing buckets of Paid / Repudiated / Outstanding claims (claim_state). measure = 'Number' or 'Amount' (Rs lakh). "
        "handling in ('TPA','Direct','Grand Total'); claim_type 'Total' for overall. Buckets are IRDAI's own: "
        "'1. < 1 month' ... '6. > 2 years'. Paid ageing from first intimation; others from last requirement."),
    "v_irdai_channel_type": ("REAL", "IRDAI Handbook Table 66, FY 2014-15 to 2024-25",
        "By handling (TPA / Direct) and claim_type (Only Cashless, Only Reimbursement, Both Cashless and Reimbursement, "
        "Benefit Based, Total; 2014-16 use Cashless/Reimbursement): new_claims, claims_paid, claims_repudiated, "
        "closing_outstanding_claims, closing_outstanding_amount_cr, paid_within_1_month, paid_amount_cr, disallowed_amount_cr, repudiated_amount_cr. "
        "Industry total by type = SUM over handling."),
    "v_irdai_sahi_claims_status": ("REAL", "IRDAI Handbook Table 53, FY 2020-21 to 2024-25",
        "Stand-alone health insurers (health-only) by insurer: claims intimated, paid, repudiated, closed without payment, "
        "opening/closing outstanding, pct_paid_within_3_months."),
    "v_irdai_icr": ("REAL", "IRDAI Handbook Table 62, FY 2015-16 to 2024-25",
        "Net earned premium, claims incurred (Rs crore) and icr_pct by insurer and segment (Government schemes, "
        "Group (excl. government), Individual family floater, Individual (non-floater), Total). insurer='Grand Total' = industry."),
    "v_irdai_state_settlement": ("REAL", "IRDAI Handbook Table 72, FY 2020-21 to 2024-25",
        "Claims paid (count, Rs crore) by state, business (Individual / Group excl. govt) and settlement_mode "
        "(Cashless, Reimbursement, Both Cashless & Reimbursement, Benefit Based). Excludes government schemes."),
    "v_syn_claims": ("SYNTHETIC", "Insurer X (fictional), claims received Apr 2023 to Mar 2026",
        "One row per claim: claim_type (Cashless/Reimbursement/Benefit), handled_by (TPA/In-house), claim_status "
        "(Settled/Repudiated/Outstanding), current_stage, channel, city, state, policy_type, hospital_category, claim_amount, "
        "approved_amount (Rs), received_month (YYYY-MM), fiscal_year, days_to_settlement, age_days, doc_queries."),
    "v_syn_stage_durations": ("SYNTHETIC", "Insurer X (fictional), Apr 2023 to Mar 2026",
        "One row per processing stage event: stage ('Pre-authorisation decision','Final (discharge) authorisation',"
        "'Document verification','Medical review / bill audit','Claim decision','Settlement payment'), assigned_department, "
        "event_status (Completed / Query raised / In progress), duration_hours, sla_hours, sla_breached (1/0), handled_by, month."),
    "v_syn_daily_inflow": ("SYNTHETIC", "Insurer X, daily, Apr 2023 to Mar 2026", "day, claim_type, claims_received."),
    "v_syn_monthly_inflow": ("SYNTHETIC", "Insurer X, monthly, Apr 2023 to Mar 2026", "month (YYYY-MM), claim_type, claims_received, claimed_amount_lakh."),
    "v_syn_capacity": ("SYNTHETIC", "Insurer X, daily by department, Apr 2023 to Mar 2026",
        "date, department (Document Verification, Medical Review, Claims Approval, Settlement), planned_staff, available_staff, "
        "daily_processing_capacity, claims_received, claims_processed, opening_backlog, closing_backlog, utilisation."),
    "v_syn_open_claims": ("SYNTHETIC", "Insurer X, open at 31 Mar 2026", "Outstanding claims: current_stage, claim_type, claim_amount, age_days."),
    "model_forecast_metrics": ("MODEL", "Hold-out evaluation", "Forecast accuracy: exercise, data_origin, frequency, model, MAE, RMSE, MAPE_pct, MAE_vs_best_baseline_pct, test_start, test_end."),
    "model_forecast_monthly": ("MODEL", "Insurer X forecast Apr-Sep 2026", "month, forecast, lo80, hi80, lo95, hi95 (claims per month), model."),
    "model_forecast_daily": ("MODEL", "Insurer X forecast 1 Apr - 29 Jun 2026", "day, forecast, lo80, hi80, lo95, hi95 (claims per day), model."),
    "model_capacity_scenarios": ("SIMULATED", "Insurer X, Apr-Sep 2026",
        "scenario, expected_incoming_claims, doc_verification_peak_backlog, doc_verification_peak_backlog_days, total_closing_backlog, "
        "current_staff_total, staff_required_total, additional_staff_required, est_pct_settled_within_30_days_excl_queue."),
    "model_staff_plan": ("SIMULATED", "Insurer X, Apr-Sep 2026", "month, department, incoming, staff, fte_required, gap_fte, scenario."),
}
assert set(VIEW_DOCS) == ALLOWED_OBJECTS

ORIGIN_TEXT = {"REAL": "Actual IRDAI published statistics", "SYNTHETIC": "Synthetic data for fictional Insurer X (not real insurer records)",
               "MODEL": "Model-based forecast (synthetic inputs unless stated)", "SIMULATED": "Simulated scenario estimate (not an actual outcome)"}

OUT_OF_SCOPE = [
    (r"\b(why|reason|reasons)\b.*\b(reject|repudiat|denied|deny|disallow|deduct)", "claim-level rejection or deduction reason codes (IRDAI does not collect insurer-wise reasons)"),
    (r"\bfraud", "claim-level fraud flags or investigation outcomes"),
    (r"\b(diagnos|disease|ailment|procedure|icd)", "diagnosis or procedure codes per claim"),
    (r"\b(customer|patient|policyholder)s?\b.*\b(name|age|gender|phone|address|email)", "personal policyholder details (not held, by design)"),
    (r"\bwhich hospital|hospital name|best hospital|worst hospital", "real hospital-level claims data (only fictional hospitals exist in the synthetic set)"),
    (r"\b(premium|price|pricing)\b.*\b(should|recommend|increase|reduce)", "pricing or underwriting data"),
    (r"\b(life insurance|motor|car insurance|travel insurance)", "data for lines other than health"),
    (r"\b(monthly|quarterly|weekly|daily)\b.*\b(irdai|industry|india)\b|\b(irdai|industry|india)\b.*\b(monthly|quarterly|weekly|daily)\b",
     "monthly or quarterly industry claims figures (IRDAI publishes health claims annually)"),
    (r"\b20(1[0-3]|2[7-9]|3\d)\b", "data for that period (real data covers FY 2014-15 to 2024-25; synthetic Apr 2023 to Mar 2026)"),
]


@dataclass
class Answer:
    question: str
    status: str                     # ok | unanswerable | error
    engine: str                     # gemini | rules | none
    text: str
    sql: str | None = None
    data: pd.DataFrame | None = None
    origins: list = field(default_factory=list)
    sources: list = field(default_factory=list)
    chart: dict | None = None
    notes: list = field(default_factory=list)


# ----------------------------------------------------------------------------- helpers
def schema_prompt() -> str:
    con = connect_readonly()
    lines = []
    for v, (origin, period, desc) in VIEW_DOCS.items():
        cols = [f"{r[1]} {r[2] or ''}".strip() for r in con.execute(f"PRAGMA table_info({v})").fetchall()]
        lines.append(f"- {v}  [{origin}; {period}]\n  {desc}\n  columns: {', '.join(cols)}")
    con.close()
    return "\n".join(lines)


def provenance(sql: str) -> tuple[list, list]:
    objs = objects_used(sql)
    origins = sorted({VIEW_DOCS[o][0] for o in objs})
    sources = [f"{o}: {VIEW_DOCS[o][1]} ({VIEW_DOCS[o][0]})" for o in objs]
    return origins, sources


def fmt(v) -> str:
    if isinstance(v, (int, float)) and not pd.isna(v):
        if abs(v) >= 1000:
            return f"{v:,.0f}"
        if float(v).is_integer():
            return f"{int(v)}"
        return f"{v:,.2f}"
    return str(v)


def table_summary(df: pd.DataFrame, max_rows: int = 8) -> str:
    if df is None or df.empty:
        return "The query returned no rows."
    if len(df) == 1:
        return "; ".join(f"**{c}** = {fmt(df.iloc[0][c])}" for c in df.columns)
    head = df.head(max_rows)
    rows = [", ".join(f"{c}: {fmt(r[c])}" for c in df.columns) for _, r in head.iterrows()]
    more = f" (showing {max_rows} of {len(df)} rows; full table below)" if len(df) > max_rows else ""
    return "Result" + more + ":\n- " + "\n- ".join(rows)


def chart_spec(df: pd.DataFrame) -> dict | None:
    if df is None or len(df) < 2:
        return None
    cat = [c for c in df.columns if df[c].dtype == object]
    num = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    if not cat or not num:
        return None
    x = cat[0]
    kind = "line" if re.search(r"year|month|day|date|period", x) else "bar"
    return {"x": x, "y": num[0], "kind": kind, "color": cat[1] if len(cat) > 1 and df[cat[1]].nunique() <= 8 else None}


_NUM = re.compile(r"(?<![\w.])-?\d[\d,]*\.?\d*")


def numbers_grounded(text: str, df: pd.DataFrame, question: str) -> bool:
    """Every number in the narrative must come from the result table (allowing unit scaling and rounding)."""
    vals = [float(v) for v in pd.to_numeric(df.select_dtypes("number").stack(), errors="coerce").dropna()] if df is not None else []
    allowed_text = set(_NUM.findall(question)) | set(_NUM.findall(" ".join(map(str, df.astype(str).values.ravel()))) if df is not None else set())
    for tok in _NUM.findall(text):
        clean = tok.replace(",", "")
        if tok in allowed_text or clean in allowed_text:
            continue
        try:
            x = float(clean)
        except ValueError:
            continue
        if x in range(0, 11) or 1990 <= x <= 2035:        # small counts/ordinals and years
            continue
        ok = False
        for v in vals:
            for scale in (1, 100, 1e-2, 1e5, 1e-5, 1e7, 1e-7, 1e3, 1e-3, 1e6, 1e-6):
                t = v * scale
                if t != 0 and abs(x - t) <= max(0.011 * abs(t), 0.051):
                    ok = True
                    break
            if ok:
                break
        if not ok:
            return False
    return True


def out_of_scope(q: str) -> str | None:
    for pat, missing in OUT_OF_SCOPE:
        if re.search(pat, q, re.I):
            return missing
    return None


def unanswerable(question: str, missing: str, engine: str) -> Answer:
    return Answer(question, "unanswerable", engine,
                  f"{NO_DATA_MESSAGE}\n\nTo answer it, the database would need: {missing}.",
                  notes=["No query was run, so no numbers are shown."])


# ----------------------------------------------------------------------------- deterministic rules
def _fy(q: str, default="2024-25") -> str:
    m = re.search(r"(20\d\d)\s*[-–/]\s*(\d{2,4})", q)
    if m:
        return f"{m.group(1)}-{m.group(2)[-2:]}"
    m = re.search(r"\bfy\s*'?(\d{2})\b", q, re.I)
    if m:
        y = 2000 + int(m.group(1))
        return f"{y-1}-{str(y)[-2:]}"
    return default


def _pct(q: str, default=20.0) -> float:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(%|percent)", q)
    return float(m.group(1)) if m else default


RULES = [
    (r"outstanding.*(change|trend|over the last|years)|(change|trend).*outstanding",
     lambda q: ("SELECT fiscal_year, closing_outstanding_claims, closing_outstanding_amount_cr FROM v_irdai_claims_development_annual "
                "WHERE fiscal_year >= '2020-21' ORDER BY fiscal_year", "Year-end outstanding health claims, last five financial years.")),
    (r"how many.*outstanding|outstanding.*(fy|20\d\d)|claims outstanding",
     lambda q: (f"SELECT fiscal_year, closing_outstanding_claims, closing_outstanding_amount_cr FROM v_irdai_claims_development_annual WHERE fiscal_year='{_fy(q)}'",
                "Health claims outstanding at the end of the financial year (industry).")),
    (r"(proportion|share|percentage|%).*cashless|cashless.*(proportion|share|percentage)",
     lambda q: (f"SELECT claim_type, SUM(new_claims) AS new_claims, ROUND(100.0*SUM(new_claims)/(SELECT SUM(new_claims) FROM v_irdai_channel_type "
                f"WHERE fiscal_year='{_fy(q)}' AND claim_type='Total'),1) AS share_pct FROM v_irdai_channel_type WHERE fiscal_year='{_fy(q)}' "
                "AND claim_type<>'Total' GROUP BY claim_type ORDER BY new_claims DESC", "Share of new health claims by settlement mode.")),
    (r"tpa.*(direct|compare|vs|versus)|(direct).*tpa",
     lambda q: (f"SELECT handling, new_claims, claims_paid, ROUND(100.0*paid_within_1_month/claims_paid,1) AS pct_paid_within_1_month, "
                f"ROUND(100.0*claims_repudiated/(claims_paid+claims_repudiated),1) AS repudiation_rate_pct, closing_outstanding_claims "
                f"FROM v_irdai_channel_type WHERE fiscal_year='{_fy(q)}' AND claim_type='Total'", "TPA-handled vs directly handled claims (association only).")),
    (r"(category|type).*(highest|most|largest).*outstanding|outstanding.*(amount).*(category|type)",
     lambda q: (f"SELECT claim_type, SUM(closing_outstanding_claims) AS outstanding_claims, ROUND(SUM(closing_outstanding_amount_cr),1) AS outstanding_amount_cr "
                f"FROM v_irdai_channel_type WHERE fiscal_year='{_fy(q)}' AND claim_type<>'Total' GROUP BY claim_type ORDER BY outstanding_amount_cr DESC",
                "Year-end outstanding claims by settlement mode (industry).")),
    (r"ageing|aging|how old",
     lambda q: (f"SELECT ageing_bucket, value AS outstanding_claims, ROUND(100.0*value/SUM(value) OVER (),1) AS share_pct FROM v_irdai_ageing "
                f"WHERE fiscal_year='{_fy(q)}' AND claim_state='Outstanding' AND measure='Number' AND handling='Grand Total' AND claim_type='Total' ORDER BY ageing_bucket",
                "Ageing of year-end outstanding claims (IRDAI buckets, from last requirement).")),
    (r"repudiat|reject",
     lambda q: ("SELECT fiscal_year, claims_repudiated, ROUND(100.0*claims_repudiated/(claims_paid+claims_repudiated),1) AS repudiation_rate_pct, "
                "repudiated_amount_cr FROM v_irdai_claims_development_annual ORDER BY fiscal_year", "Repudiated health claims by year (industry).")),
    (r"disallow|deduction",
     lambda q: ("SELECT fiscal_year, paid_amount_cr, disallowed_amount_cr, ROUND(100.0*disallowed_amount_cr/(paid_amount_cr+disallowed_amount_cr),1) AS disallowed_pct "
                "FROM v_irdai_claims_development_annual WHERE disallowed_amount_cr IS NOT NULL ORDER BY fiscal_year", "Disallowed (partial deduction) amounts.")),
    (r"loss ratio|icr|incurred claims",
     lambda q: (f"SELECT segment, ROUND(icr_pct,1) AS icr_pct, ROUND(net_earned_premium_cr,0) AS net_earned_premium_cr FROM v_irdai_icr "
                f"WHERE insurer='Grand Total' AND fiscal_year='{_fy(q)}' ORDER BY icr_pct DESC", "Incurred claims ratio by segment (industry).")),
    (r"state",
     lambda q: (f"SELECT state, SUM(claims_paid) AS claims_paid, ROUND(SUM(paid_amount_cr),0) AS paid_amount_cr FROM v_irdai_state_settlement "
                f"WHERE fiscal_year='{_fy(q)}' GROUP BY state ORDER BY claims_paid DESC LIMIT 10", "Top states by claims paid (excl. government schemes).")),
    (r"(average|mean|median).*(processing|turnaround|settle|tat)|processing time|turnaround",
     lambda q: ("SELECT claim_type, COUNT(*) AS settled_claims, ROUND(AVG(days_to_settlement),1) AS avg_days_to_settle "
                "FROM v_syn_claims WHERE claim_status='Settled' GROUP BY claim_type", "Average days from intimation to settlement.")),
    (r"stage|bottleneck",
     lambda q: ("SELECT stage, COUNT(*) AS events, ROUND(AVG(duration_hours)/24,2) AS avg_days, ROUND(100.0*AVG(sla_breached),1) AS sla_breach_pct "
                "FROM v_syn_stage_durations WHERE event_status<>'In progress' GROUP BY stage ORDER BY avg_days DESC", "Average time per processing stage.")),
    (r"sla|breach|deadline",
     lambda q: ("SELECT stage, sla_hours, COUNT(*) AS cases, SUM(sla_breached) AS breaches, ROUND(100.0*AVG(sla_breached),1) AS breach_pct "
                "FROM v_syn_stage_durations WHERE sla_hours IS NOT NULL GROUP BY stage, sla_hours", "SLA performance for cashless authorisations.")),
    (r"department.*(pending|workload|backlog)|(pending|workload|backlog).*department",
     lambda q: ("SELECT department, closing_backlog AS pending_items, available_staff, daily_processing_capacity FROM v_syn_capacity "
                "WHERE date=(SELECT MAX(date) FROM v_syn_capacity) ORDER BY pending_items DESC", "Pending work by department at the latest date.")),
    (r"document (request|quer)|incomplete|additional doc",
     lambda q: ("SELECT CASE WHEN doc_queries=0 THEN '0' WHEN doc_queries=1 THEN '1' ELSE '2+' END AS doc_queries, COUNT(*) AS settled_claims, "
                "ROUND(AVG(days_to_settlement),1) AS avg_days_to_settle, ROUND(100.0*AVG(days_to_settlement<=30),1) AS pct_within_30_days "
                "FROM v_syn_claims WHERE claim_status='Settled' GROUP BY 1 ORDER BY 1", "Effect of document queries on turnaround.")),
    (r"next 30 days|next month|expected (claims )?inflow|forecast",
     lambda q: ("SELECT MIN(day) AS from_day, MAX(day) AS to_day, ROUND(SUM(forecast),0) AS expected_claims, ROUND(SUM(lo80),0) AS low_80, "
                "ROUND(SUM(hi80),0) AS high_80, MIN(model) AS model FROM (SELECT * FROM model_forecast_daily ORDER BY day LIMIT 30)",
                "Expected claim intimations, next 30 days (Insurer X).")),
    (r"accura|mae|rmse|mape",
     lambda q: ("SELECT exercise, model, ROUND(MAE,1) AS MAE, ROUND(RMSE,1) AS RMSE, ROUND(MAPE_pct,1) AS MAPE_pct FROM model_forecast_metrics ORDER BY exercise, MAE",
                "Forecast accuracy on chronological hold-out.")),
    (r"additional (processing )?capacity|how many (more )?staff|staff required|resources required",
     lambda q: ("SELECT scenario, current_staff_total, staff_required_total, additional_staff_required, doc_verification_peak_backlog "
                "FROM model_capacity_scenarios", "Staff needed to keep backlog within 2 days of capacity (Apr–Sep 2026).")),
]


# more specific intents are checked first
_PRIORITY = (r"ageing|aging|how old", r"document (request|quer)|incomplete|additional doc", r"accura|mae|rmse|mape",
             r"additional (processing )?capacity|how many (more )?staff|staff required|resources required")
RULES = [r for r in RULES if r[0] in _PRIORITY] + [r for r in RULES if r[0] not in _PRIORITY]


def rules_answer(q: str) -> tuple[str, str] | None:
    for pat, fn in RULES:
        if re.search(pat, q, re.I):
            return fn(q)
    return None


def scenario_answer(q: str, inflow=None, capacity=None, query_rate=None) -> Answer | None:
    """What-if on backlog: runs the capacity model with the user's numbers."""
    import capacity_planning as cp
    if inflow is None and capacity is None and query_rate is None:
        if not re.search(r"what (happens|if)|scenario|increase|rise|drop|reduc|fall", q, re.I) or not re.search(r"backlog|capacity|inflow|claims", q, re.I):
            return None
        pct = _pct(q)
        if re.search(r"(capacity|staff).*(drop|reduc|fall|less|decrease|cut)|(drop|reduc|fall|less|decrease|cut).*(capacity|staff)", q, re.I):
            capacity = -pct
        elif re.search(r"inflow|claims|volume", q, re.I):
            inflow = -pct if re.search(r"(drop|fall|decrease|reduc)", q, re.I) else pct
        else:
            return None
    base = cp.baseline_inputs()
    sc = cp.Scenario("User scenario", inflow_change_pct=inflow or 0, capacity_change_pct=capacity or 0,
                     first_query_rate=query_rate)
    s = cp.summarise(sc, base)
    a0 = cp.summarise(cp.SCENARIOS[0], base)
    keys = ["expected_incoming_claims", "doc_verification_peak_backlog", "doc_verification_peak_backlog_days",
            "total_closing_backlog", "current_staff_total", "staff_required_total", "additional_staff_required"]
    df = pd.DataFrame({"metric": keys, "normal_conditions": [a0[k] for k in keys], "your_scenario": [s[k] for k in keys]})
    text = (f"**Simulated estimate (not an actual outcome).** With inflow {inflow or 0:+.0f}% and capacity {capacity or 0:+.0f}% "
            f"for Apr–Sep 2026, the document-verification backlog peaks at {s['doc_verification_peak_backlog']:,} items "
            f"({s['doc_verification_peak_backlog_days']} days of work), against {a0['doc_verification_peak_backlog']:,} under normal conditions. "
            f"Keeping every queue within 2 days of capacity needs {s['staff_required_total']} FTE against {s['current_staff_total']} today.")
    return Answer(q, "ok", "rules", text, sql="(capacity simulation: src/capacity_planning.py, no SQL)", data=df,
                  origins=["SIMULATED"], sources=["Capacity model on synthetic Insurer X inputs and the monthly ETS forecast"],
                  notes=["Deterministic expected values; assumptions in docs/assumptions.md (D1-D4)."])


# ----------------------------------------------------------------------------- Gemini
SYSTEM_RULES = """You translate business questions about Indian health insurance claims into ONE SQLite SELECT query.
Use ONLY these views/tables (anything else will be rejected):
{schema}

Rules:
- Return JSON only: {{"type": "sql"|"scenario"|"unanswerable", "sql": "...", "scenario": {{"inflow_change_pct": n, "capacity_change_pct": n, "first_query_rate": r}}, "missing_data": "...", "explanation": "one sentence on what the query computes"}}
- type "unanswerable" when no listed column can answer; say in missing_data which fields would be needed. Never guess.
- type "scenario" for what-if questions about backlog/capacity under changed inflow, capacity or document query rate.
- REAL (v_irdai_*) and SYNTHETIC (v_syn_*) data describe different things (industry vs fictional Insurer X): never JOIN or UNION them.
- Industry questions -> v_irdai_*. Process, stage, department, SLA, document queries -> v_syn_* (Insurer X). Forecast -> model_forecast_*.
- Fiscal years are strings like '2024-25'. "Latest" real year is '2024-25'. Amount columns ending _cr are Rs crore.
- Prefer few columns, readable aliases, ROUND() ratios to 1 decimal, ORDER BY for rankings, LIMIT 50 for lists.
"""

ANSWER_RULES = """You write a short answer (max 120 words) to a business question using ONLY the result table given.
Every number you write must be copied from the table (you may round). Do not compute new numbers, do not add outside facts.
Say what the result means for an insurance operations manager in one sentence. If the data is SYNTHETIC say it is for fictional Insurer X.
If SIMULATED or MODEL, say it is an estimate. Do not mention SQL."""


def _gemini():
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        return None
    try:
        from google import genai
        return genai.Client(api_key=key)
    except Exception:
        return None


def _gen(client, system: str, prompt: str, json_out: bool) -> str:
    from google.genai import types
    cfg = types.GenerateContentConfig(system_instruction=system, temperature=0,
                                      response_mime_type="application/json" if json_out else "text/plain")
    r = client.models.generate_content(model=os.environ.get("GEMINI_MODEL", DEFAULT_MODEL), contents=prompt, config=cfg)
    return r.text or ""


# ----------------------------------------------------------------------------- main entry
def ask(question: str, use_llm: bool = True, llm=None) -> Answer:
    """llm: optional callable(system, prompt, json_out)->str, for testing; default uses Gemini if a key is set."""
    q = question.strip()
    if not q:
        return Answer(q, "error", "none", "Please type a question.")
    miss = out_of_scope(q)
    if miss:
        return unanswerable(q, miss, "rules")

    client = None
    if use_llm and llm is None:
        client = _gemini()
        if client:
            llm = lambda s, p, j: _gen(client, s, p, j)  # noqa: E731
    notes = []
    if use_llm and llm is None:
        notes.append("No GEMINI_API_KEY set: answered with the built-in rule set (common questions only).")

    sql, expl, engine = None, None, "rules"
    if llm is not None:
        try:
            raw = llm(SYSTEM_RULES.format(schema=schema_prompt()), f"Question: {q}", True)
            plan = json.loads(re.sub(r"^```(json)?|```$", "", raw.strip(), flags=re.M))
            engine = "gemini"
            if plan.get("type") == "unanswerable":
                return unanswerable(q, plan.get("missing_data") or "fields not present in the approved tables", engine)
            if plan.get("type") == "scenario":
                sp = plan.get("scenario") or {}
                a = scenario_answer(q, sp.get("inflow_change_pct") or 0, sp.get("capacity_change_pct") or 0, sp.get("first_query_rate"))
                a.engine = engine
                return a
            sql, expl = plan.get("sql"), plan.get("explanation")
        except Exception as e:  # LLM failure -> rules, and say so
            notes.append(f"Gemini was unavailable ({type(e).__name__}); used the built-in rule set instead.")
            engine = "rules"

    if sql is None:
        a = scenario_answer(q)
        if a:
            a.notes += notes
            return a
        r = rules_answer(q)
        if not r:
            ans = unanswerable(q, "a question matching the approved tables (try a suggested question, or set GEMINI_API_KEY for free-form questions)", engine)
            ans.notes += notes
            return ans
        sql, expl = r

    con = connect_readonly(DB_PATH)
    try:
        df = run_safe(con, sql)
    except SQLValidationError as e:
        return Answer(q, "error", engine, f"The query was blocked or failed safely: {e}", sql=sql, notes=notes)
    finally:
        con.close()
    if df.empty or df.select_dtypes("number").dropna(how="all").empty:
        ans = unanswerable(q, "rows matching this question (the query returned no numeric result)", engine)
        ans.sql = sql
        return ans

    origins, sources = provenance(sql)
    text = None
    if engine == "gemini" and llm is not None:
        try:
            ctx = f"Question: {q}\nData origin: {', '.join(origins)}\nResult table (CSV):\n{df.head(30).to_csv(index=False)}"
            cand = llm(ANSWER_RULES, ctx, False).strip()
            if cand and numbers_grounded(cand, df.head(30), q):
                text = cand
            else:
                notes.append("The generated wording contained a number not found in the result, so a plain summary is shown instead.")
        except Exception:
            pass
    if text is None:
        text = (expl + "\n\n" if expl else "") + table_summary(df)
    if "SYNTHETIC" in origins:
        notes.append("Synthetic data: fictional Insurer X, generated to illustrate the method.")
    if "REAL" in origins and "SYNTHETIC" in origins:
        notes.append("Warning: real and synthetic data appear in one query; interpret separately.")
    return Answer(q, "ok", engine, text, sql=sql, data=df, origins=origins, sources=sources, chart=chart_spec(df), notes=notes)


SUGGESTED_QUESTIONS = [
    "How many health insurance claims were outstanding in FY 2024-25?",
    "How have outstanding claims changed over the last five financial years?",
    "What proportion of claims were cashless in 2024-25?",
    "How does TPA-handled claims performance compare with directly handled claims?",
    "Which claim category has the highest outstanding amount?",
    "What is the ageing of outstanding claims in 2024-25?",
    "What is the average claim processing time?",
    "Which department has the highest pending workload?",
    "How do document queries affect turnaround?",
    "What is the expected claims inflow for the next 30 days?",
    "What happens to the backlog if claims inflow increases by 20%?",
    "How much additional processing capacity would be required?",
]
