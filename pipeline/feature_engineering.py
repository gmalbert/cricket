"""
Feature engineering for match-level and player-level ML models.
Consumes outputs from the Cricsheet, fixtures, odds, and weather pipelines.
"""

import logging
from pathlib import Path

import numpy as np

from pipeline.data_contracts import stable_id
from pipeline.context_features import ground_features, travel_rest_features, weather_risk_snapshot
from pipeline.frontier_models import competing_risks, hierarchical_strength, role_embedding, toss_scenarios
from utils.dew_factor import compute_dew_factor
from utils.pitch_profiles import get_pitch_features

logger = logging.getLogger(__name__)

RAW_DIR = Path(__file__).parent.parent / "cache" / "raw"

VENUE_PITCH_TYPE = {
    "Wankhede Stadium": "flat",
    "MA Chidambaram Stadium": "turning",
    "M. Chinnaswamy Stadium": "flat",
    "Eden Gardens": "balanced",
    "Arun Jaitley Stadium": "flat",
    "Narendra Modi Stadium": "flat",
    "Rajiv Gandhi Intl Cricket Stadium": "flat",
    "Sawai Mansingh Stadium": "balanced",
    "BRSABV Ekana Cricket Stadium": "balanced",
    "Himachal Pradesh Cricket Association Stadium": "seaming",
}

TEAM_HOME_VENUES = {
    "Mumbai Indians": "Wankhede Stadium",
    "Chennai Super Kings": "MA Chidambaram Stadium",
    "Royal Challengers Bengaluru": "M. Chinnaswamy Stadium",
    "Kolkata Knight Riders": "Eden Gardens",
    "Delhi Capitals": "Arun Jaitley Stadium",
    "Gujarat Titans": "Narendra Modi Stadium",
    "Sunrisers Hyderabad": "Rajiv Gandhi Intl Cricket Stadium",
    "Rajasthan Royals": "Sawai Mansingh Stadium",
    "Lucknow Super Giants": "BRSABV Ekana Cricket Stadium",
    "Punjab Kings": "Himachal Pradesh Cricket Association Stadium",
}


