"""Build roadmap analytics from the local point-in-time historical archive."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from pipeline.death_overs import classify_death_over_bowlers
from pipeline.matchup_database import build_bvb_matchup_db
from pipeline.stadium_finals import build_stadium_finals
from utils.auction_value import compute_player_auction_value
from utils.toss_analysis import compute_toss_advantage
from utils.venue_batting_position import build_batting_position_venue_matrix


def _records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    if frame.empty:
        return []
    safe = frame.copy()
    for column in safe.columns:
        if pd.api.types.is_datetime64_any_dtype(safe[column]):
            safe[column] = safe[column].astype(str)
    # astype(object) first: assigning None into a float64 column via where()
    # otherwise coerces None straight back to NaN, and the NaN then leaks into
    # the JSON artifact (browsers reject bare NaN tokens).
    return safe.astype(object).where(pd.notna(safe), None).to_dict(orient="records")


def build_leaderboards(player_stats: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    batters = []
    for player, values in player_stats.get("batters", {}).items():
        batters.append({"player": player, **values})
    bowlers = []
    for player, values in player_stats.get("bowlers", {}).items():
        bowlers.append({"player": player, **values})
    batting = pd.DataFrame(batters)
    bowling = pd.DataFrame(bowlers)
    output: dict[str, list[dict[str, Any]]] = {"orange_cap": [], "purple_cap": [], "most_sixes": [], "best_economy": []}
    if not batting.empty:
        run_col = next((name for name in ("total_runs", "runs", "career_runs") if name in batting), None)
        six_col = next((name for name in ("total_sixes", "sixes") if name in batting), None)
        if run_col:
            output["orange_cap"] = _records(batting.sort_values(run_col, ascending=False).head(20))
        if six_col:
            output["most_sixes"] = _records(batting.sort_values(six_col, ascending=False).head(20))
    if not bowling.empty:
        wickets_col = next((name for name in ("total_wickets", "wickets", "career_wickets") if name in bowling), None)
        economy_col = next((name for name in ("economy", "recent_economy", "career_economy") if name in bowling), None)
        if wickets_col:
            output["purple_cap"] = _records(bowling.sort_values(wickets_col, ascending=False).head(20))
        if economy_col:
            qualified = bowling[pd.to_numeric(bowling.get("balls", 60), errors="coerce").fillna(0) >= 60] if "balls" in bowling else bowling
            output["best_economy"] = _records(qualified.sort_values(economy_col).head(20))
    return output


def build_advanced_analytics(
    raw_path: Path, player_stats: dict[str, Any], *, format_overs: int = 20,
    match_info: pd.DataFrame | None = None,
) -> dict[str, Any]:
    output: dict[str, Any] = {
        "matchups": [], "death_overs": [], "venue_batting_positions": [],
        "toss_advantage": [], "stadium_finals": [], "auction_values": [],
        "leaderboards": build_leaderboards(player_stats), "errors": [],
    }
    # Toss and finals analyses read the match-info table (from the Cricsheet
    # JSON archive), not the ball-by-ball CSVs, which carry no toss/result
    # fields at all.
    try:
        if match_info is not None and not match_info.empty:
            output["toss_advantage"] = _records(compute_toss_advantage(match_info))
            output["stadium_finals"] = build_stadium_finals(match_info)
        else:
            output["errors"].append(
                "result analytics: skipped — the match info archive is unavailable"
            )
    except Exception as exc:
        output["errors"].append(f"result analytics: {exc}")
    if not raw_path.exists():
        output["errors"].append("Raw ball-by-ball archive is unavailable")
        return output
    try:
        balls = pd.read_parquet(raw_path)
    except Exception as exc:
        output["errors"].append(f"Could not load ball-by-ball archive: {exc}")
        return output
    builders = (
        ("matchups", lambda: build_bvb_matchup_db(balls, min_balls=1)),
        ("death_overs", lambda: classify_death_over_bowlers(balls, format_overs=format_overs)),
        ("venue_batting_positions", lambda: build_batting_position_venue_matrix(balls)),
    )
    for name, builder in builders:
        try:
            output[name] = _records(builder())
        except Exception as exc:
            output["errors"].append(f"{name}: {exc}")
    # Auction values are estimates only when the source has compatible fields.
    combined = []
    for role_key, role in (("batters", "BAT"), ("bowlers", "BOWL")):
        for player, values in player_stats.get(role_key, {}).items():
            combined.append({"player": player, "role": role, **values})
    if combined:
        try:
            output["auction_values"] = _records(compute_player_auction_value(pd.DataFrame(combined)))
        except Exception as exc:
            output["errors"].append(f"auction values: {exc}")
    output["source_matches"] = int(balls["match_id"].nunique()) if "match_id" in balls else 0
    output["source_deliveries"] = len(balls)
    return output
