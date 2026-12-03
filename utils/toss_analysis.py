"""Venue toss-decision analysis with sample-size shrinkage."""

from __future__ import annotations

import pandas as pd


def compute_toss_advantage(results: pd.DataFrame, prior_matches: int = 20) -> pd.DataFrame:
    if results.empty:
        return pd.DataFrame(columns=["venue", "bat_first_win_rate", "chase_win_rate", "sample_size", "optimal_toss_decision"])
    work = results.copy()
    if "won" not in work:
        if {"toss_winner", "winner"}.issubset(work):
            work["won"] = work["toss_winner"] == work["winner"]
        else:
            raise ValueError("results require won or toss_winner/winner columns")
    rows = []
    for venue, group in work.groupby("venue"):
        rates = {}
        counts = {}
        for decision in ("bat", "field"):
            sample = group[group["toss_decision"].str.casefold() == decision]
            counts[decision] = len(sample)
            rates[decision] = (float(sample["won"].sum()) + prior_matches * 0.5) / (len(sample) + prior_matches)
        edge = rates["bat"] - rates["field"]
        rows.append({
            "venue": venue, "bat_first_win_rate": round(rates["bat"], 4),
            "chase_win_rate": round(rates["field"], 4), "sample_size": len(group),
            "bat_first_advantage": round(edge, 4),
            "optimal_toss_decision": "bat" if edge > 0.05 else ("field" if edge < -0.05 else "neutral"),
        })
    return pd.DataFrame(rows).sort_values("sample_size", ascending=False).reset_index(drop=True)
