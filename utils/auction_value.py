"""Role-aware IPL auction value estimates with uncertainty flags."""

from __future__ import annotations

import pandas as pd


def compute_player_auction_value(player_stats: pd.DataFrame) -> pd.DataFrame:
    if player_stats.empty:
        return player_stats.copy()
    frame = player_stats.copy()

    def value_score(row: pd.Series) -> float:
        role = str(row.get("role", "BAT")).upper()
        age = float(row.get("age", 28) or 28)
        age_factor = max(0.5, 1.0 - abs(age - 26) * 0.05)
        strike_rate = float(row.get("avg_t20_sr", row.get("sr", 120)) or 120)
        batting_average = float(row.get("avg_t20_avg", row.get("avg", 25)) or 25)
        economy = float(row.get("avg_t20_economy", row.get("economy", 8.5)) or 8.5)
        wickets = float(row.get("avg_t20_wickets_per_game", row.get("wickets_per_match", 1.0)) or 1.0)
        caps = min(float(row.get("international_caps", 0) or 0), 50) / 50
        if role in {"BAT", "WK"}:
            raw = strike_rate / 130 * 55 + batting_average / 30 * 35 + caps * 10
        elif role == "BOWL":
            raw = max(0, (9 - economy) / 3 * 55) + wickets / 2 * 35 + caps * 10
        else:
            raw = strike_rate / 130 * 25 + max(0, (9 - economy) / 3 * 25) + wickets / 2 * 25 + batting_average / 25 * 15 + caps * 10
        return max(0.0, raw * age_factor)

    frame["model_value_score"] = frame.apply(value_score, axis=1)
    # A transparent crore-scale estimate, not a claim about a future clearing price.
    frame["model_value_cr"] = (frame["model_value_score"] / 10).round(2)
    sample = pd.to_numeric(frame.get("matches", pd.Series(0, index=frame.index)), errors="coerce").fillna(0)
    frame["value_confidence"] = sample.map(lambda n: "high" if n >= 50 else ("medium" if n >= 20 else "low"))
    frame["value_rank"] = frame["model_value_score"].rank(ascending=False, method="min").astype(int)
    if "auction_price_cr" in frame:
        frame["value_gap_cr"] = (frame["model_value_cr"] - pd.to_numeric(frame["auction_price_cr"], errors="coerce")).round(2)
    return frame.sort_values("model_value_score", ascending=False).reset_index(drop=True)
