"""SQL safety layer for the AI Data Assistant.

Defence in depth:
 1. Text checks: one statement, SELECT/WITH only, no write/DDL/PRAGMA/ATTACH keywords.
 2. Allow-list: only approved views/tables may be read (enforced by SQLite's authorizer, which sees
    the real objects touched, so tricks such as sub-queries or aliases cannot bypass it).
 3. Read-only connection (mode=ro, query_only) from database.connect_readonly.
 4. Row limit (outer LIMIT) and a time limit (progress handler).
"""
import re
import sqlite3
import time

import pandas as pd

ALLOWED_OBJECTS = {
    # REAL
    "v_irdai_claims_development_annual", "v_irdai_ageing", "v_irdai_channel_type", "v_irdai_sahi_claims_status",
    "v_irdai_icr", "v_irdai_state_settlement",
    # SYNTHETIC
    "v_syn_claims", "v_syn_stage_durations", "v_syn_daily_inflow", "v_syn_monthly_inflow", "v_syn_capacity", "v_syn_open_claims",
    # MODEL / SIMULATED outputs
    "model_forecast_metrics", "model_forecast_monthly", "model_forecast_daily", "model_capacity_scenarios", "model_staff_plan",
}
# base tables that the allowed views read internally (permitted only when reached through an allowed view)
_BASE_FOR_VIEWS = {"irdai_claims_development", "irdai_insurer_claims_status", "irdai_insurer_segment_icr", "irdai_state_claim_settlement",
                   "syn_claim", "syn_policy", "syn_hospital", "syn_claim_event", "syn_capacity_daily"}
# columns never exposed even inside allowed objects (none are personal in this project, but the hook exists)
BLOCKED_COLUMNS: set[str] = {"customer_id"}

FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|create|replace|attach|detach|pragma|vacuum|reindex|trigger|"
                       r"grant|revoke|truncate|load_extension|writefile|readfile)\b", re.I)
MAX_ROWS = 1000
MAX_SECONDS = 5.0


class SQLValidationError(ValueError):
    pass


def _strip_comments(sql: str) -> str:
    sql = re.sub(r"--[^\n]*", " ", sql)
    return re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)


def static_check(sql: str) -> str:
    if not sql or not sql.strip():
        raise SQLValidationError("Empty query.")
    s = _strip_comments(sql).strip().rstrip(";").strip()
    if ";" in s:
        raise SQLValidationError("Only one SQL statement is allowed.")
    if not re.match(r"^(select|with)\b", s, re.I):
        raise SQLValidationError("Only SELECT queries are allowed.")
    # look for forbidden keywords outside string literals
    bare = re.sub(r"'(?:[^']|'')*'", "''", s)
    m = FORBIDDEN.search(bare)
    if m:
        raise SQLValidationError(f"Keyword not allowed: {m.group(0).upper()}.")
    for col in BLOCKED_COLUMNS:
        if re.search(rf"\b{col}\b", bare, re.I):
            raise SQLValidationError(f"Column not allowed: {col}.")
    return s


def _authorizer(action, arg1, arg2, dbname, source):
    """SQLite calls this for every object a statement touches. `source` is the view a read happens inside."""
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ:
        table, column = arg1 or "", (arg2 or "").lower()
        if source is None and column in BLOCKED_COLUMNS:
            return sqlite3.SQLITE_DENY
        if table in ALLOWED_OBJECTS:
            return sqlite3.SQLITE_OK
        if table in _BASE_FOR_VIEWS and source in ALLOWED_OBJECTS:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION:
        blocked = {"load_extension", "readfile", "writefile", "edit", "fts3_tokenizer", "randomblob", "zeroblob"}
        return sqlite3.SQLITE_DENY if (arg2 or "").lower() in blocked else sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def run_safe(con: sqlite3.Connection, sql: str, max_rows: int = MAX_ROWS, max_seconds: float = MAX_SECONDS) -> pd.DataFrame:
    """Validate and run a query. Raises SQLValidationError on any policy violation."""
    s = static_check(sql)
    wrapped = f"SELECT * FROM ({s}) LIMIT {int(max_rows)}"
    deadline = time.monotonic() + max_seconds
    con.set_authorizer(_authorizer)
    con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10000)
    try:
        return pd.read_sql_query(wrapped, con)
    except (sqlite3.DatabaseError, pd.errors.DatabaseError) as e:
        msg = str(e)
        if "not authorized" in msg or "prohibited" in msg:
            raise SQLValidationError("The query touches a table or function that the assistant is not allowed to use.") from e
        if "interrupted" in msg:
            raise SQLValidationError(f"Query exceeded the {max_seconds:.0f}-second limit.") from e
        raise SQLValidationError(f"SQL error: {msg}") from e
    finally:
        con.set_authorizer(None)
        con.set_progress_handler(None, 0)


def objects_used(sql: str) -> list[str]:
    """Allowed objects referenced in the query text (for provenance)."""
    return sorted({o for o in ALLOWED_OBJECTS if re.search(rf"\b{o}\b", sql, re.I)})
