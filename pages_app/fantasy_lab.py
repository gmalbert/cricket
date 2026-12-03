"""Fantasy lineup and captain optimizer UI."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from utils.cache import load_cache_data_only
from utils.captain_selector import select_optimal_captain
from utils.fantasy_optimizer import optimize_dream11_lineup


def render() -> None:
    st.title("Fantasy Lineup Lab")
    st.caption("Optimize an 11-player lineup only when real salary/credit and confirmed-XI data are present.")
    players = pd.DataFrame(load_cache_data_only("fantasy_players") or [])
    if players.empty:
        st.warning("Fantasy salaries/credits are not currently ingested. The optimizer abstains rather than fabricate them.")
        st.code("Required fields: player, role, credits, proj_pts, team, lineup_confirmed")
        return
    if "lineup_confirmed" in players and not bool(players["lineup_confirmed"].all()):
        st.warning("At least one playing XI is unconfirmed; lineup publication is blocked.")
        return
    try:
        lineup = optimize_dream11_lineup(players)
    except ValueError as exc:
        st.error(str(exc))
        return
    st.dataframe(lineup, hide_index=True, width="stretch")
    captain_rows = select_optimal_captain(lineup, n_lineups=5)
    st.subheader("Captain / vice-captain pairs")
    st.dataframe(pd.DataFrame(captain_rows), hide_index=True, width="stretch")
