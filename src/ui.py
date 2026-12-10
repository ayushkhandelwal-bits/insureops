"""Shared presentation helpers: page header, data-origin badges, KPI tiles, consistent Plotly styling."""
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

# Categorical slots in fixed order (validated reference palette), text inks, surfaces
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK = "#1f2a44"
INK_2 = "#5b6475"
GRID = "#e6e9ef"
NAVY = "#1f3a5f"

ORIGIN_STYLE = {
    "REAL": ("#e8f0fb", "#1f4e79", "REAL · IRDAI published data"),
    "SYNTHETIC": ("#fbf1e6", "#8a4b00", "SYNTHETIC · fictional Insurer X"),
    "MODEL": ("#eef6f1", "#1d6b3a", "MODEL · forecast"),
    "SIMULATED": ("#f3eefb", "#4b2a8a", "SIMULATED · scenario estimate"),
}

CSS = f"""
<style>
.block-container {{padding-top: 2rem; max-width: 1250px;}}
h1, h2, h3 {{color: {INK}; letter-spacing: -0.01em;}}
.io-sub {{color: {INK_2}; margin-top: -0.6rem; margin-bottom: 1rem;}}
.io-badge {{display:inline-block; padding: 2px 10px; border-radius: 4px; font-size: 0.78rem; font-weight: 600;
           margin-right: 6px; border: 1px solid rgba(0,0,0,0.06);}}
.io-kpi {{border: 1px solid {GRID}; border-radius: 6px; padding: 12px 14px; background: #fff; height: 100%;}}
.io-kpi .lbl {{color: {INK_2}; font-size: 0.8rem;}}
.io-kpi .val {{color: {INK}; font-size: 1.55rem; font-weight: 650; line-height: 1.3;}}
.io-kpi .note {{color: {INK_2}; font-size: 0.75rem;}}
.io-note {{color: {INK_2}; font-size: 0.82rem;}}
.io-card {{border-left: 3px solid #257de0; background: #f8fafc; padding: 10px 14px; margin-bottom: 8px; border-radius: 3px;}}
</style>
"""


def page(title: str, subtitle: str = "", origins=()):
    st.markdown(CSS, unsafe_allow_html=True)
    st.title(title)
    if subtitle:
        st.markdown(f"<div class='io-sub'>{subtitle}</div>", unsafe_allow_html=True)
    if origins:
        badges(origins)


def badges(origins):
    html = ""
    for o in origins:
        bg, fg, text = ORIGIN_STYLE[o]
        html += f"<span class='io-badge' style='background:{bg};color:{fg}'>{text}</span>"
    st.markdown(html, unsafe_allow_html=True)


def kpi(col, label, value, note=""):
    col.markdown(f"<div class='io-kpi'><div class='lbl'>{label}</div><div class='val'>{value}</div>"
                 f"<div class='note'>{note}</div></div>", unsafe_allow_html=True)


def source(text: str):
    st.markdown(f"<div class='io-note'>Source: {text}</div>", unsafe_allow_html=True)


def style(fig: go.Figure, height: int = 360, ytitle: str | None = None, xtitle: str | None = None, legend=True) -> go.Figure:
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=40, b=10), paper_bgcolor="white", plot_bgcolor="white",
                      font=dict(color=INK, size=12), title_font=dict(size=14, color=INK), hovermode="x unified" if legend else "closest",
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, title=None) if legend else None,
                      showlegend=legend, colorway=SERIES)
    fig.update_xaxes(showgrid=False, linecolor=GRID, title=xtitle, tickfont=dict(color=INK_2))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, title=ytitle, tickfont=dict(color=INK_2), rangemode="tozero")
    fig.update_traces(selector=dict(type="scatter"), line=dict(width=2), marker=dict(size=8))
    fig.update_traces(selector=dict(type="bar"), marker_line_color="white", marker_line_width=2)
    return fig


def line(df, x, y, color=None, title="", **kw):
    f = px.line(df, x=x, y=y, color=color, markers=True, title=title, color_discrete_sequence=SERIES, **kw)
    return style(f, legend=color is not None or isinstance(y, list))


def bar(df, x, y, color=None, title="", horizontal=False, **kw):
    f = px.bar(df, x=y if horizontal else x, y=x if horizontal else y, color=color, title=title,
               orientation="h" if horizontal else "v", color_discrete_sequence=SERIES, **kw)
    return style(f, legend=color is not None)


def fmt_int(v):
    return f"{v:,.0f}"


def lakh(v):
    return f"{v/1e5:,.1f} lakh"


def crore(v_cr):
    return f"₹{v_cr:,.0f} cr"


@st.cache_data(show_spinner=False)
def q(sql: str, params=None) -> pd.DataFrame:
    from database import query
    return query(sql, params)
