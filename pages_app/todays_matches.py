"""Format-aware match cards with explicit research-market status."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils.browser_time import browser_time, format_eastern_timestamp
from utils.cache import APP_ENV, get_cache_metadata, is_mock_data, load_cache_data_only
from utils.data import get_competition_options, get_todays_matches


def render() -> None:
    st.title("Today's Matches")
    st.caption("Format-aware research forecasts, scenario ranges, and captured market context")
    st.warning("Match-winner betting is disabled. Probabilities are research outputs, not betting recommendations.")
    metadata = get_cache_metadata("todays_matches")
    simulated = is_mock_data("todays_matches")
    if simulated and APP_ENV == "development":
        st.warning("Simulated development data is being shown.")
    elif metadata:
        st.caption(
            f"Updated {format_eastern_timestamp(metadata.get('generated_at'))} · "
            f"run {str(metadata.get('source_run_id', 'N/A'))[:8]}"
        )

    matches = get_todays_matches()
    if matches is None:
        st.info("No match data is available. Run the pipeline to generate forecasts.")
        return
    competition_names = ["All competitions", *[item["name"] for item in get_competition_options()]]
    selected = st.selectbox("Competition", competition_names)
    if selected != "All competitions":
        matches = [match for match in matches if match.get("competition_name") == selected]
    if not matches:
        st.info(f"No fixtures are scheduled for {selected}.")
        return

    hubs = (load_cache_data_only("match_hubs") or {}).get("matches", {})
    previews = load_cache_data_only("match_previews") or {}
    for index, match in enumerate(matches):
        format_name = match.get("format", "T20")
        horizon = match.get("forecast_horizon", "pre_toss").replace("_", " ")
        title = f"[{match.get('competition_name', 'Cricket')}] {match['team1']} vs {match['team2']} · {format_name} · {horizon}"
        with st.expander(title, expanded=index == 0):
            st.markdown(browser_time(match.get("time"), "Scheduled"), unsafe_allow_html=True)
            left, right = st.columns([1.6, 1])
            with left:
                figure = go.Figure(go.Bar(
                    x=[match["team1"], match["team2"]],
                    y=[match["team1_win_prob"] * 100, match["team2_win_prob"] * 100],
                    marker_color=["#0e7490", "#64748b"],
                    text=[f"{match['team1_win_prob']:.1%}", f"{match['team2_win_prob']:.1%}"],
                    textposition="auto",
                ))
                figure.update_layout(height=250, yaxis={"title": "Win probability", "range": [0, 100]}, margin={"l": 10, "r": 10, "t": 10, "b": 10})
                st.plotly_chart(figure, width="stretch", key=f"match-prob-{match.get('match_id', index)}")
                market = pd.DataFrame([
                    {
                        "Team": match[team_key], "Model": match[probability_key],
                        "Captured implied": match.get(market_key), "Status": "Disabled",
                    }
                    for team_key, probability_key, market_key in (
                        ("team1", "team1_win_prob", "dk_implied_prob_team1"),
                        ("team2", "team2_win_prob", "dk_implied_prob_team2"),
                    )
                ])
                st.dataframe(
                    market,
                    hide_index=True,
                    width="stretch",
                    column_config={"Model": st.column_config.NumberColumn(format="percent"), "Captured implied": st.column_config.NumberColumn(format="percent")},
                )
                if match.get("draftkings_available"):
                    st.caption("Captured prices are retained for calibration and CLV research only.")
                else:
                    st.info("No timestamped head-to-head price is cached for this fixture.")
            with right:
                st.metric("Projected first innings", match.get("predicted_first_innings") or "N/A")
                st.metric("Projected match total", match.get("predicted_total") or "N/A")
                st.caption("Totals status: research-only")
                st.metric("Pitch", str(match.get("pitch_type", "neutral")).replace("_", " ").title())
                st.metric("Dew factor", f"{float(match.get('dew_factor', 1.0)):.3f}×")
                if match.get("temperature") is not None:
                    st.metric("Temperature", f"{match.get('temperature')}°C")
                if match.get("humidity") is not None:
                    st.metric("Humidity", f"{match.get('humidity')}%")

            scenarios = match.get("toss_scenarios", [])
            if scenarios and not match.get("toss_winner"):
                st.subheader("Pre-toss scenarios")
                st.dataframe(pd.DataFrame(scenarios), hide_index=True, width="stretch")
            elif match.get("toss_winner"):
                st.info(f"{match['toss_winner']} won the toss and chose to {match.get('toss_decision', 'decide')}.")
            if not match.get("lineup_confirmed"):
                st.info("Playing XI is unconfirmed; player forecasts follow the abstention path.")

            hub = hubs.get(str(match.get("match_id", "")), {})
            rivalries = pd.DataFrame(hub.get("key_rivalries", []))
            if not rivalries.empty:
                st.subheader("Historical batter-bowler evidence")
                columns = [name for name in ("batter", "bowler", "legal_balls", "strike_rate", "dismissals", "sample_tier") if name in rivalries]
                st.dataframe(rivalries[columns], hide_index=True, width="stretch")
            preview = previews.get(str(match.get("match_id", "")))
            if preview:
                st.subheader("Automated preview")
                st.write(preview.get("text", ""))
                st.caption(f"Provider: {preview.get('provider', 'deterministic')}")