def build_match_features(
    fixtures: list[dict],
    team_form: dict,
    venue_stats: dict,
    weather: dict,
    odds: list[dict],
) -> list[dict]:
    """
    Combine all data sources into a match-level feature vector for each fixture.
    Returns a list of feature dicts ready for model inference.
    """
    odds_lookup = {}
    for o in odds:
        key = (o.get("team1", ""), o.get("team2", ""))
        odds_lookup[key] = o
        odds_lookup[(o.get("team2", ""), o.get("team1", ""))] = {
            **o,
            "team1": o["team2"],
            "team2": o["team1"],
            "dk_implied_prob_team1": o.get("dk_implied_prob_team2"),
            "dk_implied_prob_team2": o.get("dk_implied_prob_team1"),
        }

    feature_rows = []
    for fix in fixtures:
        t1 = fix["team1"]
        t2 = fix["team2"]
        venue = fix.get("venue", "")

        form1 = team_form.get(t1, [])
        form2 = team_form.get(t2, [])

        def avg_score(form, n=5):
            scores = [m["score"] for m in form[:n] if m.get("score")]
            return round(np.mean(scores), 1) if scores else None

        def avg_pp(form, n=10):
            pp = [m["powerplay_runs"] for m in form[:n] if m.get("powerplay_runs")]
            return round(np.mean(pp), 1) if pp else None

        def avg_death_econ(form, n=10):
            de = [m["death_economy"] for m in form[:n] if m.get("death_economy")]
            return round(np.mean(de), 2) if de else None

        vs = venue_stats.get(venue, {})
        wx = weather.get(venue, {})
        dk = odds_lookup.get((t1, t2), {})

        toss_winner = fix.get("toss_winner")
        toss_decision = fix.get("toss_decision")
        format_name = str(fix.get("format", "T20"))
        format_overs = int(fix.get("max_overs") or {"T20": 20, "ODI": 50, "Test": 90}.get(format_name, 20))
        pitch = get_pitch_features(venue)
        dew_multiplier = compute_dew_factor(fix.get("time", ""), wx.get("humidity", 0) or 0, venue)
        ground = ground_features(venue, fix.get("ground_dimensions"))
        precipitation = wx.get("precipitation_probability")
        if precipitation is None or not wx.get("observed_at"):
            weather_risk = {
                "observed_at": wx.get("observed_at"),
                "precipitation_probability": None,
                "radar_age_minutes": wx.get("radar_age_minutes"),
                "stale": True,
                "dls_available": bool(fix.get("dls_available")),
                "abstain_in_play": True,
            }
        else:
            weather_risk = weather_risk_snapshot(
                observed_at=wx["observed_at"],
                precipitation_probability=precipitation,
                radar_age_minutes=wx.get("radar_age_minutes"),
                dls_available=bool(fix.get("dls_available")),
            )
        risk_distribution = competing_risks(
            rain=float(precipitation or 0),
            abandonment=float(fix.get("abandonment_risk", 0) or 0),
            injury=float(fix.get("injury_risk", 0) or 0),
            dls=float(fix.get("dls_risk", 0) or 0),
        )

        def travel(team_prefix: str) -> dict:
            if not fix.get("scheduled_start"):
                return {"rest_hours": None, "travel_km": None, "short_rest": False, "long_haul": False}
            try:
                return travel_rest_features(
                    current_start=fix["scheduled_start"],
                    previous_end=fix.get(f"{team_prefix}_previous_end"),
                    previous_coordinates=fix.get(f"{team_prefix}_previous_coordinates"),
                    current_coordinates=fix.get("venue_coordinates"),
                )
            except (TypeError, ValueError):
                return {"rest_hours": None, "travel_km": None, "short_rest": False, "long_haul": False}

        team1_travel = travel("team1")
        team2_travel = travel("team2")
        form1_wins = [1 if m.get("result") == "W" else 0 for m in form1[:10] if m.get("result") in {"W", "L"}]
        form2_wins = [1 if m.get("result") == "W" else 0 for m in form2[:10] if m.get("result") in {"W", "L"}]
        team1_strength = hierarchical_strength(
            player_strength=None,
            team_strength=(float(np.mean(form1_wins)) - 0.5) if form1_wins else None,
            competition_strength=0.0,
            format_strength=0.0,
            sample_size=len(form1_wins),
        )
        team2_strength = hierarchical_strength(
            player_strength=None,
            team_strength=(float(np.mean(form2_wins)) - 0.5) if form2_wins else None,
            competition_strength=0.0,
            format_strength=0.0,
            sample_size=len(form2_wins),
        )

        features = {
            "match_id": fix.get("match_id", ""),
            "team1_id": stable_id("team", t1),
            "team2_id": stable_id("team", t2),
            "team1": t1,
            "team2": t2,
            "venue": venue,
            "time": fix.get("time", ""),
            "competition": fix.get("competition", "ipl_male"),
            "competition_name": fix.get("competition_name", fix.get("competition", "Indian Premier League")),
            "format": format_name,
            "format_overs": format_overs,
            "format_code": {"T20": 0, "ODI": 1, "Test": 2}.get(format_name, 3),
            "gender": fix.get("gender", "male"),
            "forecast_horizon": "post_lineup" if fix.get("lineup_confirmed") else ("post_toss" if toss_winner else "pre_toss"),
            "lineup_confirmed": bool(fix.get("lineup_confirmed")),
            "playing_xi_timestamp": fix.get("playing_xi_timestamp"),
            "squad_timestamp": fix.get("squad_timestamp"),
            "toss_winner": toss_winner,
            "toss_decision": toss_decision,
            "toss_winner_is_team1": 1 if toss_winner == t1 else (0 if toss_winner == t2 else None),
            "toss_decision_bat": 1 if toss_decision == "bat" else (0 if toss_decision else None),
            "team1_avg_score_last5": avg_score(form1),
            "team2_avg_score_last5": avg_score(form2),
            "team1_powerplay_avg": avg_pp(form1),
            "team2_powerplay_avg": avg_pp(form2),
            "team1_death_economy": avg_death_econ(form1),
            "team2_death_economy": avg_death_econ(form2),
            "venue_avg_first_innings": vs.get("avg_first_innings"),
            "venue_chase_win_rate": vs.get("chase_win_rate"),
            "pitch_type": pitch.get("type", VENUE_PITCH_TYPE.get(venue, "balanced")),
            "pitch_type_encoded": {"neutral": 0, "balanced": 0, "flat": 1, "bat_friendly": 1, "spin": 2, "pace": 3}.get(pitch.get("type"), 0),
            "pitch_degradation": pitch.get("degradation", 0.08),
            "is_home_ground_t1": 1 if TEAM_HOME_VENUES.get(t1) == venue else 0,
            "is_home_ground_t2": 1 if TEAM_HOME_VENUES.get(t2) == venue else 0,
            "temperature": wx.get("temperature"),
            "humidity": wx.get("humidity"),
            "dewpoint": wx.get("dewpoint"),
            "windspeed": wx.get("windspeed"),
            "dew_flag": wx.get("dew_flag", False),
            "dew_factor": dew_multiplier,
            "ground_dimensions": ground,
            "boundary_area_proxy": ground.get("boundary_area_proxy"),
            "ground_dimension_coverage": ground.get("coverage"),
            "weather_source_status": wx.get("source_status", "unavailable"),
            "weather_risk": weather_risk,
            "competing_risks": risk_distribution,
            "rain_dls": fix.get("rain_dls"),
            "in_play_abstain": weather_risk["abstain_in_play"],
            "team1_rest_hours": team1_travel["rest_hours"],
            "team1_travel_km": team1_travel["travel_km"],
            "team2_rest_hours": team2_travel["rest_hours"],
            "team2_travel_km": team2_travel["travel_km"],
            "venue_context": fix.get("venue_context"),
            "debutant_state": fix.get("debutant_state"),
            "coverage_tier": fix.get("coverage_tier"),
            "team1_hierarchical_strength": team1_strength,
            "team2_hierarchical_strength": team2_strength,
            "dk_implied_prob_team1": dk.get("dk_implied_prob_team1"),
            "dk_implied_prob_team2": dk.get("dk_implied_prob_team2"),
            "dk_odds_team1": dk.get("dk_odds_team1"),
            "dk_odds_team2": dk.get("dk_odds_team2"),
        }
        base_probability = 0.5 + max(min(team1_strength - team2_strength, 0.2), -0.2)
        features["toss_scenarios"] = [
            scenario.__dict__
            for scenario in toss_scenarios(
                base_probability,
                format_name=format_name,
                pitch_degradation=float(pitch.get("degradation", 0.08)),
                dew_multiplier=dew_multiplier,
            )
        ]
        feature_rows.append(features)

    logger.info("Built feature vectors for %d matches", len(feature_rows))
    return feature_rows


