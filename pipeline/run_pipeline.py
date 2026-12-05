"""
Main nightly pipeline orchestrator for Wicket Oracle.

Run order:
  1. fetch_cricsheet   → team form, player stats, venue stats
  2. fetch_fixtures    → today's IPL fixtures (CricketData.org)
  3. fetch_odds        → DraftKings implied probabilities (The Odds API)
  4. fetch_weather     → venue weather (Open-Meteo, free)
  5. feature_engineering → match + player feature vectors
  6. run_models        → win probabilities, totals, player props
  7. monte_carlo       → playoff probabilities (10,000 simulations)
  8. Save all results  → cache/*.json (atomically with run manifest)

All outputs are written to cache/ so Streamlit pages load instantly
without re-running the pipeline on every user visit.

Usage:
    python -m pipeline.run_pipeline
    python -m pipeline.run_pipeline --skip-cricsheet   (skip re-download if fresh)
    python -m pipeline.run_pipeline --dry-run          (no writes)
"""

import argparse
import json
import logging
import sys
import traceback
from datetime import UTC, datetime
from pathlib import Path

from pipeline.run_manager import PipelineRun
from utils.redaction import redact_sensitive

logger = logging.getLogger(__name__)

CACHE_DIR = Path(__file__).parent.parent / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _append_odds_history(current: list[dict]) -> list[dict]:
    """Keep an auditable, deduplicated price observation for every event."""
    path = CACHE_DIR / "odds_history.json"
    try:
        with open(path) as handle:
            content = json.load(handle)
            # Handle metadata wrapper
            if isinstance(content, dict) and "data" in content:
                history = content["data"]
            else:
                history = content
    except (FileNotFoundError, json.JSONDecodeError):
        history = []
    observed_at = datetime.now(UTC).isoformat()
    for row in current:
        record = dict(row)
        record["observed_at"] = observed_at
        history.append(record)
    # Keep the full event trail, but collapse exact duplicate observations from
    # retries of the same nightly run.
    deduped = {}
    for row in history:
        key = (
            row.get("event_id"),
            row.get("competition"),
            row.get("odds_timestamp"),
            row.get("dk_odds_team1"),
            row.get("dk_odds_team2"),
        )
        deduped[key] = row
    return list(deduped.values())


def _cricsheet_is_fresh(max_age_hours: int = 24 * 90) -> bool:
    parquet = CACHE_DIR / "raw" / "ipl_ball_by_ball.parquet"
    if not parquet.exists():
        return False
    age = (datetime.now().timestamp() - parquet.stat().st_mtime) / 3600
    return age < max_age_hours


def step_cricsheet(skip: bool = False) -> dict:
    from pipeline.competitions import enabled_competitions
    from pipeline.fetch_cricsheet import run as cricsheet_run
    from pipeline.fetch_cricsheet import run_competition

    if skip and _cricsheet_is_fresh():
        logger.info("IPL Cricsheet data is fresh — skipping IPL re-download")
        import pandas as pd

        from pipeline.fetch_cricsheet import compute_player_stats, compute_team_form, compute_venue_stats

        bbb = pd.read_parquet(CACHE_DIR / "raw" / "ipl_ball_by_ball.parquet")
        result = {
            "team_form": compute_team_form(bbb),
            "player_stats": compute_player_stats(bbb),
            "venue_stats": compute_venue_stats(bbb),
            "historical_coverage": {
                "ipl_male": {
                    "completed_matches": int(bbb["match_id"].nunique()) if "match_id" in bbb else 0,
                    "ready": True,
                }
            },
        }
    else:
        result = cricsheet_run()
        # The IPL-specific loader returns one coverage record, while the
        # competition-aware pipeline consumes a slug-keyed mapping.
        coverage = result.get("historical_coverage", {})
        if isinstance(coverage, dict) and "competition" in coverage:
            result["historical_coverage"] = {"ipl_male": coverage}
    # Every enabled competition gets an independent namespaced historical
    # archive and coverage result. Aggregates can be shared by the feature
    # layer, while the publish gate remains competition-specific.
    for competition in enabled_competitions():
        if competition.slug == "ipl_male":
            continue
        try:
            historical = run_competition(competition)
            result["team_form"].update(historical["team_form"])
            result["player_stats"]["batters"].update(historical["player_stats"].get("batters", {}))
            result["player_stats"]["bowlers"].update(historical["player_stats"].get("bowlers", {}))
            result["venue_stats"].update(historical["venue_stats"])
            result.setdefault("historical_coverage", {})[competition.slug] = historical["historical_coverage"]
        except Exception as exc:
            logger.warning("Historical load failed for %s: %s", competition.slug, exc)
            result.setdefault("historical_coverage", {})[competition.slug] = {
                "competition": competition.slug,
                "dataset": competition.historical_dataset,
                "seasons": [],
                "completed_matches": 0,
                "ready": False,
                "error": str(exc),
            }
    return result


