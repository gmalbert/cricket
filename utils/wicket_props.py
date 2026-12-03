"""Bowler-versus-lineup wicket probability research model."""

from __future__ import annotations

import math

import pandas as pd


def compute_wicket_prob(
    bowler: str, batter: str, matchup_db: pd.DataFrame, base_wicket_rate: float = 0.055,
) -> float:
    matchup = matchup_db[(matchup_db["bowler"] == bowler) & (matchup_db["batter"] == batter)]
    career = matchup_db[matchup_db["bowler"] == bowler]
    career_balls = float(career.get("balls", pd.Series(dtype=float)).sum())
    career_dismissals = float(career.get("dismissals", pd.Series(dtype=float)).sum())
    career_rate = (career_dismissals + 24 * base_wicket_rate) / (career_balls + 24)
    if matchup.empty:
        return round(float(career_rate), 6)
    balls = float(matchup.iloc[0].get("balls", 0))
    dismissals = float(matchup.iloc[0].get("dismissals", 0))
    shrunk = (dismissals + 24 * career_rate) / (balls + 24)
    return round(float(min(max(shrunk, 0), 0.35)), 6)


def bowler_lineup_distribution(bowler: str, batting_lineup: list[str], matchup_db: pd.DataFrame, balls_per_batter: int = 4) -> dict:
    probabilities = [compute_wicket_prob(bowler, batter, matchup_db) for batter in batting_lineup]
    expected = sum(probability * balls_per_batter for probability in probabilities)
    probability_one_plus = 1 - math.prod((1 - probability) ** balls_per_batter for probability in probabilities)
    return {
        "bowler": bowler, "expected_wickets": round(expected, 4),
        "probability_one_plus": round(probability_one_plus, 6),
        "matchups": [{"batter": batter, "per_ball_probability": probability} for batter, probability in zip(batting_lineup, probabilities)],
        "market_status": "unavailable",
    }
