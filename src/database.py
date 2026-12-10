"""Build database/insureops.db from schema.sql, processed IRDAI CSVs and synthetic CSVs,
and provide a read-only connection helper for the app and the AI assistant.

Usage: python -I src/database.py <project_root>
"""
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "database" / "insureops.db"

LOADS = {
    "irdai_claims_development": ("data/processed/irdai_t66_claims_development_ageing.csv",
                                 ["fiscal_year", "section", "line_item", "handling", "claim_type", "measure", "value", "unit", "source_edition", "data_origin"]),
    "irdai_insurer_claims_status": ("data/processed/irdai_t53_insurer_claims_status.csv",
                                    ["fiscal_year", "insurer_group", "insurer", "is_total_row", "block", "metric", "value", "unit", "scope", "data_origin"]),
    "irdai_insurer_segment_icr": ("data/processed/irdai_t62_insurer_segment_icr.csv",
                                  ["fiscal_year", "insurer_group", "insurer", "is_total_row", "segment", "segment_as_published", "metric", "value", "unit", "data_origin"]),
    "irdai_state_claim_settlement": ("data/processed/irdai_t72_state_claim_settlement.csv",
                                     ["fiscal_year", "state", "is_total_row", "business", "basis", "settlement_mode", "metric", "value", "unit", "data_origin"]),
    "syn_policy": ("data/synthetic/syn_policy.csv", None),
    "syn_hospital": ("data/synthetic/syn_hospital.csv", None),
    "syn_claim": ("data/synthetic/syn_claim.csv", None),
    "syn_claim_event": ("data/synthetic/syn_claim_event.csv", None),
    "syn_capacity_daily": ("data/synthetic/syn_capacity_daily.csv", None),
}


def build(root: Path = ROOT) -> Path:
    target = root / "database" / "insureops.db"
    with tempfile.TemporaryDirectory() as tmp:          # build locally, then copy (safer on network drives)
        tmp_db = Path(tmp) / "insureops.db"
        con = sqlite3.connect(tmp_db)
        con.executescript((root / "database" / "schema.sql").read_text(encoding="utf-8"))
        for table, (rel, cols) in LOADS.items():
            df = pd.read_csv(root / rel)
            if cols:
                df = df[cols]
            for c in df.columns:
                if df[c].dtype == bool:
                    df[c] = df[c].astype(int)
            df.to_sql(table, con, if_exists="append", index=False, chunksize=20000)
            print(f"{table}: {len(df):,} rows")
        fk = con.execute("PRAGMA foreign_key_check").fetchall()
        print(f"foreign key violations: {len(fk)}")
        con.execute("ANALYZE")
        con.commit()
        con.execute("VACUUM")
        con.close()
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(tmp_db, target)
    return target


MODEL_OUTPUTS = {
    "model_forecast_metrics": "forecast_metrics.csv",
    "model_forecast_monthly": "forecast_syn_monthly_next6.csv",
    "model_forecast_daily": "forecast_syn_daily_next90.csv",
    "model_capacity_scenarios": "capacity_scenarios.csv",
    "model_staff_plan": "capacity_monthly_staff_plan.csv",
}


def load_model_outputs(root: Path = ROOT) -> None:
    """Add forecast and scenario outputs to the database so the app and assistant can query them.
    Labelled MODEL (forecasts) or SIMULATED (scenarios); they are derived from SYNTHETIC data except the
    'REAL' rows of model_forecast_metrics."""
    target = root / "database" / "insureops.db"
    with tempfile.TemporaryDirectory() as tmp:
        tmp_db = Path(tmp) / "insureops.db"
        shutil.copy(target, tmp_db)
        con = sqlite3.connect(tmp_db)
        for table, fname in MODEL_OUTPUTS.items():
            f = root / "data" / "processed" / fname
            if not f.exists():
                continue
            df = pd.read_csv(f)
            for c in df.columns:
                if df[c].dtype == object and df[c].astype(str).str.startswith("{").any():
                    df[c] = df[c].astype(str)
            if "data_origin" not in df.columns:
                df["data_origin"] = "SIMULATED" if "scenario" in df.columns else "MODEL"
            df.to_sql(table, con, if_exists="replace", index=False)
            print(f"{table}: {len(df):,} rows")
        con.commit()
        con.close()
        shutil.copy(tmp_db, target)


def connect_readonly(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Read-only connection: the app and the AI assistant can never modify data."""
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, check_same_thread=False)
    con.execute("PRAGMA query_only = ON")
    return con


def query(sql: str, params=None, db_path: Path = DB_PATH) -> pd.DataFrame:
    with connect_readonly(db_path) as con:
        return pd.read_sql_query(sql, con, params=params)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = Path(args[0]) if args else ROOT
    if "--outputs" in sys.argv:
        load_model_outputs(root)
    else:
        print(build(root))
