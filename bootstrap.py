"""Put the project root and src/ on sys.path.

Each page imports this first, so a page opened directly (before the home page has run) can still find its modules.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for _p in (ROOT / "src", ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