def step_rivalries() -> dict:
    """Build descriptive historical batter-versus-bowler records from local raw data."""
    import pandas as pd

    from pipeline.build_rivalries import build_rivalries
    from utils.data import TEAM_PLAYERS

    raw_path = CACHE_DIR / "raw" / "ipl_ball_by_ball.parquet"
    if not raw_path.exists():
        return {
            "schema_version": 1,
            "rivalries": [],
            "error": "Raw Cricsheet cache unavailable",
        }
    try:
        return build_rivalries(pd.read_parquet(raw_path), rosters=TEAM_PLAYERS)
    except Exception as exc:
        logger.exception("Rivalry aggregation failed")
        return {"schema_version": 1, "rivalries": [], "error": str(exc)}


def step_match_hubs(matches, props, team_form, venue_stats, rivalries) -> dict:
    """Compose fixture-specific evidence from existing in-memory pipeline output."""
    from pipeline.build_match_hubs import build_match_hubs
    from utils.data import TEAM_PLAYERS

    return build_match_hubs(matches, props, team_form, venue_stats, rivalries, TEAM_PLAYERS)


def step_shot_locations() -> dict:
    """Emit an explicit cache state until a licensed location provider is approved."""
    from pipeline.shot_locations import empty_shot_locations

    return empty_shot_locations()


def step_fixtures() -> list[dict]:
    try:
        from pipeline.fetch_fixtures import run as fixtures_run

        return fixtures_run()
    except OSError as e:
        logger.warning("Fixtures fetch unavailable: %s — using empty fixture list", redact_sensitive(e))
        return []
    except Exception as e:
        logger.error("Fixtures fetch failed: %s", redact_sensitive(e))
        return []


def step_odds() -> list[dict]:
    try:
        from pipeline.fetch_odds import run as odds_run

        return odds_run()
    except OSError as e:
        logger.warning("Odds fetch unavailable: %s — win probabilities will rely on model only", redact_sensitive(e))
        return []
    except Exception as e:
        logger.error("Odds fetch failed: %s", redact_sensitive(e))
        return []


def step_weather(fixtures: list[dict]) -> dict:
    if not fixtures:
        logger.info("No fixtures available; weather fetch abstains")
        return {}
    from pipeline.fetch_weather import run as weather_run

    venues = list({f.get("venue") for f in fixtures if f.get("venue")}) or None
    return weather_run(venues)


def step_availability() -> dict:
    """Poll the configured availability source and retain timestamped evidence."""
    from pipeline.availability_tracker import scrape_espncricinfo_injuries

    try:
        records = scrape_espncricinfo_injuries()
        return {
            "records": records,
            "status": "reported_updates" if records else "no_reported_updates",
            "checked_at": datetime.now(UTC).isoformat(),
            "source": "ESPNcricinfo",
        }
    except Exception as exc:
        return {
            "records": [],
            "status": "source_unavailable",
            "checked_at": datetime.now(UTC).isoformat(),
            "source": "ESPNcricinfo",
            "error": redact_sensitive(exc),
        }


def step_features(fixtures, team_form, venue_stats, weather, odds, player_stats=None) -> tuple[list, list]:
    from pipeline.feature_engineering import build_match_features, build_player_features

    match_features = build_match_features(
        fixtures=fixtures,
        team_form=team_form,
        venue_stats=venue_stats,
        weather=weather,
        odds=odds,
    )
    player_features = build_player_features(
        fixtures=fixtures,
        player_stats=player_stats or {"batters": {}, "bowlers": {}},
        match_features=match_features,
    )
    return match_features, player_features


def step_models(match_features, player_features) -> tuple[list, list, list]:
    from pipeline.run_models import predict_first_innings_total, predict_match_winner, predict_player_props

    return (
        predict_match_winner(match_features),
        predict_first_innings_total(match_features),
        predict_player_props(player_features),
    )


