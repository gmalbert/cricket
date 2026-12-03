"""Exponentially weighted, role-aware player momentum."""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_player_momentum(player: str, match_log: pd.DataFrame, n: int = 5) -> float:
    if match_log.empty or "player" not in match_log:
        return 50.0
    recent = match_log[match_log["player"] == player].copy()
    if recent.empty:
        return 50.0
    recent["match_date"] = pd.to_datetime(recent["match_date"], errors="coerce", utc=True)
    recent = recent.sort_values("match_date", ascending=False).head(max(int(n), 1))
    weights = np.exp(-0.5 * np.arange(len(recent)))
    weights /= weights.sum()
    scores = []
    for _, row in recent.iterrows():
        role = str(row.get("role", "BAT")).upper()
        if role in {"BAT", "WK", "BATTER"}:
            runs = float(row.get("runs", 0) or 0)
            strike_rate = float(row.get("sr", 100) or 100)
            score = runs * strike_rate / 50
        elif role in {"BOWL", "BOWLER"}:
            wickets = float(row.get("wickets", 0) or 0)
            economy = float(row.get("economy", 8) or 8)
            score = wickets * 30 + max(0, (9 - economy) * 10)
        else:
            bat = float(row.get("runs", 0) or 0) * float(row.get("sr", 100) or 100) / 100
            bowl = float(row.get("wickets", 0) or 0) * 25 + max(0, 9 - float(row.get("economy", 9) or 9)) * 8
            score = 0.55 * bat + 0.45 * bowl
        scores.append(min(max(score, 0), 100))
    return round(float(np.average(scores, weights=weights)), 3)
