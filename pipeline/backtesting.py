"""Leakage-safe time-forward validation and release gates."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Iterable

import numpy as np
import pandas as pd


SEGMENT_FIELDS = (
    "format", "competition", "toss_state", "forecast_horizon", "innings", "line_bucket",
    "rain_dls", "debutant_state", "venue_context", "coverage_tier",
)


def chronological_season_splits(
    frame: pd.DataFrame, *, season_col: str = "season", competition_col: str = "competition",
    min_train_seasons: int = 1,
) -> list[tuple[pd.Index, pd.Index]]:
    """Expanding-window splits that leave each future tournament/season out."""
    if frame.empty or season_col not in frame:
        return []
    working = frame.copy()
    if competition_col not in working:
        working[competition_col] = "all"
    splits: list[tuple[pd.Index, pd.Index]] = []
    for _, group in working.groupby(competition_col, dropna=False):
        seasons = sorted(group[season_col].dropna().unique(), key=str)
        for position in range(min_train_seasons, len(seasons)):
            train_seasons = set(seasons[:position])
            test_season = seasons[position]
            train = group[group[season_col].isin(train_seasons)].index
            test = group[group[season_col] == test_season].index
            if len(train) and len(test):
                splits.append((train, test))
    return splits


def _safe_probability(value: Any) -> float:
    return min(max(float(value), 1e-9), 1 - 1e-9)


def probability_metrics(y_true: Iterable[int], probabilities: Iterable[float], bins: int = 10) -> dict[str, Any]:
    y = np.asarray(list(y_true), dtype=float)
    p = np.asarray([_safe_probability(v) for v in probabilities], dtype=float)
    if len(y) == 0 or len(y) != len(p):
        return {"n": 0, "brier": None, "log_loss": None, "calibration": {}}
    brier = float(np.mean((p - y) ** 2))
    log_loss = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    edges = np.linspace(0, 1, bins + 1)
    reliability = 0.0
    resolution = 0.0
    base = float(np.mean(y))
    rows = []
    for left, right in zip(edges[:-1], edges[1:]):
        mask = (p >= left) & (p < right if right < 1 else p <= right)
        if not mask.any():
            continue
        forecast = float(np.mean(p[mask]))
        observed = float(np.mean(y[mask]))
        weight = float(mask.mean())
        reliability += weight * (forecast - observed) ** 2
        resolution += weight * (observed - base) ** 2
        rows.append({"forecast": forecast, "observed": observed, "n": int(mask.sum())})
    return {
        "n": int(len(y)),
        "brier": round(brier, 6),
        "log_loss": round(log_loss, 6),
        "calibration": {
            "reliability": round(reliability, 6),
            "resolution": round(resolution, 6),
            "uncertainty": round(base * (1 - base), 6),
            "bins": rows,
        },
    }


def crps_samples(actual: float, samples: Iterable[float]) -> float | None:
    """Continuous ranked probability score from predictive samples."""
    values = np.asarray(list(samples), dtype=float)
    if values.size == 0:
        return None
    first = np.mean(np.abs(values - float(actual)))
    second = 0.5 * np.mean(np.abs(values[:, None] - values[None, :]))
    return round(float(first - second), 6)


def settle_total(prediction: dict[str, Any], actual_total: float) -> dict[str, Any]:
    """Settle a total using its captured line/price, including pushes."""
    line = prediction.get("line")
    direction = str(prediction.get("direction", "")).upper()
    if line is None or direction not in {"OVER", "UNDER"}:
        return {"status": "invalid", "profit": None}
    line = float(line)
    if float(actual_total) == line:
        return {"status": "push", "profit": 0.0}
    won = (direction == "OVER" and actual_total > line) or (direction == "UNDER" and actual_total < line)
    decimal_odds = prediction.get("decimal_odds")
    profit = (float(decimal_odds) - 1.0) if won and decimal_odds else (None if won else -1.0)
    return {"status": "won" if won else "lost", "profit": profit}


def validation_by_segment(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Probability metrics split by all audit-required dimensions."""
    report: dict[str, dict[str, Any]] = {}
    for field in SEGMENT_FIELDS:
        grouped: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in records:
            grouped[str(row.get(field, "unknown"))].append(row)
        report[field] = {
            name: probability_metrics(
                (int(r["actual"]) for r in group if r.get("actual") is not None),
                (float(r["probability"]) for r in group if r.get("actual") is not None),
            )
            for name, group in grouped.items()
        }
    return report


def _wilson_interval(wins: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    if n <= 0:
        return None
    center = (wins / n + z * z / (2 * n)) / (1 + z * z / n)
    margin = z * math.sqrt((wins / n * (1 - wins / n) + z * z / (4 * n)) / n) / (1 + z * z / n)
    return round(center - margin, 6), round(center + margin, 6)


def release_gate(records: list[dict[str, Any]], min_bets: int = 300) -> dict[str, Any]:
    """Enforce the audit release gate per market without pooling formats."""
    reasons: list[str] = []
    settled = [row for row in records if row.get("settled")]
    seasons = {str(row.get("season")) for row in settled if row.get("season") is not None}
    if len(seasons) < 2:
        reasons.append("fewer than two forward seasons")
    if len(settled) < min_bets:
        reasons.append(f"fewer than {min_bets} settled bets")
    if any(not row.get("odds_timestamp") for row in settled):
        reasons.append("missing timestamped odds")
    clv = [float(row["clv"]) for row in settled if row.get("clv") is not None]
    if not clv or float(np.mean(clv)) <= 0:
        reasons.append("CLV is not positive")
    missing_segments = [field for field in SEGMENT_FIELDS if not any(row.get(field) is not None for row in settled)]
    if missing_segments:
        reasons.append("missing segment dimensions: " + ", ".join(missing_segments))
    wins = sum(row.get("profit", 0) > 0 for row in settled)
    profits = [float(row["profit"]) for row in settled if row.get("profit") is not None]
    return {
        "passed": not reasons,
        "reasons": reasons,
        "n_settled": len(settled),
        "forward_seasons": sorted(seasons),
        "mean_clv": round(float(np.mean(clv)), 6) if clv else None,
        "roi": round(float(np.mean(profits)), 6) if profits else None,
        "win_rate_interval_95": _wilson_interval(wins, len(profits)),
        "segments": validation_by_segment(settled) if settled else {},
    }
