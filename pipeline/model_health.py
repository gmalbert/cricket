"""Daily model calibration, CLV, data freshness, and release-gate monitor."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pipeline.backtesting import probability_metrics, release_gate
from pipeline.market_policy import policy_manifest
from utils.cache import get_cache_metadata, is_cache_stale, load_cache_data_only, save_cache_with_metadata


def evaluate_health(matches: list[dict], ledger: list[dict], *, stale: bool = False) -> dict[str, Any]:
    settled_winners = [row for row in ledger if row.get("market") in {None, "match_winner"} and (row.get("settled") or row.get("actual_winner"))]
    probabilities = []
    actuals = []
    for row in settled_winners:
        probability = row.get("probability", row.get("model_pick_prob"))
        correct = row.get("correct")
        if correct is None and row.get("actual_winner") is not None:
            correct = row.get("model_pick") == row.get("actual_winner")
        if probability is not None and correct is not None:
            probabilities.append(float(probability))
            actuals.append(int(bool(correct)))
    metrics = probability_metrics(actuals, probabilities)
    clv_values = [float(row["clv"]) for row in ledger if row.get("clv") is not None]
    statuses = []
    if not matches:
        statuses.append("NO_MATCH_DATA")
    if stale:
        statuses.append("STALE_DATA")
    if metrics["n"] < 20:
        statuses.append("INSUFFICIENT_SETTLEMENTS")
    if metrics.get("calibration", {}).get("reliability", 0) > 0.025:
        statuses.append("CALIBRATION_DEGRADED")
    if clv_values and sum(clv_values) / len(clv_values) <= 0:
        statuses.append("NON_POSITIVE_CLV")
    result = {
        "status": "HEALTHY" if not statuses else ("DEGRADED" if any("DEGRADED" in value or "CLV" in value for value in statuses) else "WARNING"),
        "flags": statuses, "checked_at": datetime.now(UTC).isoformat(), "matches": len(matches),
        "ledger_rows": len(ledger), "settled_winners": metrics["n"], "probability_metrics": metrics,
        "mean_clv": round(sum(clv_values) / len(clv_values), 6) if clv_values else None,
        "release_gates": {
            market: release_gate([row for row in ledger if row.get("market") == market])
            for market in ("match_winner", "totals", "player_props")
        },
        "market_policy": policy_manifest(),
    }
    return result


def run_health_check(*, persist: bool = False, max_age_hours: int = 24) -> dict[str, Any]:
    matches = load_cache_data_only("todays_matches") or []
    ledger = load_cache_data_only("prediction_log") or []
    result = evaluate_health(matches, ledger, stale=is_cache_stale("todays_matches", max_age_hours=max_age_hours))
    result["cache_metadata"] = get_cache_metadata("todays_matches")
    if persist:
        save_cache_with_metadata("model_health", result, source_status=result["status"].casefold(), is_mock=False)
    return result
