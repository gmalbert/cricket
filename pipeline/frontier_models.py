"""Format-aware, within-match cricket modeling primitives.

These deterministic primitives are used as transparent fallbacks and feature
generators.  Trained estimators can replace their coefficients without changing
the product contract.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Iterable

import numpy as np


FORMAT_OVERS = {"T20": 20, "ODI": 50, "LISTA": 50, "TEST": 90, "HUNDRED": 20}


def resources(overs_left: float, wickets_left: int, format_overs: float) -> dict[str, float | int]:
    total = max(float(format_overs), 1.0)
    overs = min(max(float(overs_left), 0.0), total)
    wickets = min(max(int(wickets_left), 0), 10)
    phase = 1.0 - overs / total
    return {
        "phase": round(phase, 6),
        "wickets_left": wickets,
        "pressure": round(phase / max(wickets, 1), 6),
        "resource_fraction": round((overs / total) * (0.35 + 0.65 * wickets / 10), 6),
    }


def role_embedding(
    *, batting_position: float | None, phase_usage: dict[str, float] | None,
    bowling_type: str | None, batting_handedness: str | None = None,
) -> list[float]:
    """Transparent player-role vector suitable for hierarchical estimators."""
    usage = phase_usage or {}
    bowling = str(bowling_type or "none").casefold()
    hand = str(batting_handedness or "unknown").casefold()
    return [
        min(max(float(batting_position or 6) / 11, 0.0), 1.0),
        float(usage.get("powerplay", 0.0)),
        float(usage.get("middle", 0.0)),
        float(usage.get("death", 0.0)),
        float("spin" in bowling),
        float(any(token in bowling for token in ("pace", "fast", "medium"))),
        float(hand.startswith("l")),
    ]


def hierarchical_strength(
    *, player_strength: float | None, team_strength: float | None,
    competition_strength: float | None, format_strength: float | None,
    sample_size: int = 0,
) -> float:
    """Shrink sparse player/team estimates toward league and format priors."""
    prior = np.mean([x for x in (competition_strength, format_strength, 0.0) if x is not None])
    team = prior if team_strength is None else float(team_strength)
    player = team if player_strength is None else float(player_strength)
    player_weight = min(max(sample_size, 0) / 100, 0.75)
    return float(player_weight * player + (1 - player_weight) * (0.65 * team + 0.35 * prior))


def competing_risks(
    *, rain: float = 0.0, abandonment: float = 0.0, injury: float = 0.0,
    dls: float = 0.0,
) -> dict[str, float]:
    """Normalize independent hazard inputs into mutually exclusive outcomes."""
    hazards = {"rain": rain, "abandonment": abandonment, "injury": injury, "dls": dls}
    clipped = {key: min(max(float(value), 0.0), 1.0) for key, value in hazards.items()}
    survival = 1.0
    out: dict[str, float] = {}
    for key, hazard in clipped.items():
        out[key] = survival * hazard
        survival *= 1.0 - hazard
    out["normal_completion"] = survival
    total = sum(out.values()) or 1.0
    return {key: round(value / total, 6) for key, value in out.items()}


def ball_by_ball_win_probability(state: dict[str, Any]) -> float:
    """Estimate batting-side win probability from an available live snapshot."""
    innings = int(state.get("innings", 1) or 1)
    format_name = str(state.get("format", "T20")).upper()
    max_overs = float(state.get("format_overs") or FORMAT_OVERS.get(format_name, 20))
    over = float(state.get("over", 0) or 0)
    wickets = int(state.get("wickets", 0) or 0)
    score = float(state.get("score", 0) or 0)
    target = state.get("target")
    overs_left = max(max_overs - over, 0.0)
    res = resources(overs_left, 10 - wickets, max_overs)
    venue_rate = float(state.get("venue_run_rate", 8.0 if max_overs <= 20 else 5.4) or 0)
    expected_remaining = overs_left * venue_rate * float(res["resource_fraction"])
    strength = float(state.get("batting_strength", 0.0)) - float(state.get("bowling_strength", 0.0))
    weather_penalty = float(state.get("rain_probability", 0.0)) * 0.25
    if innings >= 2 and target:
        runs_needed = max(float(target) - score, 0.0)
        required_rate = runs_needed / max(overs_left, 0.1)
        rate_edge = venue_rate - required_rate
        logit = 0.8 * rate_edge + 2.0 * strength + 0.22 * (10 - wickets - 5) - weather_penalty
    else:
        par = max_overs * venue_rate
        projected = score + expected_remaining
        logit = (projected - par) / max(math.sqrt(par), 1.0) + 2.0 * strength - weather_penalty
    return round(float(1 / (1 + math.exp(-min(max(logit, -20), 20)))), 6)


def chase_trajectory(states: Iterable[dict[str, Any]], simulations: int = 2000, seed: int = 42) -> list[dict]:
    """Build a live probability trajectory with reproducible uncertainty bands."""
    rng = np.random.default_rng(seed)
    trajectory = []
    for state in states:
        point = ball_by_ball_win_probability(state)
        effective_balls = max(int(float(state.get("over", 0)) * 6), 1)
        spread = max(0.025, 0.22 / math.sqrt(effective_balls / 6 + 1))
        draws = np.clip(rng.normal(point, spread, simulations), 0, 1)
        trajectory.append(
            {
                "innings": int(state.get("innings", 1)),
                "over": float(state.get("over", 0)),
                "score": int(state.get("score", 0)),
                "wickets": int(state.get("wickets", 0)),
                "win_probability": point,
                "lower_90": round(float(np.quantile(draws, 0.05)), 6),
                "upper_90": round(float(np.quantile(draws, 0.95)), 6),
                "dls_par": state.get("dls_par"),
            }
        )
    return trajectory


@dataclass(frozen=True)
class TossScenario:
    decision: str
    team1_probability: float
    pitch_degradation: float
    dew_multiplier: float


def toss_scenarios(
    base_probability: float, *, format_name: str, pitch_degradation: float = 0.0,
    dew_multiplier: float = 1.0,
) -> list[TossScenario]:
    """Generate bat/field scenario probabilities before a toss is confirmed."""
    test_weight = 0.12 if str(format_name).upper() == "TEST" else 0.04
    degradation_edge = min(max(pitch_degradation, -1), 1) * test_weight
    dew_edge = min(max(dew_multiplier - 1, 0), 0.2) * 0.5
    bat = min(max(base_probability + degradation_edge - dew_edge, 0.05), 0.95)
    field = min(max(base_probability - degradation_edge + dew_edge, 0.05), 0.95)
    return [
        TossScenario("bat", round(bat, 6), pitch_degradation, dew_multiplier),
        TossScenario("field", round(field, 6), pitch_degradation, dew_multiplier),
    ]
