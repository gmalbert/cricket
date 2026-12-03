"""Acceptance tests for the audit, blueprint, and 12-month roadmap."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pandas as pd

from pipeline.ai_preview import generate_match_preview
from pipeline.backtesting import chronological_season_splits, probability_metrics, release_gate, settle_total
from pipeline.data_contracts import CoverageMetadata, forecast_availability, stable_id, validate_deliveries
from pipeline.frontier_models import ball_by_ball_win_probability, competing_risks, resources, toss_scenarios
from pipeline.market_policy import market_policy
from pipeline.matchup_database import build_bvb_matchup_db, get_matchup_edge
from pipeline.prediction_ledger import append_predictions
from pipeline.run_pipeline import build_player_props_output, build_value_bets, step_matchup_edge, step_weather
from pipeline.run_models import _fallback_match_winner, _fallback_totals, predict_player_props
from pipeline.team_elo import build_team_elo
from utils.captain_selector import select_optimal_captain
from utils.dew_factor import compute_dew_factor
from utils.fantasy_optimizer import optimize_dream11_lineup
from utils.toss_analysis import compute_toss_advantage
from utils.venue_batting_position import build_batting_position_venue_matrix
from utils.redaction import redact_sensitive


def test_market_policy_disables_winners_and_kelly_publication():
    assert market_policy("match_winner").status == "disabled"
    assert market_policy("match_winner").staking == "none"
    match = {
        "team1": "A", "team2": "B", "team1_win_prob": 0.7, "team2_win_prob": 0.3,
        "dk_implied_prob_team1": 0.5, "dk_implied_prob_team2": 0.5,
        "draftkings_available": True, "competition": "ipl_male",
    }
    assert build_value_bets([match], [], {"ipl_male": True}) == []


def test_ledger_persists_every_run_even_when_market_is_disabled():
    match = {
        "match_id": "m1", "team1": "A", "team2": "B", "team1_win_prob": 0.6,
        "team2_win_prob": 0.4, "competition": "ipl_male", "format": "T20",
        "model_version": "v2", "odds_timestamp": "2026-08-01T12:00:00Z",
    }
    first = append_predictions([], [match], [], run_id="run-1")
    second = append_predictions(first, [match], [], run_id="run-2")
    assert len(second) == 2
    assert {row["run_id"] for row in second} == {"run-1", "run-2"}
    assert all(row["market_status"] == "disabled" for row in second)


def test_delivery_contract_and_stable_ids():
    assert stable_id("player", "  A  Player ") == stable_id("player", "a player")
    rows = [{
        "match_id": "m1", "innings": 1, "over_no": 0, "ball_no": 1,
        "batter_id": "p1", "bowler_id": "p2", "runs": 1, "wicket_type": None,
        "event_time": "2026-08-01T12:00:00Z", "available_time": "2026-08-01T12:00:01Z", "source": "test",
    }]
    deliveries, errors = validate_deliveries(rows + rows)
    assert len(deliveries) == 1
    assert errors and "duplicate" in errors[0]


def test_abstention_requires_live_or_lineup_coverage():
    coverage = CoverageMetadata(competition="ipl", season="2026", format="T20", fixtures=2)
    decision = forecast_availability(lineup_confirmed=False, coverage=coverage, required_feed="lineup")
    assert decision["decision"] == "abstain"
    live = forecast_availability(lineup_confirmed=True, coverage=coverage, required_feed="ball_by_ball")
    assert live["decision"] == "abstain"


def test_time_forward_splits_do_not_use_future_seasons():
    frame = pd.DataFrame({"season": [2024, 2024, 2025, 2025, 2026], "competition": ["ipl"] * 5})
    splits = chronological_season_splits(frame)
    assert len(splits) == 2
    for train, test in splits:
        assert frame.loc[train, "season"].max() < frame.loc[test, "season"].min()


def test_probability_metrics_and_release_gate_require_real_evidence():
    metrics = probability_metrics([1, 0], [0.8, 0.2])
    assert metrics["brier"] == 0.04
    records = [{"settled": True, "season": "2026", "profit": 1, "clv": 0.01}]
    gate = release_gate(records)
    assert gate["passed"] is False
    assert any("two forward seasons" in reason for reason in gate["reasons"])
    assert any("timestamped odds" in reason for reason in gate["reasons"])


def test_total_settlement_handles_pushes_and_missing_prices():
    assert settle_total({"line": 170, "direction": "OVER", "decimal_odds": 1.91}, 170)["status"] == "push"
    won = settle_total({"line": 170, "direction": "OVER"}, 180)
    assert won == {"status": "won", "profit": None}


def test_live_resources_risks_and_toss_scenarios_are_bounded():
    assert resources(10, 5, 20)["phase"] == 0.5
    probability = ball_by_ball_win_probability({"innings": 2, "over": 15, "score": 140, "wickets": 4, "target": 171, "format": "T20"})
    assert 0 <= probability <= 1
    risks = competing_risks(rain=0.2, abandonment=0.1, injury=0.05, dls=0.15)
    assert abs(sum(risks.values()) - 1) < 1e-5
    scenarios = toss_scenarios(0.5, format_name="Test", pitch_degradation=0.5, dew_multiplier=1.0)
    assert scenarios[0].team1_probability > scenarios[1].team1_probability


def test_matchup_database_displays_shrinkage():
    frame = pd.DataFrame([
        {"batter": "Bat", "bowler": "Bowl", "batsman_runs": runs, "player_dismissed": None, "wides": 0}
        for runs in [6, 6, 6, 0, 0, 0]
    ])
    database = build_bvb_matchup_db(frame)
    edge = get_matchup_edge("Bat", "Bowl", database)
    assert edge["has_data"]
    assert edge["sample_weight"] < 0.3
    assert edge["sample_tier"] == "limited"


def test_player_props_never_fabricate_market_lines():
    prop = {"match_id": "m", "player": "P", "team": "A", "role": "Batter", "projection": 30, "lineup_confirmed": False}
    output = build_player_props_output([prop], [], [])
    assert output[0]["dk_line"] is None
    assert output[0]["confidence"] == "Unavailable"


def test_model_fallbacks_do_not_invent_history_or_player_baselines():
    match = {"match_id": "m", "team1": "A", "team2": "B"}
    winner = _fallback_match_winner([match])[0]
    total = _fallback_totals([match])[0]
    prop = predict_player_props([{"match_id": "m", "player": "P", "role": "Batter"}])[0]
    assert winner["team1_win_prob"] == 0.5
    assert winner["abstention_reason"]
    assert total["predicted_total"] is None
    assert prop["projection"] is None


def test_team_elo_is_chronological_and_format_aware():
    frame = pd.DataFrame([
        {"match_id": "1", "match_date": "2025-01-01", "team1": "A", "team2": "B", "winner": "A", "format": "T20", "season": 2025},
        {"match_id": "2", "match_date": "2026-01-01", "team1": "A", "team2": "B", "winner": "B", "format": "T20", "season": 2026},
    ])
    elo = build_team_elo(frame)
    assert list(elo["match_id"]) == ["1", "2"]
    assert elo.iloc[0]["home_elo_post"] > elo.iloc[0]["home_elo_pre"]


def test_fantasy_and_captain_optimizers_respect_constraints():
    players = pd.DataFrame([
        {"player": f"P{i}", "role": role, "credits": 8, "proj_pts": 100 - i, "team": "A" if i % 2 else "B"}
        for i, role in enumerate(["WK", "BAT", "BAT", "BAT", "AR", "AR", "BOWL", "BOWL", "BOWL", "BAT", "BOWL", "WK"])
    ])
    lineup = optimize_dream11_lineup(players)
    assert len(lineup) == 11
    assert lineup["credits"].sum() <= 100
    pairs = select_optimal_captain(lineup, n_lineups=2)
    assert pairs and pairs[0]["captain"] != pairs[0]["vc"]


def test_venue_position_is_based_on_batter_entry_not_delivery_count():
    frame = pd.DataFrame([
        {"match_id": "m", "innings": 1, "venue": "V", "batting_team": "A", "batter": batter, "over_num": over, "ball": ball, "batsman_runs": 1}
        for over, ball, batter in [(0, 1, "P1"), (0, 2, "P1"), (0, 3, "P2"), (0, 4, "P2")]
    ])
    matrix = build_batting_position_venue_matrix(frame)
    assert set(matrix["batting_position"]) == {1, 2}


def test_toss_advantage_uses_shrinkage():
    frame = pd.DataFrame([
        {"venue": "V", "toss_decision": "bat", "won": True},
        {"venue": "V", "toss_decision": "field", "won": False},
    ])
    result = compute_toss_advantage(frame).iloc[0]
    assert 0.5 < result["bat_first_win_rate"] < 1.0


def test_dew_factor_requires_an_evening_start():
    assert compute_dew_factor("2026-08-01T14:00:00", 90, "Eden Gardens") == 1.0
    assert compute_dew_factor("2026-08-01T20:00:00", 90, "Eden Gardens") > 1.0


def test_opencode_preview_falls_back_without_live_call(monkeypatch):
    monkeypatch.delenv("OPENCODE_API_KEY", raising=False)
    preview = generate_match_preview({"team1": "A", "team2": "B", "format": "T20"})
    assert preview["provider"] == "deterministic"
    assert "Winner betting is disabled" in preview["text"]


def test_opencode_preview_uses_opencode_key_and_responses_endpoint(monkeypatch):
    monkeypatch.setenv("OPENCODE_API_KEY", "test-opencode-key")
    monkeypatch.delenv("OPENCODE_API_URL", raising=False)
    monkeypatch.delenv("OPENCODE_MODEL", raising=False)
    captured = {}

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"output_text": "Evidence-only preview"}

    def request(url, **kwargs):
        captured.update({"url": url, **kwargs})
        return Response()

    preview = generate_match_preview(
        {"team1": "A", "team2": "B", "format": "T20"},
        request_fn=request,
        use_provider=True,
    )
    assert preview["provider"] == "opencode_zen"
    assert captured["url"] == "https://opencode.ai/zen/v1/responses"
    assert captured["headers"]["Authorization"] == "Bearer test-opencode-key"
    assert captured["json"]["model"] == "gpt-5.6-terra"


def test_matchup_performance_never_falls_back_to_synthetic_roi():
    report = step_matchup_edge([])
    assert report["total_bets_analysed"] == 0
    assert report["matchups"] == []
    assert report["status"] == "insufficient_real_price_history"


def test_weather_abstains_immediately_without_fixtures():
    assert step_weather([]) == {}


def test_api_keys_are_redacted_from_request_errors(monkeypatch):
    monkeypatch.setenv("ODDS_API_KEY", "secret-value-123")
    message = "GET https://example.test/odds?apiKey=secret-value-123&market=h2h Authorization: Bearer secret-value-123"
    redacted = redact_sensitive(message)
    assert "secret-value-123" not in redacted
    assert redacted.count("[REDACTED]") >= 2
