"""Season leaderboards from cached verified player aggregates."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from utils.cache import load_cache_data_only


def render() -> None:
    st.title("Season Leaderboards")
    data = load_cache_data_only("leaderboards") or {}
    tabs = st.tabs(["Orange Cap", "Purple Cap", "Most Sixes", "Best Economy"])
    for tab, key in zip(tabs, ("orange_cap", "purple_cap", "most_sixes", "best_economy")):
        with tab:
            frame = pd.DataFrame(data.get(key, []))
            if frame.empty:
                st.info("No verified leaderboard rows are cached for this category.")
            else:
                st.dataframe(frame, hide_index=True, width="stretch")
