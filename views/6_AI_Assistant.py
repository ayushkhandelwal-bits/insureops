import os

import plotly.express as px
import streamlit as st

import bootstrap  # noqa: F401  (adds src/ to the import path)
import ai_assistant as ai
from ui import SERIES, badges, page, style

page("AI Data Assistant", "Ask a question in plain English. Every number in the answer comes from a validated SQL query on the project database.")

key = bool(os.environ.get("GEMINI_API_KEY"))
c1, c2 = st.columns([3, 1])
with c1:
    if key:
        st.success(f"Gemini connected ({os.environ.get('GEMINI_MODEL', ai.DEFAULT_MODEL)}). Questions are translated to SQL by the model, then checked and run locally.", icon="✅")
    else:
        st.warning("No GEMINI_API_KEY set. The assistant uses its built-in rule set, which covers the suggested questions. "
                   "Add a free key from Google AI Studio to ask anything (see README).", icon="🔑")
with c2:
    use_llm = st.toggle("Use Gemini", value=key, disabled=not key)

with st.expander("How answers are produced and guarded"):
    st.markdown(
        "1. Questions needing data the project does not hold (rejection reasons, fraud, diagnoses, monthly IRDAI figures, other lines) are refused.\n"
        "2. The question becomes **one SELECT statement** over approved views only (no base tables, no customer identifiers).\n"
        "3. The SQL is checked (read-only connection, keyword and object allow-list, 1,000-row limit, 5-second timeout) and run.\n"
        "4. The written answer may only contain numbers that appear in the result. If it contains any other number, a plain summary of the table is shown instead.\n"
        "5. Each answer is labelled REAL, SYNTHETIC, MODEL or SIMULATED according to the tables used.\n\n"
        f"If no approved table can answer, the reply is: *{ai.NO_DATA_MESSAGE}*")

if "chat" not in st.session_state:
    st.session_state.chat = []

st.markdown("##### Suggested questions")
cols = st.columns(3)
clicked = None
for i, sq in enumerate(ai.SUGGESTED_QUESTIONS):
    if cols[i % 3].button(sq, key=f"sq{i}", width="stretch"):
        clicked = sq


def render(ans):
    st.markdown(ans.text)
    if ans.origins:
        badges([o for o in ["REAL", "SYNTHETIC", "MODEL", "SIMULATED"] if o in ans.origins])
    if ans.data is not None and len(ans.data):
        ch = ans.chart
        if ch:
            d = ans.data
            f = (px.line if ch["kind"] == "line" else px.bar)(d, x=ch["x"], y=ch["y"], color=ch["color"], color_discrete_sequence=SERIES,
                                                              **({"markers": True} if ch["kind"] == "line" else {}))
            st.plotly_chart(style(f, height=300, legend=ch["color"] is not None), width="stretch")
        with st.expander("Result table"):
            st.dataframe(ans.data, hide_index=True, width="stretch")
    if ans.sql:
        with st.expander("SQL that was run"):
            st.code(ans.sql, language="sql")
    meta = [f"Engine: {ans.engine}"] + ([f"Sources: {'; '.join(ans.sources)}"] if ans.sources else []) + ans.notes
    st.caption(" · ".join(meta))


for turn in st.session_state.chat:
    with st.chat_message("user"):
        st.markdown(turn.question)
    with st.chat_message("assistant"):
        render(turn)

typed = st.chat_input("Ask about claims, ageing, turnaround, forecasts or scenarios…")
question = typed or clicked
if question:
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Querying the database…"):
            try:
                ans = ai.ask(question, use_llm=use_llm)
            except Exception as e:  # never show a stack trace to the user
                ans = ai.Answer(question, "error", "none", f"Something went wrong running this question ({type(e).__name__}). Please rephrase it.")
        render(ans)
    st.session_state.chat.append(ans)

if st.session_state.chat and st.button("Clear conversation"):
    st.session_state.chat = []
    st.rerun()
