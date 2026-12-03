"""Append-only point-in-time production prediction ledger."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any

from pipeline.market_policy import market_policy


def _prediction_id(run_id: str, match_id: str, market: str, subject: str) -> str:
    raw = f"{run_id}|{match_id}|{market}|{subject}"
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


def _line_bucket(line: Any) -> str | None:
    if line is None:
        return None
    value = float(line)
    lower = int(value // 25) * 25
    return f"{lower}-{lower + 24.5:g}"


def _audit_dimensions(source: dict[str, Any], *, line: Any = None) -> dict[str, Any]:
    """Persist every required validation dimension without filling unknowns."""
    return {
        "season": source.get("season"),
        "innings": source.get("innings"),
        "line_bucket": source.get("line_bucket") or _line_bucket(line),
        "rain_dls": source.get("rain_dls"),
        "debutant_state": source.get("debutant_state"),
        "venue_context": source.get("venue_context"),
        "coverage_tier": source.get("coverage_tier"),
    }


def append_predictions(
    existing: list[dict[str, Any]] | None,
    matches: list[dict[str, Any]],
    props: list[dict[str, Any]],
    *, run_id: str,
    forecast_at: str | None = None,
) -> list[dict[str, Any]]:
    """Append every forecast snapshot; only exact same-run records deduplicate."""
    ledger = list(existing or [])
    observed = forecast_at or datetime.now(UTC).isoformat()
    known = {row.get("prediction_id") for row in ledger}
    for match in matches:
        match_id = str(match.get("match_id", ""))
        subject = f"{match.get('team1')}|{match.get('team2')}"
        prediction_id = _prediction_id(run_id, match_id, "match_winner", subject)
        if prediction_id not in known:
            p1 = float(match.get("team1_win_prob", 0.5))
            p2 = float(match.get("team2_win_prob", 0.5))
            pick = match.get("team1") if p1 >= p2 else match.get("team2")
            price_key = "team1" if p1 >= p2 else "team2"
            ledger.append(
                {
                    "prediction_id": prediction_id,
                    "run_id": run_id,
                    "match_id": match_id,
                    "forecast_at": observed,
                    "available_at": observed,
                    "forecast_horizon": match.get("forecast_horizon", "pre_toss"),
                    "lineup_state": "confirmed" if match.get("lineup_confirmed") else "unconfirmed",
                    "toss_state": "post_toss" if match.get("toss_winner") else "pre_toss",
                    "competition": match.get("competition"),
                    "format": match.get("format"),
                    "team1": match.get("team1"),
                    "team2": match.get("team2"),
                    "venue": match.get("venue"),
                    "market": "match_winner",
                    "market_status": market_policy("match_winner").status,
                    "model_version": match.get("model_version"),
                    "model_pick": pick,
                    "probability": max(p1, p2),
                    "team1_win_prob": p1,
                    "team2_win_prob": p2,
                    "captured_implied_probability": match.get(f"dk_implied_prob_{price_key}"),
                    "captured_price": match.get(f"dk_odds_{price_key}"),
                    "odds_timestamp": match.get("odds_timestamp"),
                    "odds_event_id": match.get("odds_event_id"),
                    "settled": False,
                    "actual_winner": None,
                    "profit": None,
                    "clv": None,
                    **_audit_dimensions(match),
                }
            )
            known.add(prediction_id)
        if match.get("predicted_total") is not None:
            prediction_id = _prediction_id(run_id, match_id, "totals", "match_total")
            if prediction_id not in known:
                ledger.append(
                    {
                        "prediction_id": prediction_id,
                        "run_id": run_id,
                        "match_id": match_id,
                        "forecast_at": observed,
                        "available_at": observed,
                        "forecast_horizon": match.get("forecast_horizon", "pre_toss"),
                        "toss_state": "post_toss" if match.get("toss_winner") else "pre_toss",
                        "competition": match.get("competition"),
                        "format": match.get("format"),
                        "team1": match.get("team1"),
                        "team2": match.get("team2"),
                        "venue": match.get("venue"),
                        "market": "totals",
                        "market_status": market_policy("totals").status,
                        "prediction": match.get("predicted_total"),
                        "line": match.get("dk_total_line"),
                        "captured_price": match.get("dk_total_odds"),
                        "odds_timestamp": match.get("total_odds_timestamp"),
                        "settled": False,
                        "actual_total": None,
                        "profit": None,
                        "clv": None,
                        **_audit_dimensions(match, line=match.get("dk_total_line")),
                    }
                )
                known.add(prediction_id)
    for prop in props:
        match_id = str(prop.get("match_id", ""))
        subject = f"{prop.get('player')}|{prop.get('market')}"
        prediction_id = _prediction_id(run_id, match_id, "player_props", subject)
        if prediction_id in known:
            continue
        ledger.append(
            {
                "prediction_id": prediction_id,
                "run_id": run_id,
                "match_id": match_id,
                "forecast_at": observed,
                "available_at": observed,
                "forecast_horizon": prop.get("forecast_horizon", "pre_lineup"),
                "market": "player_props",
                "market_status": market_policy("player_props").status,
                "player": prop.get("player"),
                "team": prop.get("team"),
                "role": prop.get("role"),
                "prop_market": prop.get("market"),
                "prediction": prop.get("projection"),
                "line": prop.get("dk_line"),
                "odds_timestamp": prop.get("odds_timestamp"),
                "settled": False,
                "actual": None,
                "profit": None,
                **_audit_dimensions(prop, line=prop.get("dk_line")),
            }
        )
        known.add(prediction_id)
    ledger.sort(key=lambda row: (str(row.get("forecast_at", row.get("date", ""))), str(row.get("prediction_id", ""))))
    return ledger