def merge_match_predictions(winner_preds, totals_preds, odds) -> list[dict]:
    """Combine h2h probabilities and DraftKings odds into final match dicts."""
    from pipeline.fetch_odds import match_odds_for_fixture

    matches = []
    totals_by_match = {row.get("match_id"): row for row in totals_preds}
    for m in winner_preds:
        mid = m["match_id"]
        dk = match_odds_for_fixture(m, odds) or {}
        total = totals_by_match.get(mid, {})

        matches.append(
            {
                "match_id": mid,
                "team1": m["team1"],
                "team2": m["team2"],
                "venue": m.get("venue", ""),
                "time": m.get("time", ""),
                "toss_winner": m.get("toss_winner"),
                "toss_decision": m.get("toss_decision"),
                "competition": m.get("competition", "ipl_male"),
                "competition_name": m.get("competition_name", "Indian Premier League"),
                "format": m.get("format", "T20"),
                "gender": m.get("gender", "male"),
                "model_version": "hierarchical-point-in-time-v2",
                "forecast_horizon": m.get("forecast_horizon", "pre_toss"),
                "lineup_confirmed": bool(m.get("lineup_confirmed")),
                "toss_scenarios": m.get("toss_scenarios", []),
                "training_coverage": m.get("training_coverage", {}),
                "season": m.get("season"),
                "rain_dls": m.get("rain_dls"),
                "debutant_state": m.get("debutant_state"),
                "venue_context": m.get("venue_context"),
                "coverage_tier": m.get("coverage_tier"),
                "team1_win_prob": m["team1_win_prob"],
                "team2_win_prob": m["team2_win_prob"],
                "dk_implied_prob_team1": dk.get("dk_implied_prob_team1"),
                "dk_implied_prob_team2": dk.get("dk_implied_prob_team2"),
                "edge_team1": round(m["team1_win_prob"] - dk["dk_implied_prob_team1"], 4)
                if dk.get("dk_implied_prob_team1") is not None
                else None,
                "edge_team2": round(m["team2_win_prob"] - dk["dk_implied_prob_team2"], 4)
                if dk.get("dk_implied_prob_team2") is not None
                else None,
                "dk_odds_team1": dk.get("dk_odds_team1"),
                "dk_odds_team2": dk.get("dk_odds_team2"),
                "odds_timestamp": dk.get("odds_timestamp"),
                "odds_event_id": dk.get("event_id"),
                "odds_bookmaker": dk.get("bookmaker"),
                "odds_market": dk.get("market", "h2h"),
                "first_observed_price_team1": dk.get("first_observed_price_team1"),
                "first_observed_price_team2": dk.get("first_observed_price_team2"),
                "closing_price_team1": dk.get("closing_price_team1"),
                "closing_price_team2": dk.get("closing_price_team2"),
                "draftkings_available": dk.get("event_status") == "draftkings_available",
                "temperature": m.get("temperature"),
                "humidity": m.get("humidity"),
                "dewpoint": m.get("dewpoint"),
                "windspeed": m.get("windspeed"),
                "dew_flag": m.get("dew_flag", False),
                "dew_factor": m.get("dew_factor", 1.0),
                "weather_source_status": m.get("weather_source_status", "unavailable"),
                "weather_risk": m.get("weather_risk", {}),
                "competing_risks": m.get("competing_risks", {}),
                "in_play_abstain": bool(m.get("in_play_abstain", True)),
                "ground_dimensions": m.get("ground_dimensions", {}),
                "team1_rest_hours": m.get("team1_rest_hours"),
                "team1_travel_km": m.get("team1_travel_km"),
                "team2_rest_hours": m.get("team2_rest_hours"),
                "team2_travel_km": m.get("team2_travel_km"),
                "pitch_type": m.get("pitch_type", "neutral"),
                "predicted_first_innings": total.get("predicted_first_innings"),
                "predicted_total": total.get("predicted_total"),
                "dk_total_line": dk.get("dk_total_line"),
                "dk_total_odds": dk.get("dk_total_odds"),
                "total_odds_timestamp": dk.get("total_odds_timestamp"),
                "winner_market_status": "disabled",
                "totals_market_status": "research_only",
            }
        )
    return matches


