"""Batter-versus-bowler history with empirical-Bayes sample shrinkage."""

from __future__ import annotations

import pandas as pd


def _column(frame: pd.DataFrame, *names: str) -> str:
    for name in names:
        if name in frame:
            return name
    raise ValueError(f"Missing required column; expected one of {names}")


def build_bvb_matchup_db(pbp: pd.DataFrame, min_balls: int = 1) -> pd.DataFrame:
    if pbp.empty:
        return pd.DataFrame(
            columns=["batter", "bowler", "balls", "runs", "dismissals", "fours", "sixes", "dots",
                     "strike_rate", "dismissal_rate", "dot_pct", "shrunk_strike_rate", "sample_weight"]
        )
    batter = _column(pbp, "batter", "striker")
    bowler = _column(pbp, "bowler")
    runs = _column(pbp, "batsman_runs", "runs_off_bat")
    dismissal = next((name for name in ("player_dismissed", "wicket_type") if name in pbp), None)
    legal = ~(pbp.get("wides", 0).fillna(0).astype(float).gt(0) if "wides" in pbp else pd.Series(False, index=pbp.index))
    work = pbp.assign(_legal=legal, _dismissal=pbp[dismissal].notna() if dismissal else False)
    grouped = work.groupby([batter, bowler], dropna=False).agg(
        balls=("_legal", "sum"), runs=(runs, "sum"), dismissals=("_dismissal", "sum"),
        fours=(runs, lambda values: int((values == 4).sum())),
        sixes=(runs, lambda values: int((values == 6).sum())),
        dots=(runs, lambda values: int((values == 0).sum())),
    ).reset_index().rename(columns={batter: "batter", bowler: "bowler"})
    grouped["strike_rate"] = grouped["runs"] / grouped["balls"].clip(lower=1) * 100
    grouped["dismissal_rate"] = grouped["dismissals"] / grouped["balls"].clip(lower=1)
    grouped["dot_pct"] = grouped["dots"] / grouped["balls"].clip(lower=1)
    league_sr = grouped["runs"].sum() / grouped["balls"].sum() * 100 if grouped["balls"].sum() else 100.0
    grouped["sample_weight"] = grouped["balls"] / (grouped["balls"] + 24)
    grouped["shrunk_strike_rate"] = (
        grouped["sample_weight"] * grouped["strike_rate"] + (1 - grouped["sample_weight"]) * league_sr
    )
    return grouped[grouped["balls"] >= min_balls].sort_values(["balls", "runs"], ascending=False).reset_index(drop=True)


def get_matchup_edge(batter: str, bowler: str, matchup_db: pd.DataFrame, threshold: int = 6) -> dict:
    row = matchup_db[(matchup_db["batter"] == batter) & (matchup_db["bowler"] == bowler)]
    if row.empty:
        return {"has_data": False, "sample_tier": "none"}
    record = row.iloc[0]
    balls = int(record["balls"])
    return {
        "has_data": balls >= threshold,
        "balls": balls,
        "strike_rate": round(float(record["strike_rate"]), 2),
        "shrunk_strike_rate": round(float(record.get("shrunk_strike_rate", record["strike_rate"])), 2),
        "dismissal_rate": round(float(record["dismissal_rate"]), 4),
        "dot_pct": round(float(record["dot_pct"]), 4),
        "sample_weight": round(float(record.get("sample_weight", 0)), 4),
        "sample_tier": "strong" if balls >= 30 else ("limited" if balls >= threshold else "insufficient"),
        "batter_advantage": balls >= threshold and float(record.get("shrunk_strike_rate", 0)) > 130,
    }
