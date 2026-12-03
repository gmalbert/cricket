"""Multi-season, format-aware team Elo ratings."""

from __future__ import annotations

import pandas as pd


K_FACTOR = 32.0
INITIAL_ELO = 1500.0


def predict_win_probability(team1_elo: float, team2_elo: float) -> float:
    return float(1 / (1 + 10 ** ((float(team2_elo) - float(team1_elo)) / 400)))


def build_team_elo(match_results: pd.DataFrame, k_factor: float = K_FACTOR) -> pd.DataFrame:
    required = {"team1", "team2", "winner", "match_date"}
    missing = required - set(match_results.columns)
    if missing:
        raise ValueError(f"Missing Elo columns: {', '.join(sorted(missing))}")
    work = match_results.copy()
    work["match_date"] = pd.to_datetime(work["match_date"], errors="coerce", utc=True)
    work = work.sort_values("match_date")
    ratings: dict[tuple[str, str], float] = {}
    records = []
    previous_season: dict[str, str] = {}
    for _, row in work.iterrows():
        format_name = str(row.get("format", "T20"))
        season = str(row.get("season", row["match_date"].year if pd.notna(row["match_date"]) else "unknown"))
        t1, t2 = str(row["team1"]), str(row["team2"])
        for team in (t1, t2):
            key = (format_name, team)
            if key in ratings and previous_season.get(f"{format_name}|{team}") != season:
                ratings[key] = 0.75 * ratings[key] + 0.25 * INITIAL_ELO
            previous_season[f"{format_name}|{team}"] = season
        elo1 = ratings.get((format_name, t1), INITIAL_ELO)
        elo2 = ratings.get((format_name, t2), INITIAL_ELO)
        expected = predict_win_probability(elo1, elo2)
        actual = 1.0 if row["winner"] == t1 else (0.0 if row["winner"] == t2 else 0.5)
        margin = min(max(float(row.get("margin_multiplier", 1.0) or 1.0), 0.5), 2.0)
        ratings[(format_name, t1)] = elo1 + k_factor * margin * (actual - expected)
        ratings[(format_name, t2)] = elo2 + k_factor * margin * ((1 - actual) - (1 - expected))
        records.append({
            "match_id": row.get("match_id"), "date": row["match_date"], "season": season,
            "format": format_name, "home_team": t1, "away_team": t2,
            "home_elo_pre": round(elo1, 3), "away_elo_pre": round(elo2, 3),
            "home_win_probability": round(expected, 6),
            "home_elo_post": round(ratings[(format_name, t1)], 3),
            "away_elo_post": round(ratings[(format_name, t2)], 3),
        })
    return pd.DataFrame(records)