def build_player_props_output(props_preds, matches, odds) -> list[dict]:
    """Merge player projections with DK lines to produce final props dicts."""

    props = []
    for pf in props_preds:
        mid = pf.get("match_id", "")
        next((m for m in matches if m["match_id"] == mid), {})

        proj = pf.get("projection")
        market = "Runs Scored" if pf["role"] == "Batter" else "Wickets Taken"
        dk_line = pf.get("dk_line")
        edge = round(float(proj) - float(dk_line), 2) if proj is not None and dk_line is not None else None
        confidence = "Unavailable" if not pf.get("lineup_confirmed") or dk_line is None or proj is None else "Research"
        reasons = []
        if not pf.get("lineup_confirmed"):
            reasons.append("confirmed XI required")
        if dk_line is None:
            reasons.append("timestamped prop line required")
        if proj is None:
            reasons.append(pf.get("abstention_reason") or "projection unavailable")

        props.append(
            {
                "match_id": mid,
                "player": pf["player"],
                "team": pf["team"],
                "role": pf["role"],
                "market": market,
                "projection": round(float(proj), 1) if proj is not None else None,
                "dk_line": dk_line,
                "edge": edge,
                "confidence": confidence,
                "recommendation": ("OVER" if edge > 0 else "UNDER") if edge is not None else None,
                "market_status": "unavailable",
                "abstention_reason": "; ".join(reasons) if reasons else None,
                "forecast_horizon": pf.get("forecast_horizon", "pre_lineup"),
                "lineup_confirmed": bool(pf.get("lineup_confirmed")),
            }
        )
    return props


def build_value_bets(matches, props, model_ready_by_competition: dict | None = None) -> list[dict]:
    """Return release-gated bets. The current audit disables all markets."""
    return []


def step_monte_carlo(standings: list[dict], schedule: list[dict]) -> dict:
    from pipeline.monte_carlo import run as mc_run

    if not standings:
        return {
            "n_simulations": 0,
            "team_results": [],
            "match_importance": [],
            "remaining_matches": 0,
            "error": "Live standings data is unavailable.",
        }
    return mc_run(standings, schedule)


def step_matchup_edge(prediction_log: list[dict]) -> dict:
    """Aggregate only settled, real-price records; never synthesize ROI."""
    priced = [
        row
        for row in prediction_log
        if row.get("settled")
        and row.get("market") == "match_winner"
        and row.get("profit") is not None
        and row.get("odds_timestamp")
    ]
    return {
        "schema_version": 2,
        "source": "settled_prediction_ledger",
        "matchups": [],
        "venues": [],
        "edge_buckets": [],
        "rolling_profit": [],
        "seasons": sorted({str(row["season"]) for row in priced if row.get("season") is not None}),
        "total_bets_analysed": len(priced),
        "status": "ready" if priced else "insufficient_real_price_history",
        "message": None if priced else "No settled forecasts with timestamped real prices are available.",
    }


def step_reconcile(dry_run: bool = False) -> tuple[list, int]:
    """Reconcile yesterday's predictions against actual results."""
    from pipeline.reconcile_predictions import run as recon_run

    return recon_run(dry_run=dry_run)


