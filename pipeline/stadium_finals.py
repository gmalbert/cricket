"""Historical final-match patterns by venue."""

from __future__ import annotations

import pandas as pd


def build_stadium_finals(results: pd.DataFrame) -> list[dict]:
    if results.empty:
        return []
    is_final = results.get("stage", pd.Series("", index=results.index)).astype(str).str.contains("final", case=False, na=False)
    finals = results[is_final].copy()
    if finals.empty:
        return []
    if "chasing_won" not in finals:
        finals["chasing_won"] = finals.get("winner") == finals.get("team2")
    rows = []
    for venue, group in finals.groupby("venue"):
        key_players = []
        if "player_of_match" in group:
            key_players = group["player_of_match"].dropna().value_counts().head(5).index.tolist()
        rows.append({
            "venue": venue, "finals": len(group), "chasing_wins": int(group["chasing_won"].sum()),
            "chasing_win_rate": round(float(group["chasing_won"].mean()), 4),
            "batting_first_wins": int((~group["chasing_won"].astype(bool)).sum()),
            "champions": group.get("winner", pd.Series(dtype=str)).dropna().tolist(),
            "key_players": key_players,
        })
    return sorted(rows, key=lambda row: (-row["finals"], row["venue"]))
