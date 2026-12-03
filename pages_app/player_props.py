"""Lineup-gated player distribution research."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from utils.data import get_player_props, get_todays_matches


def render() -> None:
    st.title("Player Props Research")
    st.caption("Distributional projections require confirmed playing XIs and real timestamped market lines.")
    st.warning("Player props are unavailable for betting. Zero placeholders and synthetic lines are not used.")
    matches = get_todays_matches()
    if not matches:
        st.info("No matches today.")
        return
    labels = [f"{match['team1']} vs {match['team2']}" for match in matches]
    selected = st.selectbox("Select match", labels)
    match = matches[labels.index(selected)]
    frame = pd.DataFrame(get_player_props(match))
    if frame.empty:
        st.info("No player projections are cached for this fixture.")
        return
    left, right = st.columns(2)
    roles = ["All", *sorted(frame["role"].dropna().unique())]
    role = left.selectbox("Role", roles)
    if role != "All":
        frame = frame[frame["role"] == role]
    lineup = right.selectbox("Lineup", ["All", "Confirmed", "Unconfirmed"])
    if lineup != "All" and "lineup_confirmed" in frame:
        frame = frame[frame["lineup_confirmed"] == (lineup == "Confirmed")]
    columns = [
        name
        for name in (
            "player", "team", "role", "market", "projection", "dk_line", "lineup_confirmed",
            "market_status", "abstention_reason",
        )
        if name in frame
    ]
    st.dataframe(frame[columns], hide_index=True, width="stretch")
