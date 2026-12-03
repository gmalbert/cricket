"""Fantasy captain/vice-captain expected-value ranking."""

from __future__ import annotations

from itertools import permutations

import pandas as pd


def select_optimal_captain(lineup: pd.DataFrame, n_lineups: int = 5) -> list[dict]:
    if lineup.empty or len(lineup) < 2:
        return []
    player_col = "player" if "player" in lineup else "name"
    base = float(lineup["proj_pts"].sum())
    combos = []
    for cap_idx, vc_idx in permutations(lineup.index, 2):
        captain = lineup.loc[cap_idx]
        vice = lineup.loc[vc_idx]
        floor = float(captain.get("captain_floor", captain["proj_pts"]))
        ceiling = float(captain.get("captain_ceiling", captain["proj_pts"]))
        risk_adjusted = 0.35 * floor + 0.65 * ceiling
        total = base + float(captain["proj_pts"]) + 0.5 * float(vice["proj_pts"])
        combos.append({
            "captain": captain[player_col], "vc": vice[player_col],
            "cap_proj": float(captain["proj_pts"]), "vc_proj": float(vice["proj_pts"]),
            "total_ev": round(total, 3), "captain_risk_adjusted": round(risk_adjusted, 3),
        })
    return sorted(combos, key=lambda row: (-row["total_ev"], -row["captain_risk_adjusted"]))[:n_lineups]
