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

if not DB_PATH.exists():
    st.error("Database not found. Run `python run_pipeline.py` first (see README).")
    st.stop()

pages = [
    st.Page("pages/1_Business_Overview.py", title="Business Overview", default=True),
    st.Page("pages/2_Claims_Analytics.py", title="Claims Analytics"),
    st.Page("pages/3_Claims_Ageing.py", title="Claims Ageing"),
    st.Page("pages/4_Process_Analysis.py", title="Operational Process Analysis"),
    st.Page("pages/5_Forecasting.py", title="Forecasting & Capacity Planning"),
    st.Page("pages/6_AI_Assistant.py", title="AI Data Assistant"),
    st.Page("pages/7_Recommendations.py", title="Business Recommendations"),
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
