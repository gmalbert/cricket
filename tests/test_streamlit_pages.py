"""Render every new roadmap page through Streamlit's supported test runner."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


PAGES = [
    ("advanced_analytics", "Advanced Cricket Intelligence"),
    ("fantasy_lab", "Fantasy Lineup Lab"),
    ("leaderboards", "Season Leaderboards"),
    ("live_win_probability", "Live Win Probability"),
    ("matchup_explorer", "Batter vs Bowler Explorer"),
    ("model_health", "Model Health & Coverage"),
    ("model_performance", "Model Performance & Backtesting"),
    ("player_props", "Player Props Research"),
    ("todays_matches", "Today's Matches"),
    ("value_bets", "Market Release Gates"),
]


@pytest.mark.parametrize(("module", "title"), PAGES)
def test_roadmap_page_renders_without_exception(module: str, title: str):
    source = f"from pages_app import {module}\n{module}.render()"
    app = AppTest.from_string(source, default_timeout=20).run()
    assert not app.exception
    assert title in [item.value for item in app.title]


def test_navigation_entrypoint_renders_without_exception():
    app_path = Path(__file__).resolve().parents[1] / "predictions.py"
    app = AppTest.from_file(str(app_path), default_timeout=20).run()
    assert not app.exception
    assert "Today's Matches" in [item.value for item in app.title]
