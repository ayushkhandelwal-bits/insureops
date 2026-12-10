"""Validation of the SYNTHETIC tables inside insureops.db.

Appends a section to docs/data_quality_report.md (re-run data_quality.py first to reset it).
Usage: python -I src/validate_synthetic.py <project_root>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from database import connect_readonly  # noqa: E402

CHECKS = [
    ("Duplicate claim_id", "SELECT COUNT(*) - COUNT(DISTINCT claim_id) FROM syn_claim", 0),
    ("Duplicate event_id", "SELECT COUNT(*) - COUNT(DISTINCT event_id) FROM syn_claim_event", 0),
    ("Claims with unknown policy", "SELECT COUNT(*) FROM syn_claim c LEFT JOIN syn_policy p USING(policy_id) WHERE p.policy_id IS NULL", 0),
    ("Claims with unknown hospital", "SELECT COUNT(*) FROM syn_claim c LEFT JOIN syn_hospital h USING(hospital_id) WHERE h.hospital_id IS NULL", 0),
    ("Events with unknown claim", "SELECT COUNT(*) FROM syn_claim_event e LEFT JOIN syn_claim c USING(claim_id) WHERE c.claim_id IS NULL", 0),
    ("Cashless claims at non-network hospitals", "SELECT COUNT(*) FROM syn_claim c JOIN syn_hospital h USING(hospital_id) WHERE c.claim_type='Cashless' AND h.is_network=0", 0),
    ("Settled claims without settlement date or approved amount",
     "SELECT COUNT(*) FROM syn_claim WHERE claim_status='Settled' AND (settlement_date IS NULL OR approved_amount IS NULL OR approved_amount<=0)", 0),
    ("Repudiated claims with a payment", "SELECT COUNT(*) FROM syn_claim WHERE claim_status='Repudiated' AND (approved_amount<>0 OR settlement_date IS NOT NULL)", 0),
    ("Outstanding claims with a settlement date", "SELECT COUNT(*) FROM syn_claim WHERE claim_status='Outstanding' AND settlement_date IS NOT NULL", 0),
    ("Approved amount above claimed amount", "SELECT COUNT(*) FROM syn_claim WHERE approved_amount > claim_amount", 0),
    ("Claim amount above sum insured", "SELECT COUNT(*) FROM syn_claim c JOIN syn_policy p USING(policy_id) WHERE c.claim_amount > p.sum_insured", 0),
    ("Settlement before intimation", "SELECT COUNT(*) FROM syn_claim WHERE settlement_date < claim_received_date", 0),
    ("Decision after settlement", "SELECT COUNT(*) FROM syn_claim WHERE settlement_date < decision_date", 0),
    ("Event ends before it starts", "SELECT COUNT(*) FROM syn_claim_event WHERE event_end_time < event_start_time", 0),
    ("Completed events without end time", "SELECT COUNT(*) FROM syn_claim_event WHERE event_status IN ('Completed','Query raised') AND event_end_time IS NULL", 0),
    ("Settled claims missing a settlement event",
     "SELECT COUNT(*) FROM syn_claim c WHERE claim_status='Settled' AND NOT EXISTS (SELECT 1 FROM syn_claim_event e WHERE e.claim_id=c.claim_id AND e.event_name='Settlement payment' AND e.event_status='Completed')", 0),
    ("Cashless claims missing pre-authorisation event",
     "SELECT COUNT(*) FROM syn_claim c WHERE claim_type='Cashless' AND NOT EXISTS (SELECT 1 FROM syn_claim_event e WHERE e.claim_id=c.claim_id AND e.event_name='Pre-authorisation decision')", 0),
    ("doc_queries = number of 'Query raised' events",
     "SELECT COUNT(*) FROM syn_claim c WHERE doc_queries <> (SELECT COUNT(*) FROM syn_claim_event e WHERE e.claim_id=c.claim_id AND e.event_status='Query raised')", 0),
    ("Capacity identity: closing = opening + received - processed",
     "SELECT COUNT(*) FROM syn_capacity_daily WHERE closing_backlog <> opening_backlog + claims_received - claims_processed", 0),
    ("Processed above capacity", "SELECT COUNT(*) FROM syn_capacity_daily WHERE claims_processed > daily_processing_capacity", 0),
    ("Backlog continuity day to day",
     """SELECT COUNT(*) FROM syn_capacity_daily a JOIN syn_capacity_daily b
        ON b.department=a.department AND b.date = date(a.date, '+1 day') WHERE b.opening_backlog <> a.closing_backlog""", 0),
    ("Rows not labelled SYNTHETIC",
     """SELECT (SELECT COUNT(*) FROM syn_claim WHERE data_origin<>'SYNTHETIC') + (SELECT COUNT(*) FROM syn_claim_event WHERE data_origin<>'SYNTHETIC')
             + (SELECT COUNT(*) FROM syn_capacity_daily WHERE data_origin<>'SYNTHETIC')""", 0),
]

CALIBRATION = [
    ("Cashless share of claims (target ~58%, IRDAI FY25 57%)", "SELECT ROUND(100.0*AVG(claim_type='Cashless'),1) FROM syn_claim"),
    ("TPA-handled share (target 68%, IRDAI FY25)", "SELECT ROUND(100.0*AVG(handled_by='TPA'),1) FROM syn_claim"),
    ("Repudiated % of decided claims (IRDAI FY25 8.3%)", "SELECT ROUND(100.0*SUM(claim_status='Repudiated')/SUM(claim_status<>'Outstanding'),1) FROM syn_claim"),
    ("Deduction % of claimed on settled claims (IRDAI FY25 ~16%)", "SELECT ROUND(100.0*(1-SUM(approved_amount)/SUM(claim_amount)),1) FROM syn_claim WHERE claim_status='Settled'"),
    ("Average claim amount, Rs (IRDAI FY25 avg paid ~28,900)", "SELECT ROUND(AVG(claim_amount),0) FROM syn_claim"),
    ("% settled within 30 days of intimation (IRDAI FY25 87.3%)",
     "SELECT ROUND(100.0*AVG(julianday(settlement_date)-julianday(claim_received_date) <= 30),1) FROM syn_claim WHERE claim_status='Settled'"),
]


def main(root: Path):
    con = connect_readonly(root / "database" / "insureops.db")
    lines = ["", "## Synthetic data validation (SYNTHETIC - Insurer X)", "",
             "Generated by `src/validate_synthetic.py` against `database/insureops.db`.", "",
             "| Check | Violations | Result |", "|---|---|---|"]
    fails = 0
    for name, sql, expected in CHECKS:
        v = con.execute(sql).fetchone()[0]
        ok = v == expected
        fails += not ok
        lines.append(f"| {name} | {v:,} | {'PASS' if ok else 'FAIL'} |")
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {v}")
    lines += ["", "### Calibration against IRDAI FY 2024-25 (Table 66)", "",
              "Differences are expected: Insurer X is one fictional company, not the industry.", "",
              "| Measure | Synthetic value |", "|---|---|"]
    for name, sql in CALIBRATION:
        v = con.execute(sql).fetchone()[0]
        lines.append(f"| {name} | {v:,} |")
        print(f"      {name}: {v}")
    with open(root / "docs" / "data_quality_report.md", "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"{fails} failed checks")
    return fails


if __name__ == "__main__":
    sys.exit(1 if main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]) else 0)
