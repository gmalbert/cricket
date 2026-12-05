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
    """Leaderboards from the merged multi-competition player pool.

    Retained as the fallback when the IPL ball-by-ball archive is unavailable;
    the production leaderboards are IPL-scoped (see build_ipl_leaderboards).
    """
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


# Dismissal types that are not credited to the bowler.
_NON_BOWLER_DISMISSALS = {
    "run out", "retired hurt", "retired out", "obstructing the field",
    "handled the ball", "hit the ball twice", "timed out",
}


def build_ipl_leaderboards(balls: pd.DataFrame) -> dict[str, list[dict[str, Any]]]:
    """All-time IPL leaderboards computed from the ball-by-ball archive.

    The page's Orange/Purple Cap branding is IPL-specific, so the pool must be
    the IPL archive itself rather than the merged multi-competition player
    stats (which put Test careers on top of an IPL leaderboard). Wickets count
    only bowler-credited dismissals — run-outs and retirements are excluded.
    """
    output: dict[str, list[dict[str, Any]]] = {
        "orange_cap": [], "purple_cap": [], "most_sixes": [], "best_economy": [],
    }
    required = {"match_id", "striker", "bowler", "runs_off_bat"}
    if balls.empty or not required.issubset(balls.columns):
        return output

    bat = (
        balls.groupby(["match_id", "striker"])
        .agg(
            runs=("runs_off_bat", "sum"),
            sixes=("runs_off_bat", lambda values: int((values == 6).sum())),
            fours=("runs_off_bat", lambda values: int((values == 4).sum())),
        )
        .reset_index()
        .rename(columns={"striker": "player"})
    )
    career_bat = (
        bat.groupby("player")
        .agg(
            total_runs=("runs", "sum"),
            total_sixes=("sixes", "sum"),
            total_fours=("fours", "sum"),
            matches=("match_id", "nunique"),
        )
        .reset_index()
    )
    output["orange_cap"] = _records(career_bat.sort_values("total_runs", ascending=False).head(20))
    output["most_sixes"] = _records(career_bat.sort_values("total_sixes", ascending=False).head(20))

    work = balls.copy()
    if "wicket_type" in work:
        credit = work["wicket_type"].notna() & ~work["wicket_type"].astype(str).str.lower().isin(_NON_BOWLER_DISMISSALS)
    else:
        credit = pd.Series(False, index=work.index)
    work["_credit"] = credit
    bowl = (
        work.groupby(["match_id", "bowler"])
        .agg(
            runs=("runs_off_bat", "sum"),
            deliveries=("runs_off_bat", "count"),
            wickets=("_credit", "sum"),
        )
        .reset_index()
    )
    career_bowl = (
        bowl.groupby("bowler")
        .agg(
            total_wickets=("wickets", "sum"),
            balls=("deliveries", "sum"),
            runs=("runs", "sum"),
            matches=("match_id", "nunique"),
        )
        .reset_index()
        .rename(columns={"bowler": "player"})
    )
    career_bowl["economy"] = (career_bowl["runs"] / (career_bowl["balls"] / 6)).round(2)
    qualified = career_bowl[career_bowl["balls"] >= 60]
    output["purple_cap"] = _records(qualified.sort_values("total_wickets", ascending=False).head(20))
    output["best_economy"] = _records(qualified.sort_values("economy", ascending=True).head(20))
    return output


def build_advanced_analytics(
    raw_path: Path, player_stats: dict[str, Any], *, format_overs: int = 20,
    match_info: pd.DataFrame | None = None,
) -> dict[str, Any]:
    output: dict[str, Any] = {
        "matchups": [], "death_overs": [], "venue_batting_positions": [],
        "toss_advantage": [], "stadium_finals": [], "auction_values": [],
        # Fallback pool while the archive is being loaded; replaced by the
        # IPL-scoped leaderboards once the ball-by-ball archive is available.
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
    # The archive is IPL-only, so leaderboards computed from it are
    # IPL-scoped — matching the Orange/Purple Cap branding on the page.
    output["leaderboards"] = build_ipl_leaderboards(balls)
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
