"""Central settings. Secrets come only from environment variables (or a local .env you never commit)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Load KEY=VALUE lines from a local .env file (if present) without overriding real environment variables.
_env = ROOT / ".env"
if _env.exists():
    for _line in _env.read_text().splitlines():
        if "=" in _line and not _line.lstrip().startswith("#"):
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))
DB_PATH = ROOT / "database" / "insureops.db"
PROCESSED = ROOT / "data" / "processed"

# Optional: free Google AI Studio key for the AI Data Assistant. Without it, the rule engine is used.
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3-flash-preview")

APP_NAME = "InsureOps"
APP_SUBTITLE = "Insurance Claims Intelligence & Operational Decision Support"
SYNTHETIC_CUTOFF = "31 Mar 2026"
