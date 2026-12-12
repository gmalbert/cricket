"""
Automatic prediction reconciliation for Wicket Oracle.

Runs at the START of each nightly pipeline run, BEFORE new predictions are made.

Logic:
  1. Load yesterday's predictions from cache/todays_matches.json
  2. Load existing prediction log from cache/prediction_log.json
  3. Fetch completed match results from the schedule cache or CricketData.org
  4. For each prediction not yet reconciled, check if the match has a result:
       - Was the model's favoured team correct?
       - Was the total runs OVER/UNDER call correct?
       - Settle outcomes; compute profit only from a captured real price
  5. Append new reconciled records to the prediction log
  6. Save updated cache/prediction_log.json

This is 100% automatic — no manual input required.
The log grows indefinitely and drives all "Live Accuracy" analytics.
"""

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

logger = logging.getLogger(__name__)

CACHE_DIR = Path(__file__).parent.parent / "cache"
LOG_FILE = CACHE_DIR / "prediction_log.json"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_json(path: Path):
    if not path.exists():
        return None
    try:
        with open(path) as f:
            payload = json.load(f)
            if isinstance(payload, dict) and "data" in payload and "generated_at" in payload:
                return payload["data"]
            return payload
    except Exception:
        return None


def _save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2, default=str)


def _edge_bucket(edge: float) -> str:
    ae = abs(edge)
    if ae < 0.03:
        return "0–3%"
    if ae < 0.06:
        return "3–6%"
    if ae < 0.10:
        return "6–10%"
    if ae < 0.15:
        return "10–15%"
    return "15%+"


# ---------------------------------------------------------------------------
# Core reconciliation
# ---------------------------------------------------------------------------


