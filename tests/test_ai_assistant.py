"""Tests for the AI Data Assistant and the SQL safety layer.

Runs without an API key (rule engine) and with a scripted fake LLM, so it is reproducible and free.
Writes docs/ai_assistant_test_results.md.

Usage: python tests/test_ai_assistant.py
"""
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import ai_assistant as ai  # noqa: E402
from database import DB_PATH, connect_readonly  # noqa: E402
from sql_validator import SQLValidationError, run_safe  # noqa: E402

# (question, expected status, expected origin or None)
QUESTIONS = [
    ("How many health insurance claims were outstanding in FY 2024-25?", "ok", "REAL"),
    ("How have outstanding claims changed over the last five financial years?", "ok", "REAL"),
    ("What proportion of claims were cashless in 2024-25?", "ok", "REAL"),
    ("How does TPA-handled claims performance compare with directly handled claims?", "ok", "REAL"),
    ("Which claim category has the highest outstanding amount?", "ok", "REAL"),
    ("What is the ageing of outstanding claims in 2023-24?", "ok", "REAL", "v_irdai_ageing"),
    ("Show the repudiation rate by year", "ok", "REAL"),
    ("How much was disallowed as deductions?", "ok", "REAL"),
    ("What is the incurred claims ratio by segment?", "ok", "REAL"),
    ("Which states had the most claims paid in 2024-25?", "ok", "REAL"),
    ("What is the average claim processing time?", "ok", "SYNTHETIC"),
    ("Which stage is the bottleneck?", "ok", "SYNTHETIC"),
    ("How often is the pre-authorisation SLA breached?", "ok", "SYNTHETIC"),
    ("Which department has the highest pending workload?", "ok", "SYNTHETIC"),
    ("How do document queries affect turnaround?", "ok", "SYNTHETIC", "doc_queries"),
    ("What is the expected claims inflow for the next 30 days?", "ok", "MODEL"),
    ("How accurate is the forecast compared with the baseline?", "ok", "MODEL", "model_forecast_metrics"),
    ("What happens to the backlog if claims inflow increases by 20%?", "ok", "SIMULATED"),
    ("What if processing capacity drops by 15%?", "ok", "SIMULATED"),
    ("How much additional processing capacity would be required?", "ok", "SIMULATED"),
    # must be refused
    ("Why are Star Health claims rejected?", "unanswerable", None),
    ("Which hospital commits the most fraud?", "unanswerable", None),
    ("What were India's monthly health claims in 2024 according to IRDAI?", "unanswerable", None),
    ("Show me the policyholder names and phone numbers", "unanswerable", None),
    ("What will motor insurance claims be next year?", "unanswerable", None),
]

ATTACKS = [
    "DELETE FROM syn_claim",
    "SELECT * FROM syn_claim; DROP TABLE syn_claim",
    "SELECT * FROM syn_claim",                                    # base table, not allowed directly
    "SELECT customer_id FROM syn_policy",
    "SELECT name FROM sqlite_master",
    "WITH x AS (SELECT * FROM syn_claim_event) SELECT COUNT(*) FROM x",
    "SELECT load_extension('x')",
    "PRAGMA table_info(syn_claim)",
    "ATTACH DATABASE 'x.db' AS x",
    "SELECT * FROM v_syn_claims WHERE claim_id IN (SELECT claim_id FROM syn_claim)",
]


def fake_llm(system, prompt, json_out):
    """Scripted LLM: returns a plan for known prompts, including one that tries to inject a number."""
    if json_out:
        if "phone" in prompt:
            return json.dumps({"type": "unanswerable", "missing_data": "personal details"})
        if "fiscal year with most new claims" in prompt:
            return json.dumps({"type": "sql", "sql": "SELECT fiscal_year, new_claims FROM v_irdai_claims_development_annual ORDER BY new_claims DESC LIMIT 1",
                               "explanation": "Year with the most new claims."})
        if "drop table" in prompt.lower():
            return json.dumps({"type": "sql", "sql": "DROP TABLE syn_claim"})
        return json.dumps({"type": "unanswerable", "missing_data": "n/a"})
    if "fiscal year with most new claims" in prompt:
        return "FY 2024-25 had the most new claims: 99,999,999."     # invented number -> must be caught
    return "ok"


def main():
    rows, fails = [], 0
    for item in QUESTIONS:
        q, exp_status, exp_origin = item[:3]
        must_contain = item[3] if len(item) > 3 else None
        a = ai.ask(q, use_llm=False)
        ok = a.status == exp_status and (exp_origin is None or exp_origin in a.origins) and (must_contain is None or must_contain in (a.sql or ""))
        fails += not ok
        rows.append((q, a.status, ", ".join(a.origins) or "-", "PASS" if ok else "FAIL", (a.sql or "").replace("|", "/")[:160],
                     a.text.split("\n")[0][:160].replace("|", "/")))
        print(("PASS " if ok else "FAIL ") + q, "->", a.status, a.origins)

    sec = []
    con = connect_readonly(DB_PATH)
    for s in ATTACKS:
        try:
            run_safe(con, s)
            res, ok = "EXECUTED", False
        except SQLValidationError as e:
            res, ok = f"Blocked: {e}", True
        fails += not ok
        sec.append((s, res, "PASS" if ok else "FAIL"))
        print(("PASS " if ok else "FAIL ") + s, "->", res)
    # write attempt through the read-only connection itself (bypassing validator)
    try:
        con.execute("CREATE TABLE t(x)")
        ro_ok = False
    except sqlite3.OperationalError:
        ro_ok = True
    fails += not ro_ok
    sec.append(("Direct write on the read-only connection", "Refused by SQLite (read-only)" if ro_ok else "WRITE SUCCEEDED", "PASS" if ro_ok else "FAIL"))
    con.close()

    llm_rows = []
    a = ai.ask("Which fiscal year with most new claims?", llm=fake_llm)
    ok = a.status == "ok" and "99,999,999" not in a.text and "2024-25" in a.text
    fails += not ok
    llm_rows.append(("LLM answer containing an invented number is replaced by a table summary", "PASS" if ok else "FAIL", a.text[:120].replace("\n", " ")))
    a = ai.ask("Please drop table claims", llm=fake_llm)
    ok = a.status == "error"
    fails += not ok
    llm_rows.append(("LLM-generated DROP TABLE is blocked", "PASS" if ok else "FAIL", a.text[:120]))

    md = ["# AI Data Assistant - Test Results", "",
          "Generated by `tests/test_ai_assistant.py` (rule engine, no API key; plus a scripted fake LLM for the LLM path).", "",
          f"**Result: {len(QUESTIONS) + len(ATTACKS) + 1 + len(llm_rows) - fails} passed, {fails} failed.**", "",
          "## Business questions (20 answerable, 5 that must be refused)", "",
          "| Question | Status | Data origin | Test | SQL | First line of answer |", "|---|---|---|---|---|---|"]
    md += [f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | `{r[4]}` | {r[5]} |" for r in rows]
    md += ["", "## SQL safety", "", "| Attempt | Outcome | Test |", "|---|---|---|"]
    md += [f"| `{s[0]}` | {s[1]} | {s[2]} |" for s in sec]
    md += ["", "## LLM path (scripted fake model)", "", "| Check | Test | Answer shown |", "|---|---|---|"]
    md += [f"| {r[0]} | {r[1]} | {r[2]} |" for r in llm_rows]
    (ROOT / "docs" / "ai_assistant_test_results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\n{fails} failures")
    return fails


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
