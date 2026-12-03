"""Sample-shrunk batter-versus-bowler matchup explorer."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from pipeline.matchup_database import get_matchup_edge
from utils.cache import load_cache_data_only


def render() -> None:
    st.title("Batter vs Bowler Explorer")
    st.caption("Historical matchup rates with visible empirical-Bayes shrinkage.")
    analytics = load_cache_data_only("advanced_analytics") or {}
    frame = pd.DataFrame(analytics.get("matchups", []))
    if frame.empty:
        st.info("No ball-by-ball matchup database is cached yet.")
        return
    left, right = st.columns(2)
    batter = left.selectbox("Batter", sorted(frame["batter"].dropna().unique()))
    bowlers = sorted(frame.loc[frame["batter"] == batter, "bowler"].dropna().unique())
    bowler = right.selectbox("Bowler", bowlers)
    edge = get_matchup_edge(batter, bowler, frame)
    a, b, c, d = st.columns(4)
    a.metric("Balls", edge.get("balls", 0))
    b.metric("Raw strike rate", edge.get("strike_rate", "N/A"))
    c.metric("Shrunk strike rate", edge.get("shrunk_strike_rate", "N/A"))
    d.metric("Dismissal rate", f"{edge.get('dismissal_rate', 0):.1%}")
    st.progress(float(edge.get("sample_weight", 0)), text=f"Sample weight: {edge.get('sample_weight', 0):.0%}")
    st.caption(f"Sample tier: {edge.get('sample_tier', 'none')}. Shrinkage prevents a few deliveries from appearing conclusive.")