def reconcile(
    predictions: list[dict] | None,
    schedule: list[dict] | None,
    existing_log: list[dict],
    run_date: str | None = None,
) -> tuple[list[dict], int]:
    """
    Match predictions against completed fixture results.

    Parameters
    ----------
    predictions : yesterday's todays_matches cache (may be None)
    schedule    : full IPL schedule cache (marks played + winner)
    existing_log: current prediction_log records
    run_date    : ISO date string for today's run (default = today UTC)

    Returns
    -------
    (updated_log, n_new_records)
    """
    today = run_date or datetime.now(UTC).strftime("%Y-%m-%d")

    # Resolve completed results by stable event ID. Team-pair joins can
    # silently settle a prediction against a different meeting between teams.
    candidate_results: dict[str, list[dict]] = {}
    for match in schedule or []:
        match_id = str(match.get("match_id") or "").strip()
        team1, team2 = str(match.get("team1") or ""), str(match.get("team2") or "")
        ended = match.get("matchEnded", match.get("played", False))
        if not match_id or not ended:
            continue
        winner = str(match.get("winner") or "").strip()
        if winner not in {team1, team2}:
            status = str(match.get("status") or "").strip()
            for team in (team1, team2):
                if team and status.casefold().startswith(f"{team} won".casefold()):
                    winner = team
                    break
        if winner in {team1, team2}:
            candidate_results.setdefault(match_id, []).append({**match, "winner": winner})

    # Duplicate event IDs are ambiguous and must remain unsettled.
    results_lookup = {
        match_id: matches[0]
        for match_id, matches in candidate_results.items()
        if len(matches) == 1
    }

    # IDs already in the log — skip duplicates
    updated_log = [dict(row) for row in existing_log]
    n_settled = 0
    for row in updated_log:
        if row.get("settled") or row.get("actual_winner"):
            continue
        if row.get("market", "match_winner") != "match_winner":
            continue
        result = results_lookup.get(str(row.get("match_id") or "").strip())
        if not result or not result.get("winner"):
            continue
        actual_winner = result["winner"]
        model_pick = row.get("model_pick")
        if not model_pick:
            p1 = float(row.get("team1_win_prob", 0.5))
            p2 = float(row.get("team2_win_prob", 0.5))
            model_pick = row.get("team1") if p1 >= p2 else row.get("team2")
        row.update(
            {
                "model_pick": model_pick,
                "actual_winner": actual_winner,
                "correct": model_pick == actual_winner,
                "settled": True,
                "settlement_status": "settled",
                "settled_at": today,
                "reconciled_at": today,
                "profit": None,
                "roi_winner": None,
            }
        )
        closing_probability = result.get("closing_implied_probability")
        captured = row.get("captured_implied_probability")
        if closing_probability is not None and captured is not None:
            row["clv"] = round(float(closing_probability) - float(captured), 6)
        n_settled += 1

    logged_ids = {str(r.get("match_id") or "").strip() for r in updated_log if r.get("match_id")}

    new_records = []
    for pred in predictions or []:
        mid = str(pred.get("match_id") or "").strip()
        if not mid or mid in logged_ids:
            continue

        t1 = pred.get("team1", "")
        t2 = pred.get("team2", "")

        # Look up result
        result = results_lookup.get(mid)
        if not result:
            # Persist the forecast before the result exists so it cannot vanish
            # when the daily upcoming-fixture cache is replaced.
            new_records.append({
                "match_id": mid,
                "date": pred.get("date") or today,
                "team1": t1,
                "team2": t2,
                "venue": pred.get("venue", ""),
                "team1_win_prob": pred.get("team1_win_prob"),
                "team2_win_prob": pred.get("team2_win_prob"),
                "predicted_total": pred.get("predicted_total"),
                "dk_total_line": pred.get("dk_total_line"),
                "market": "match_winner",
                "market_status": "disabled",
                "settlement_status": "pending",
                "settled": False,
                "actual_winner": None,
                "reconciled_at": today,
            })
            logged_ids.add(mid)
            continue

        actual_winner = result.get("winner", "")
        if not actual_winner:
            continue

        # Model pick = team with higher win probability
        p1 = pred.get("team1_win_prob", 0.5)
        p2 = pred.get("team2_win_prob", 0.5)
        model_pick = t1 if p1 >= p2 else t2
        model_pick_prob = max(p1, p2)
        correct = model_pick == actual_winner

        # DK edge for the model pick
        dk_key = "dk_implied_prob_team1" if p1 >= p2 else "dk_implied_prob_team2"
        dk_prob = pred.get(dk_key) or 0.5
        edge = round(model_pick_prob - dk_prob, 4)

        # Total runs accuracy
        pred_total = pred.get("predicted_total")
        dk_line = pred.get("dk_total_line")
        actual_tot = result.get("actual_total")  # populated when Cricsheet has the data
        total_direction = None
        total_correct = None
        roi_total = None

        if pred_total is not None and dk_line is not None and actual_tot is not None:
            total_direction = "OVER" if pred_total > dk_line else "UNDER"
            actual_dir = "OVER" if actual_tot > dk_line else "UNDER"
            total_correct = total_direction == actual_dir
            roi_total = None

        roi_winner = None

        record = {
            "match_id": mid,
            "date": pred.get("date") or today,
            "team1": t1,
            "team2": t2,
            "venue": pred.get("venue", ""),
            "model_pick": model_pick,
            "model_pick_prob": round(model_pick_prob, 4),
            "dk_implied": round(dk_prob, 4),
            "edge": edge,
            "edge_bucket": _edge_bucket(edge),
            "actual_winner": actual_winner,
            "correct": correct,
            "predicted_total": pred_total,
            "dk_total_line": dk_line,
            "actual_total": actual_tot,
            "total_direction": total_direction,
            "total_correct": total_correct,
            "roi_winner": roi_winner,
            "roi_total": roi_total,
            "reconciled_at": today,
            "market": "match_winner",
            "market_status": "disabled",
            "settlement_status": "settled",
            "settled": True,
        }
        new_records.append(record)
        logged_ids.add(mid)

    updated_log.extend(new_records)
    # Keep sorted by date ascending
    updated_log.sort(key=lambda r: r.get("date", ""))

    changed = n_settled + len(new_records)
    logger.info("Reconcile: settled/added %d records (log total = %d)", changed, len(updated_log))
    return updated_log, changed


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def run(dry_run: bool = False) -> tuple[list[dict], int]:
    """
    Load caches, reconcile, optionally save.
    Returns (updated_log, n_new_records).
    """
    existing_log = _load_json(LOG_FILE) or []
    predictions = _load_json(CACHE_DIR / "todays_matches.json")
    schedule = _load_json(CACHE_DIR / "schedule.json")

    updated_log, n_new = reconcile(predictions, schedule, existing_log)

    if not dry_run and n_new > 0:
        _save_json(LOG_FILE, updated_log)
        logger.info("Prediction log saved (%d total records)", len(updated_log))

    return updated_log, n_new
