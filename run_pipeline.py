"""Rebuild everything from the raw IRDAI extracts:
ingest -> quality checks -> synthetic generation -> SQLite -> synthetic validation -> analytics outputs.

Usage: python run_pipeline.py            (from the insureops folder)
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    ("Ingest IRDAI tables", ["src/data_ingestion.py"]),
    ("IRDAI data quality checks", ["src/data_quality.py"]),
    ("Generate synthetic operations (Insurer X)", ["src/synthetic_generator.py", str(ROOT), "42"]),
    ("Build SQLite database", ["src/database.py"]),
    ("Validate synthetic data", ["src/validate_synthetic.py"]),
    ("Forecast evaluation", ["src/forecasting.py"]),
    ("Capacity scenarios", ["src/capacity_planning.py"]),
    ("Load model outputs into database", ["src/database.py", str(ROOT), "--outputs"]),
]

for name, args in STEPS:
    script = ROOT / args[0]
    if not script.exists():
        print(f"-- skip {name} ({args[0]} not found)")
        continue
    print(f"== {name}")
    cmd = [sys.executable, str(script)] + (args[1:] if len(args) > 1 else [str(ROOT)])
    subprocess.run(cmd, check=True, cwd=ROOT)
print("Pipeline complete.")