def build_player_features(
    fixtures: list[dict],
    player_stats: dict,
    match_features: list[dict],
) -> list[dict]:
    """
    Build player-level features for batter/bowler prop models.
    """
    batters_stats = player_stats.get("batters", {})
    bowlers_stats = player_stats.get("bowlers", {})

    from utils.data import TEAM_PLAYERS

    prop_rows = []
    for fix in fixtures:
        mf = next((m for m in match_features if m["match_id"] == fix.get("match_id")), {})

        for team in [fix["team1"], fix["team2"]]:
            team_players = TEAM_PLAYERS.get(team, {})
            for player in team_players.get("batters", []):
                stats = batters_stats.get(player, {})
                prop_rows.append(
                    {
                        "match_id": fix.get("match_id", ""),
                        "player": player,
                        "player_id": stable_id("player", player),
                        "team": team,
                        "role": "Batter",
                        "recent_avg": stats.get("recent_avg"),
                        "recent_sr": stats.get("recent_sr"),
                        "recent_scores": stats.get("recent_scores", []),
                        "venue_avg_first_innings": mf.get("venue_avg_first_innings"),
                        "dew_flag": mf.get("dew_flag"),
                        "is_home": 1 if TEAM_HOME_VENUES.get(team) == fix.get("venue") else 0,
                        "lineup_confirmed": bool(fix.get("lineup_confirmed")),
                        "forecast_horizon": "post_lineup" if fix.get("lineup_confirmed") else "pre_lineup",
                        "role_embedding": role_embedding(
                            batting_position=stats.get("batting_position", 3),
                            phase_usage=stats.get("phase_usage"),
                            bowling_type=None,
                            batting_handedness=stats.get("handedness"),
                        ),
                    }
                )
            for player in team_players.get("bowlers", []):
                stats = bowlers_stats.get(player, {})
                prop_rows.append(
                    {
                        "match_id": fix.get("match_id", ""),
                        "player": player,
                        "player_id": stable_id("player", player),
                        "team": team,
                        "role": "Bowler",
                        "recent_economy": stats.get("recent_economy"),
                        "recent_wickets_pm": stats.get("recent_wickets_per_match"),
                        "wickets_last5": stats.get("wickets_last5", []),
                        "pitch_type": mf.get("pitch_type"),
                        "dew_flag": mf.get("dew_flag"),
                        "is_home": 1 if TEAM_HOME_VENUES.get(team) == fix.get("venue") else 0,
                        "lineup_confirmed": bool(fix.get("lineup_confirmed")),
                        "forecast_horizon": "post_lineup" if fix.get("lineup_confirmed") else "pre_lineup",
                        "role_embedding": role_embedding(
                            batting_position=stats.get("batting_position"),
                            phase_usage=stats.get("phase_usage"),
                            bowling_type=stats.get("bowling_type", "unknown"),
                        ),
                    }
                )

    logger.info("Built player feature vectors for %d entries", len(prop_rows))
    return prop_rows
