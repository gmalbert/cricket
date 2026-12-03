"""Elo-driven playoff simulation with stable random seeds."""

from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

from pipeline.team_elo import predict_win_probability


def simulate_ipl_season(
    remaining_matches: pd.DataFrame, current_table: pd.DataFrame, team_elo: dict,
    n_sim: int = 10_000, seed: int = 42,
) -> pd.DataFrame:
    if current_table.empty or "team" not in current_table:
        return pd.DataFrame(columns=["team", "playoff_pct", "top_two_pct"])
    rng = np.random.default_rng(seed)
    teams = current_table["team"].astype(str).tolist()
    points_column = "points" if "points" in current_table else "Pts"
    nrr_column = "nrr" if "nrr" in current_table else "NRR"
    base_points = current_table.set_index("team")[points_column].astype(float).to_dict()
    nrr = current_table.set_index("team").get(nrr_column, pd.Series(0, index=teams)).astype(float).to_dict()
    playoff_counts: defaultdict[str, int] = defaultdict(int)
    top_two_counts: defaultdict[str, int] = defaultdict(int)
    for _ in range(max(int(n_sim), 1)):
        points = dict(base_points)
        for _, match in remaining_matches.iterrows():
            t1, t2 = str(match["team1"]), str(match["team2"])
            probability = predict_win_probability(team_elo.get(t1, 1500), team_elo.get(t2, 1500))
            winner = t1 if rng.random() < probability else t2
            points[winner] = points.get(winner, 0) + 2
        ranked = sorted(teams, key=lambda team: (points.get(team, 0), nrr.get(team, 0), rng.random()), reverse=True)
        for team in ranked[:4]:
            playoff_counts[team] += 1
        for team in ranked[:2]:
            top_two_counts[team] += 1
    return pd.DataFrame([
        {"team": team, "playoff_pct": playoff_counts[team] / n_sim, "top_two_pct": top_two_counts[team] / n_sim}
        for team in teams
    ]).sort_values("playoff_pct", ascending=False).reset_index(drop=True)
