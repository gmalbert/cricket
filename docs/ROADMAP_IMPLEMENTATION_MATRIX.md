# Roadmap implementation matrix

This matrix maps the audit, frontier blueprint, and all 22 roadmap features to production code. A feature marked research-only is implemented and visible but intentionally cannot publish a wager.

| Requirement | Implementation | Product/cache surface |
|---|---|---|
| Audit market policy | `pipeline/market_policy.py`, `pipeline/model_validation.py` | Market Release Gates |
| Point-in-time ledger and reconciliation | `pipeline/prediction_ledger.py`, `pipeline/reconcile_predictions.py` | `prediction_log.json` |
| No synthetic evaluation or missing-data baselines | `pipeline/run_models.py`, `pipeline/fetch_weather.py`, `pages_app/model_performance.py` | Explicit abstention/unavailable states |
| Forward validation, Brier decomposition, log loss, CRPS, CLV, intervals | `pipeline/backtesting.py` | Model Health |
| Stable IDs, delivery contract, coverage, abstention | `pipeline/data_contracts.py` | Health & Coverage |
| Hierarchical format/role primitives | `pipeline/frontier_models.py`, `pipeline/feature_engineering.py` | Match cards and Match Hub |
| Ball probability, trajectory bands, DLS | `pipeline/ball_outcome_model.py`, `pipeline/fetch_live_cricket.py` | Live Win Probability |
| Pitch degradation, toss and XI scenarios | `utils/pitch_profiles.py`, `pipeline/frontier_models.py` | Match cards and Match Hub |
| Rain/abandonment/injury/DLS competing risks | `pipeline/frontier_models.py`, `pipeline/context_features.py` | Live/coverage contracts |
| Squads, dimensions, radar, travel/rest | `pipeline/context_features.py` | Feature/abstention contract |
| 1. Multi-league ingestion | `pipeline/competitions.py`, `pipeline/fetch_multi_league.py` | Competition selector/coverage |
| 2. Ball outcome model | `pipeline/ball_outcome_model.py` | Live simulation |
| 3. Player matchup database | `pipeline/matchup_database.py` | Matchup Explorer |
| 4. Death-over specialists | `pipeline/death_overs.py` | Advanced Intelligence |
| 5. Availability tracker | `pipeline/availability_tracker.py` | `availability.json` |
| 6. Pitch behavior | `utils/pitch_profiles.py` | Match cards |
| 7. Fantasy optimizer | `utils/fantasy_optimizer.py` | Fantasy Lab; abstains without salaries/XI |
| 8. Dew adjustment | `utils/dew_factor.py` | Match cards/Match Hub |
| 9. Captain/VC optimizer | `utils/captain_selector.py` | Fantasy Lab |
| 10. Multi-season Elo | `pipeline/team_elo.py` | Model/research API |
| 11. Live win probability | `pipeline/frontier_models.py`, `pages_app/live_win_probability.py` | Live page |
| 12. Auction value | `utils/auction_value.py` | Advanced Intelligence |
| 13. Powerplay/death models | `pipeline/phase_models.py` | Research API |
| 14. Momentum | `utils/momentum.py` | Research API |
| 15. Venue batting position | `utils/venue_batting_position.py` | Advanced Intelligence |
| 16. Automated preview | `pipeline/ai_preview.py` | Match Hub; OpenCode Zen via `OPENCODE_API_KEY` |
| 17. Playoff tracker | `pipeline/playoffs_simulator.py`, `pipeline/monte_carlo.py` | Fixtures & Table |
| 18. Wicket probability | `utils/wicket_props.py` | Research API; unavailable for betting |
| 19. Toss advantage | `utils/toss_analysis.py` | Advanced Intelligence |
| 20. Leaderboards | `pipeline/advanced_analytics.py`, `pages_app/leaderboards.py` | Leaderboards |
| 21. Stadium finals | `pipeline/stadium_finals.py` | Advanced Intelligence |
| 22. Model health | `pipeline/model_health.py`, `scripts/health_check.py` | Health & Coverage |

## Release contract

A market cannot move to `enabled` until two forward seasons, real timestamped prices, at least 300 settled bets per promoted market, positive CLV, and separate intervals/metrics for format, competition, toss state, forecast horizon, innings, line bucket, rain/DLS, debutants, venue context, and coverage tier are present. Missing prices are never replaced with `-110`, and missing prop lines are never synthesized from projections.
