"""InsureOps - Insurance Claims Intelligence & Operational Decision Support.

Run:  streamlit run app.py
"""
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from config import APP_NAME, APP_SUBTITLE, DB_PATH  # noqa: E402

st.set_page_config(page_title=APP_NAME, page_icon="📊", layout="wide")

BUILDING = DB_PATH.with_name("build_in_progress")  # left behind if a build was cut off


@st.cache_resource(show_spinner=False)
def _build_database():
    """First start on a fresh server (e.g. Streamlit Community Cloud): build the database once.

    The database is too large for GitHub, so it is rebuilt from the committed raw data with a fixed seed.
    cache_resource makes every visitor share this one build instead of starting their own.
    """
    import subprocess
    BUILDING.touch()
    r = subprocess.run([sys.executable, str(ROOT / "run_pipeline.py")], cwd=ROOT, capture_output=True, text=True)
    if r.returncode == 0:
        BUILDING.unlink(missing_ok=True)
    return r.returncode, (r.stdout + r.stderr)[-3000:]


if not DB_PATH.exists() or BUILDING.exists():
    with st.spinner("First start: building the database from the raw data. This takes about 2 minutes, once."):
        code, log = _build_database()
    if code != 0 or BUILDING.exists():
        _build_database.clear()
        st.error("Database build failed. Reload the page to retry, or run `python run_pipeline.py` locally (see README).")
        st.code(log)
        st.stop()

pages = [
    st.Page("views/1_Business_Overview.py", title="Business Overview", default=True),
    st.Page("views/2_Claims_Analytics.py", title="Claims Analytics"),
    st.Page("views/3_Claims_Ageing.py", title="Claims Ageing"),
    st.Page("views/4_Process_Analysis.py", title="Operational Process Analysis"),
    st.Page("views/5_Forecasting.py", title="Forecasting & Capacity Planning"),
    st.Page("views/6_AI_Assistant.py", title="AI Data Assistant"),
    st.Page("views/7_Recommendations.py", title="Business Recommendations"),
]
with st.sidebar:
    st.markdown(f"### {APP_NAME}\n<span style='color:#5b6475;font-size:0.85rem'>{APP_SUBTITLE}</span>", unsafe_allow_html=True)
nav = st.navigation(pages)
with st.sidebar:
    st.markdown("---")
    st.markdown(
        "<div style='font-size:0.78rem;color:#5b6475'>"
        "<b>REAL</b>: IRDAI Handbook statistics (annual, industry).<br>"
        "<b>SYNTHETIC</b>: fictional Insurer X, generated for process & capacity analysis.<br>"
        "The two are never joined.</div>", unsafe_allow_html=True)
nav.run()
