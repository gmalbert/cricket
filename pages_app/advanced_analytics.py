"""Auction, death-over, venue-position, toss, and finals research."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from utils.cache import load_cache_data_only


def render() -> None:
    st.title("Advanced Cricket Intelligence")
    data = load_cache_data_only("advanced_analytics") or {}
    tabs = st.tabs(["Death Overs", "Auction Value", "Venue Positions", "Toss", "Finals"])
    keys = ("death_overs", "auction_values", "venue_batting_positions", "toss_advantage", "stadium_finals")
    for tab, key in zip(tabs, keys):
        with tab:
            frame = pd.DataFrame(data.get(key, []))
            if frame.empty:
                st.info("No verified rows are cached for this analysis.")
            else:
                st.dataframe(frame, hide_index=True, width="stretch")
    if data.get("errors"):
        with st.expander("Coverage notes"):
            for error in data["errors"]:
                st.caption(error)
