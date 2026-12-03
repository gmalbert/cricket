"""Format-aware death-over bowler classification."""

from __future__ import annotations

import pandas as pd


def classify_death_over_bowlers(pbp: pd.DataFrame, format_overs: int = 20) -> pd.DataFrame:
    if pbp.empty:
        return pd.DataFrame()
    work = pbp.copy()
    if "over_num" not in work.columns and "over" in work.columns:
        work = work.rename(columns={"over": "over_num"})
    if "over_num" not in work.columns and "ball" in work.columns:
        # Cricsheet-style "O.B" delivery labels use a zero-based over index
        # ("0.1" is the first ball of over 1). Normalise to 1-based over numbers.
        over_index = pd.to_numeric(
            work["ball"].astype(str).str.split(".").str[0], errors="coerce"
        ).fillna(0)
        work["over_num"] = over_index + 1
    if "over_num" not in work.columns:
        raise KeyError("over_num")
    run_col = "total_runs" if "total_runs" in work else "runs_off_bat"
    dismissal_col = next((c for c in ("player_dismissed", "wicket_type") if c in work), None)
    threshold = 16 if format_overs == 20 else max(1, int(format_overs * 0.8))
    work["is_death"] = pd.to_numeric(work["over_num"], errors="coerce").fillna(0) >= threshold
    work["_dismissal"] = work[dismissal_col].notna() if dismissal_col else False
    work["_legal"] = ~work.get("wides", pd.Series(0, index=work.index)).fillna(0).astype(float).gt(0)
    stats = []
    for bowler, group in work.groupby("bowler"):
        death = group[group["is_death"]]
        other = group[~group["is_death"]]
        death_balls = int(death["_legal"].sum())
        other_balls = int(other["_legal"].sum())
        death_economy = float(death[run_col].sum()) / max(death_balls / 6, 1 / 6)
        other_economy = float(other[run_col].sum()) / max(other_balls / 6, 1 / 6)
        stats.append({
            "bowler": bowler, "death_balls": death_balls, "death_runs": float(death[run_col].sum()),
            "death_wickets": int(death["_dismissal"].sum()), "non_death_balls": other_balls,
            "death_economy": round(death_economy, 3), "non_death_economy": round(other_economy, 3),
            "death_delta": round(death_economy - other_economy, 3),
            "death_specialist": death_economy < 8 and death_balls >= 30,
            "death_liability": death_economy > 11 and death_balls >= 30,
        })
    return pd.DataFrame(stats).sort_values("death_economy").reset_index(drop=True)