def run(skip_cricsheet: bool = False, dry_run: bool = False) -> dict:
    logger.info("=" * 60)
    logger.info("Wicket Oracle nightly pipeline starting — %s", datetime.now(UTC).isoformat())
    logger.info("=" * 60)

    # Use PipelineRun context manager for atomic cache publication
    with PipelineRun(skip_cricsheet=skip_cricsheet, dry_run=dry_run) as pipeline_run:
        errors = {}

        logger.info("[0/8] Reconciling yesterday's predictions...")
        try:
            prediction_log, n_new = step_reconcile(dry_run=dry_run)
            logger.info("Reconciled %d new match results (log total=%d)", n_new, len(prediction_log))
            pipeline_run.add_count("prediction_log_records", len(prediction_log))
            pipeline_run.add_count("new_settlements", n_new)
        except Exception as e:
            logger.error("Reconciliation failed: %s", e)
            errors["reconcile"] = str(e)
            pipeline_run.add_error("reconcile", {"error": str(e)})
            prediction_log = []

        logger.info("[1/8] Fetching Cricsheet data...")
        try:
            cricsheet = step_cricsheet(skip=skip_cricsheet)
            team_form = cricsheet["team_form"]
            player_stats = cricsheet["player_stats"]
            venue_stats = cricsheet["venue_stats"]
            historical_coverage = cricsheet.get("historical_coverage", {})
            pipeline_run.add_count("historical_competitions", len(historical_coverage))
        except Exception as e:
            logger.error("Cricsheet step failed: %s\n%s", e, traceback.format_exc())
            errors["cricsheet"] = str(e)
            pipeline_run.add_error("cricsheet", {"error": str(e), "traceback": traceback.format_exc()})
            team_form = {}
            player_stats = {"batters": {}, "bowlers": {}}
            venue_stats = {}
            historical_coverage = {}

        logger.info("[1b/8] Building historical batter-bowler rivalries...")
        rivalries = step_rivalries()
        pipeline_run.add_count("rivalry_records", len(rivalries.get("rivalries", [])))

        logger.info("[2/7] Fetching fixtures...")
        fixtures = step_fixtures()
        pipeline_run.add_count("fixtures_fetched", len(fixtures))

        logger.info("[3/7] Fetching odds...")
        odds = step_odds()
        pipeline_run.add_count("odds_events", len(odds))
        try:
            from pipeline.fetch_fixtures import add_odds_provisional_fixtures

            fixtures = add_odds_provisional_fixtures(fixtures, odds)
            logger.info("Fixture set after odds reconciliation: %d", len(fixtures))
            pipeline_run.add_count("fixtures_after_odds", len(fixtures))
        except Exception as e:
            logger.warning("Could not reconcile odds events into provisional fixtures: %s", e)
            pipeline_run.add_warning("fixtures", "Could not reconcile odds events")

        logger.info("[4/7] Fetching weather...")
        try:
            weather = step_weather(fixtures)
        except Exception as e:
            logger.error("Weather step failed: %s", e)
            errors["weather"] = str(e)
            pipeline_run.add_error("weather", {"error": str(e)})
            weather = {}

        logger.info("[5/7] Building features...")
        try:
            match_features, player_features = step_features(
                fixtures, team_form, venue_stats, weather, odds, player_stats
            )
            pipeline_run.add_count("match_features", len(match_features))
            pipeline_run.add_count("player_features", len(player_features))
        except Exception as e:
            logger.error("Feature engineering failed: %s\n%s", e, traceback.format_exc())
            errors["features"] = str(e)
            pipeline_run.add_error("features", {"error": str(e), "traceback": traceback.format_exc()})
            match_features = []
            player_features = []

        logger.info("[6/7] Running models...")
        try:
            winner_preds, totals_preds, props_preds = step_models(match_features, player_features)
        except Exception as e:
            logger.error("Model step failed: %s\n%s", e, traceback.format_exc())
            errors["models"] = str(e)
            pipeline_run.add_error("models", {"error": str(e), "traceback": traceback.format_exc()})
            winner_preds = match_features
            totals_preds = match_features
            props_preds = player_features

        matches_out = merge_match_predictions(winner_preds, totals_preds, odds)
        props_out = build_player_props_output(props_preds, matches_out, odds)
        model_ready_by_competition = {
            # The current trained artifact is IPL T20-specific. Historical
            # coverage alone does not authorize publishing ODI, women's, or
            # other competition picks until those models are validated.
            slug: slug == "ipl_male" and bool(coverage.get("ready"))
            for slug, coverage in historical_coverage.items()
        }
        value_bets = build_value_bets(matches_out, props_out, model_ready_by_competition)

        # Persist every point-in-time forecast, including disabled and
        # research-only markets, so live accountability never depends on a bet
        # making the published shortlist.
        from pipeline.prediction_ledger import append_predictions

        prediction_log = append_predictions(
            prediction_log,
            matches_out,
            props_out,
            run_id=pipeline_run.run_id,
        )

        pipeline_run.add_count("matches_predicted", len(matches_out))
        pipeline_run.add_count("player_props", len(props_out))
        pipeline_run.add_count("value_bets", len(value_bets))

        from pipeline.coverage import build_status_report

        bets_by_competition = {}
        for bet in value_bets:
            match_label = bet.get("match", "")
            competition = next(
                (
                    m.get("competition", "ipl_male")
                    for m in matches_out
                    if f"{m.get('team1')} vs {m.get('team2')}" == match_label
                ),
                "ipl_male",
            )
            bets_by_competition[competition] = bets_by_competition.get(competition, 0) + 1
        status_report = build_status_report(
            fixtures,
            odds,
            historical_coverage,
            model_ready_by_competition=model_ready_by_competition,
            bets_by_competition=bets_by_competition,
            errors=errors,
        )

        team_form_serializable = {
            k: [{kk: str(vv) if hasattr(vv, "isoformat") else vv for kk, vv in row.items()} for row in v]
            for k, v in team_form.items()
        }

        logger.info("[6b/8] Building fixture-specific Match Hubs...")
        try:
            match_hubs = step_match_hubs(matches_out, props_out, team_form_serializable, venue_stats, rivalries)
            pipeline_run.add_count("match_hubs", len(match_hubs.get("matches", {})))
        except Exception as e:
            logger.error("Match Hub build failed: %s", e)
            errors["match_hubs"] = str(e)
            pipeline_run.add_error("match_hubs", {"error": str(e)})
            match_hubs = {"schema_version": 1, "matches": {}, "error": str(e)}
        shot_locations = step_shot_locations()

        logger.info("[6c/8] Building advanced research analytics and previews...")
        from pipeline.advanced_analytics import build_advanced_analytics
        from pipeline.ai_preview import generate_match_previews
        from pipeline.fetch_cricsheet import download_ipl_match_info
        from pipeline.frontier_models import chase_trajectory
        from pipeline.fetch_live_cricket import fetch_live_cricket
        from pipeline.market_policy import policy_manifest
        from pipeline.model_health import evaluate_health

        match_info = download_ipl_match_info()
        advanced_analytics = build_advanced_analytics(
            CACHE_DIR / "raw" / "ipl_ball_by_ball.parquet",
            player_stats,
            format_overs=20,
            match_info=match_info,
        )
        match_previews = generate_match_previews(matches_out)
        live_probability = {}
        for fixture in fixtures:
            states = fixture.get("live_states") or []
            if states:
                live_probability[str(fixture.get("match_id"))] = chase_trajectory(states)
        if fixtures:
            try:
                live_scoreboard = fetch_live_cricket()
            except Exception as exc:
                live_scoreboard = {"events": [], "error": str(exc)}
        else:
            live_scoreboard = {"events": [], "status": "no_fixtures"}
        data_coverage = {
            "competitions": historical_coverage,
            "fixtures": len(fixtures),
            "odds_events": len(odds),
            "predictions_logged": len(prediction_log),
            "abstention_supported": True,
        }
        model_health = evaluate_health(matches_out, prediction_log, stale=False)
        availability = (
            step_availability()
            if fixtures
            else {
                "records": [],
                "status": "no_fixtures",
                "checked_at": datetime.now(UTC).isoformat(),
                "source": "ESPNcricinfo",
            }
        )

        # Standings and schedule must come from the live fixture provider.  Do
        # not substitute simulated IPL data in production when the provider
        # has not returned a standings-capable payload.
        points_table = []
        full_schedule = fixtures

        logger.info("[7/8] Running Monte Carlo playoff simulation...")
        try:
            mc_result = step_monte_carlo(points_table, full_schedule)
            pipeline_run.add_count("monte_carlo_sims", mc_result.get("n_simulations", 0))
        except Exception as e:
            logger.error("Monte Carlo step failed: %s\n%s", e, traceback.format_exc())
            errors["monte_carlo"] = str(e)
            pipeline_run.add_error("monte_carlo", {"error": str(e), "traceback": traceback.format_exc()})
            mc_result = {}

        logger.info("[8/8] Computing H2H matchup edge history...")
        try:
            edge_history = step_matchup_edge(prediction_log)
            pipeline_run.add_count("matchup_bets_analysed", edge_history.get("total_bets_analysed", 0))
        except Exception as e:
            logger.error("Matchup edge step failed: %s\n%s", e, traceback.format_exc())
            errors["matchup_edge"] = str(e)
            pipeline_run.add_error("matchup_edge", {"error": str(e), "traceback": traceback.format_exc()})
            edge_history = {}

        # Save all outputs to run directory with metadata
        logger.info("Writing outputs to run directory...")

        # Helper to write with metadata
        def write_with_meta(key: str, data):
            wrapped = {
                "generated_at": datetime.now(UTC).isoformat(),
                "source_run_id": pipeline_run.run_id,
                "source_status": "ready" if not errors else "partial",
                "schema_version": 1,
                "is_mock": False,
                "data": data,
            }
            pipeline_run.write_output(key, wrapped)

        write_with_meta("todays_matches", matches_out)
        write_with_meta("player_props", props_out)
        write_with_meta("team_form", team_form_serializable)
        write_with_meta("player_stats", player_stats)
        write_with_meta("venue_stats", venue_stats)
        write_with_meta("value_bets", value_bets)
        write_with_meta("competition_status", status_report)
        write_with_meta("odds_history", _append_odds_history(odds))
        write_with_meta("playoff_probabilities", mc_result)
        write_with_meta("matchup_edge_history", edge_history)
        write_with_meta("schedule", full_schedule)
        write_with_meta("points_table", points_table)
        write_with_meta("rivalries", rivalries)
        write_with_meta("match_hubs", match_hubs)
        write_with_meta("shot_locations", shot_locations)
        write_with_meta("advanced_analytics", advanced_analytics)
        write_with_meta("availability", availability)
        write_with_meta("data_coverage", data_coverage)
        write_with_meta("leaderboards", advanced_analytics.get("leaderboards", {}))
        write_with_meta("live_win_probability", live_probability)
        write_with_meta("live_scoreboard", live_scoreboard)
        write_with_meta("market_policy", policy_manifest())
        write_with_meta("match_previews", match_previews)
        write_with_meta("model_health", model_health)
        write_with_meta("stadium_finals", advanced_analytics.get("stadium_finals", []))
        write_with_meta("prediction_log", prediction_log)

        last_updated = {
            "timestamp": datetime.now(UTC).isoformat(),
            "run_id": pipeline_run.run_id,
            "matches_count": len(matches_out),
            "props_count": len(props_out),
            "value_bets_count": len(value_bets),
            "monte_carlo_sims": mc_result.get("n_simulations", 0),
            "matchup_bets_analysed": edge_history.get("total_bets_analysed", 0),
            "prediction_log_records": len(prediction_log),
            "rivalry_records": len(rivalries.get("rivalries", [])),
            "match_hubs_count": len(match_hubs.get("matches", {})),
            "advanced_analytics_errors": advanced_analytics.get("errors", []),
            "market_policy": policy_manifest(),
            "model_health": model_health.get("status"),
            "errors": errors,
            "competition_status": status_report,
        }
        write_with_meta("last_updated", last_updated)

        logger.info("All outputs written to run directory: %s", pipeline_run.run_dir)

        # Determine if run was successful
        # Success = we have at least some predictions OR valid status report
        has_predictions = len(matches_out) > 0 or len(value_bets) > 0
        has_valid_status = status_report and len(status_report.get("competitions", [])) > 0

        if has_predictions or has_valid_status:
            # Validate required outputs exist
            required_outputs = ["todays_matches", "value_bets", "competition_status", "last_updated"]
            if pipeline_run.validate_outputs(required_outputs):
                pipeline_run.mark_success()
                logger.info("Pipeline run marked as successful")
            else:
                logger.warning("Pipeline run validation failed - missing required outputs")
        else:
            logger.warning("Pipeline run produced no predictions and no valid status - not marking as successful")

        # The context manager will save manifest and promote to production if successful

        logger.info("Pipeline complete.")
        return {
            "run_id": pipeline_run.run_id,
            "matches": matches_out,
            "props": props_out,
            "value_bets": value_bets,
            "playoff_probabilities": mc_result,
            "matchup_edge_history": edge_history,
            "prediction_log": prediction_log,
            "advanced_analytics": advanced_analytics,
            "match_previews": match_previews,
            "model_health": model_health,
            "errors": errors,
            "competition_status": status_report,
        }


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    parser = argparse.ArgumentParser(description="Wicket Oracle nightly data pipeline")
    parser.add_argument(
        "--skip-cricsheet", action="store_true", help="Skip re-downloading Cricsheet if data is fresh (<23h old)"
    )
    parser.add_argument("--dry-run", action="store_true", help="Run pipeline but do not write cache files")
    args = parser.parse_args()
    result = run(skip_cricsheet=args.skip_cricsheet, dry_run=args.dry_run)
    if result["errors"]:
        logger.warning("Pipeline completed with errors: %s", result["errors"])
        sys.exit(1)
    sys.exit(0)
