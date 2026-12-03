"""Cached live chase trajectory and uncertainty view."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from pipeline.frontier_models import ball_by_ball_win_probability, chase_trajectory
from utils.cache import load_cache_data_only


def _chart(rows: list[dict]) -> go.Figure:
    frame = pd.DataFrame(rows)
    figure = go.Figure()
    figure.add_trace(go.Scatter(x=frame["over"], y=frame["upper_90"] * 100, line={"width": 0}, showlegend=False))
    figure.add_trace(go.Scatter(
        x=frame["over"], y=frame["lower_90"] * 100, fill="tonexty", line={"width": 0},
        fillcolor="rgba(14,116,144,.16)", name="90% interval",
    ))
    figure.add_trace(go.Scatter(x=frame["over"], y=frame["win_probability"] * 100, name="Batting side", line={"color": "#0e7490", "width": 3}))
    figure.update_layout(height=390, yaxis={"title": "Win probability", "range": [0, 100]}, xaxis_title="Over", margin={"l": 10, "r": 10, "t": 20, "b": 10})
    return figure


def render() -> None:
    st.title("Live Win Probability")
    st.caption("Ball-state probability with uncertainty and DLS context. Research-only; feed latency is not a betting signal.")
    cached = load_cache_data_only("live_win_probability") or {}
    if cached:
        match_id = st.selectbox("Live match", list(cached))
        rows = cached[match_id]
        if rows:
            st.plotly_chart(_chart(rows), width="stretch")
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            return
    scoreboard = load_cache_data_only("live_scoreboard") or {}
    events = scoreboard.get("events", [])
    if events:
        st.subheader("Live scoreboard")
        for event in events:
            st.markdown(f"**{event.get('name', 'Live match')}** · {event.get('status', 'unknown')}")
            st.dataframe(pd.DataFrame(event.get("teams", [])), hide_index=True, width="stretch")
    st.info("No live delivery feed is cached. Use the scenario below to inspect the live-state model.")
    a, b, c, d = st.columns(4)
    innings = a.selectbox("Innings", [1, 2])
    over = b.number_input("Over", min_value=0.0, max_value=50.0, value=10.0, step=0.1)
    score = c.number_input("Score", min_value=0, value=85)
    wickets = d.number_input("Wickets", min_value=0, max_value=10, value=3)
    target = st.number_input("Target (second innings)", min_value=0, value=171, disabled=innings == 1)
    state = {"innings": innings, "over": over, "score": score, "wickets": wickets, "target": target if innings == 2 else None, "format": "T20"}
    point = ball_by_ball_win_probability(state)
    row = chase_trajectory([state])[0]
    st.metric("Batting-side win probability", f"{point:.1%}")
    st.caption(f"90% model interval: {row['lower_90']:.1%}–{row['upper_90']:.1%}")
