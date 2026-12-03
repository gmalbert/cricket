"""Dependency-light Dream11/DraftKings lineup optimizer."""

from __future__ import annotations

from itertools import combinations

import pandas as pd


DREAM11_CREDITS = 100.0
ROLE_MINIMUMS = {"WK": 1, "BAT": 3, "AR": 2, "BOWL": 3}


def optimize_dream11_lineup(
    players: pd.DataFrame, *, credits: float = DREAM11_CREDITS, max_from_team: int = 7,
) -> pd.DataFrame:
    required = {"role", "credits", "proj_pts", "team"}
    missing = required - set(players.columns)
    if missing:
        raise ValueError(f"Missing fantasy columns: {', '.join(sorted(missing))}")
    if len(players) < 11:
        raise ValueError("At least 11 players are required")
    best: tuple[float, tuple] | None = None
    for indices in combinations(players.index, 11):
        lineup = players.loc[list(indices)]
        if float(lineup["credits"].sum()) > credits:
            continue
        if lineup["team"].value_counts().max() > max_from_team:
            continue
        counts = lineup["role"].value_counts()
        if any(int(counts.get(role, 0)) < minimum for role, minimum in ROLE_MINIMUMS.items()):
            continue
        score = float(lineup["proj_pts"].sum())
        if best is None or score > best[0]:
            best = score, indices
    if best is None:
        raise ValueError("No feasible lineup satisfies credits, team, and role constraints")
    out = players.loc[list(best[1])].copy().sort_values("proj_pts", ascending=False)
    out.attrs["projected_points"] = best[0]
    out.attrs["credits_used"] = float(out["credits"].sum())
    return out
