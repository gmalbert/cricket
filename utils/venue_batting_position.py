"""Venue-by-batting-position contribution matrix."""

from __future__ import annotations

import pandas as pd


def build_batting_position_venue_matrix(pbp: pd.DataFrame) -> pd.DataFrame:
    required = {"match_id", "venue", "batting_team"}
    if pbp.empty or not required.issubset(pbp.columns):
        return pd.DataFrame(columns=["venue", "batting_position", "innings", "avg_runs", "avg_sr", "batters"])
    batter_col = "batter" if "batter" in pbp else "striker"
    runs_col = "batsman_runs" if "batsman_runs" in pbp else "runs_off_bat"
    work = pbp.copy()
    sort_cols = [c for c in ("match_id", "innings", "over_num", "ball") if c in work]
    work = work.sort_values(sort_cols)
    keys = ["match_id", "batting_team"] + (["innings"] if "innings" in work else [])
    appearances = work[keys + ["venue", batter_col]].drop_duplicates(keys + [batter_col], keep="first")
    appearances["batting_position"] = appearances.groupby(keys).cumcount() + 1
    work = work.merge(appearances[keys + [batter_col, "batting_position"]], on=keys + [batter_col], how="left")
    innings_keys = keys + ["venue", batter_col, "batting_position"]
    batter_innings = work.groupby(innings_keys, dropna=False).agg(
        runs=(runs_col, "sum"), balls=(runs_col, "count")
    ).reset_index()
    batter_innings["strike_rate"] = batter_innings["runs"] / batter_innings["balls"].clip(lower=1) * 100
    group_cols = ["venue", "batting_position"] + (["innings"] if "innings" in work else [])
    return batter_innings.groupby(group_cols, dropna=False).agg(
        avg_runs=("runs", "mean"), avg_sr=("strike_rate", "mean"), batters=(batter_col, "count")
    ).reset_index()


def get_position_venue_adjustment(position: int, venue: str, matrix: pd.DataFrame, league_avg_by_pos: dict) -> float:
    row = matrix[(matrix["batting_position"] == position) & (matrix["venue"] == venue)]
    if row.empty:
        return 0.0
    venue_average = float(row.iloc[0]["avg_runs"])
    league_average = float(league_avg_by_pos.get(position, 20.0) or 20.0)
    sample = float(row.iloc[0].get("batters", 0))
    shrinkage = sample / (sample + 30)
    return round(((venue_average - league_average) / league_average) * shrinkage, 4)
