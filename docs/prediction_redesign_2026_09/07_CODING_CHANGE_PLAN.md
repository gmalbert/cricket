# Complete coding change plan

This is the proposed implementation specification. **None of the new modules, commands, or replacement functions below is installed by this documentation delivery.** Existing files are relative to the repository root. Preserve the current uncommitted work; implement in reviewable stages rather than replacing the tree wholesale.

The changes cover data acquisition, accounting, features, training, inference, pricing, settlement, storage, application integration, tests and operations. Model improvement remains an empirical acceptance criterion, not a promised outcome of writing the code.

## Package 1 — Repair evidence and preserve the ledger

Dependencies: none. Addresses A01–A07, A23–A24.

| File | Required change |
| --- | --- |
| `pipeline/reconcile_predictions.py` | Make `predictions=None` safe. Join by canonical event/provider mapping; remove team-pair-only result settlement. Keep ambiguous/missing outcomes unresolved. Dispatch by market. Split outcome resolution from P/L calculation. Append settlement revisions rather than editing original forecasts |
| `pipeline/prediction_ledger.py` | Introduce v2 IDs and unified market metadata. Distinguish forecasts from decisions. Key by subject, exact target/innings, model/schema/horizon/cutoff; decision IDs additionally include contract and policy. Retries idempotent; new snapshots preserved |
| `pipeline/run_pipeline.py` | Read durable ledger before reconciliation; never replace with `[]` on exception. Stop evidence/cache promotion on integrity failure. Make prediction persistence independent of value-bet publication |
| `pipeline/performance.py` | Consume canonical `probability`/outcome pairs; filter unresolved records; null missing metrics; calculate valid CLV separately; report stake-weighted returns, unique matches and coverage |
| `pipeline/backtesting.py` | Reject invalid input and mixed release scopes, fix missing-price handling, replace quadratic CRPS, deprecate permissive `release_gate` |
| `pipeline/market_policy.py` | Keep markets closed while evidence is absent; replace “below 50%” rationale with evidence-based criteria |

Create `pipeline/settlement.py` with `resolve_market_outcome(contract, official_result, player_innings, rules)` and `calculate_return(outcome, quote, stake, costs)`. Return `unresolved` for unsupported rules or ambiguous identity; return null monetary result for missing/invalid price even when the sporting outcome is known.

Create `tests/test_settlement_contracts.py`, `tests/test_ledger_integrity.py`, and regression cases in `tests/test_model_validation.py`. Required cases: wrong repeated fixture, null predictions, restart/retry, correction history, null-price win/loss, push/void/dead heat, totals/props settlement, failure preservation, and the negative-ROI gate reproducer in [01](01_CURRENT_SYSTEM_AUDIT.md).

**Exit:** all reproduced integrity defects fail safely, original records survive failures, no unpriced ROI/false CLV, all existing abstention gates remain intact.

## Package 2 — Establish identities, schemas and cricket scoring

Dependencies: package 1 contracts can be developed alongside this, but no migration until both are stable. Addresses A10–A12, A18–A21, A25.

| File | Required change |
| --- | --- |
| `pipeline/data_contracts.py` | Add validated `Match`, `DeliveryEvent`, `PlayerInnings`, `LineupSnapshot`, `WeatherSnapshot`, `MarketContract`, `QuoteSnapshot`, `ForecastSnapshot`, `Decision`, and `SettlementEvent` types from [08](08_CONTRACTS_AND_ALGORITHMS.md). Enforce finite numbers and aware UTC times |
| `pipeline/identity.py`, `pipeline/normalization.py` | Canonical entity IDs and versioned provider crosswalk. Remove surname-only automatic acceptance. Distinguish genders, national/franchise teams, namesakes and renamed venues |
| `pipeline/competitions.py` | Add model-domain and rules-profile IDs; represent ball limit and balls per set/over separately. Unsupported formats explicitly unavailable |
| `pipeline/fetch_cricsheet.py` | Add JSON ingestion retaining official result/toss/registry/lineup/target metadata. Preserve raw snapshots; support current CSV archive through a labelled compatibility adapter |
| `pipeline/fetch_multi_league.py` | Normalize competition/format/gender/season; global time ordering; avoid replacing one league's player/team aggregates with another's |
| **New:** `pipeline/cricket_rules.py` | Legal-ball counters, balls-faced policy, bowler-charge runs, bowler-credit wickets, batting order/strike rules, match outcome and per-format quotas |
| **New:** `pipeline/innings_data.py` | Build separate deliveries, team innings, player innings and participation rows with completeness/censoring flags |
| **New:** `config/cricket_rules.json` | Versioned competition/effective-date profiles; links to source playing conditions; explicitly unsupported cases |

Use Cricsheet UUIDs for people when present; retain names for display. Events across sources require persisted exact mappings. A fallback candidate match may use competition, gender, format, teams and start-time tolerance, but must be unique and supported; ambiguity cannot be hidden behind a similarity score.

**Exit:** golden scorecard fixtures reconcile exactly; ties/DLS/abandonments preserve official labels; attempted versus legal balls correct; non-striker/run-out accounting correct; no cross-format aggregation. Tests: `tests/test_cricket_rules.py`, `tests/test_cricsheet_json.py`, expanded `tests/test_identity.py`.

## Package 3 — Implement storage and migration

Dependencies: packages 1–2.

Create `pipeline/storage.py` with transactional repositories for source snapshots, identities, quotes, forecasts, decisions, settlement events, and artifact metadata. Create `pipeline/migrations/0001_prediction_evidence.sql` and an idempotent migration runner. Use the logical schemas in [08](08_CONTRACTS_AND_ALGORITHMS.md).

Add `scripts/migrate_prediction_evidence.py --source-cache cache --output-dir <new-location> --dry-run`. It must:

1. Inventory and hash the old cache/ledger and report row counts by market/schema.
2. Import legacy records with original payload/hash and `legacy_unverified` evidence status.
3. Preserve nulls and missing fields; do not invent source times, confirmed XIs, prices or rules.
4. Validate round-trip counts and hashes before changing any read pointer.
5. Support repeat invocation without duplicate rows, backup old readers, and rollback to the pre-migration pointer.

Update `pipeline/run_manager.py`, `utils/cache.py`, and `utils/data.py` so presentation caches are atomic views of durable storage. A failed downstream page/cache build cannot erase captured predictions. Store analytical snapshots in partitioned Parquet outside routine Git commits. SQLite is for one writer; configure a durable hosted backend before multiple collectors write concurrently.

**Exit:** interrupted migrations, concurrent/retried writes appropriate to the backend, and cache rollback preserve evidence. Tests: `tests/test_storage_migration.py`, `tests/test_cache.py`.

## Package 4 — Capture real prices, roles and forecast-time context

Dependencies: packages 2–3. Addresses A08–A09, A17, A27.

| File | Required change |
| --- | --- |
| `pipeline/fetch_odds.py` | Split provider retrieval from normalization/persistence. Preserve all selected bookmaker outcomes including draw, raw odds and UTC timestamps. Remove automatic closing labels. Use contract/selection IDs, not team order. Discover capabilities before requesting additional markets |
| **New:** `pipeline/odds_providers.py` | `discover_coverage`, `fetch_current`, `fetch_historical`, `normalize`; implemented existing-provider adapter plus a generic validated import adapter. Unsupported capabilities return structured status |
| **New:** `pipeline/odds_history.py` | Append snapshots; derive opening/closing views; exact as-of matching; complete-outcome-set validation; reference-book/consensus transformations |
| **New:** `pipeline/market_contracts.py` | Market catalog, side/line/innings/player rules, market equivalence and rule version selection |
| **New:** `scripts/audit_market_coverage.py` | Bounded coverage inventory by competition/book/market/horizon; redact credentials; no guessed prop keys |
| **New:** `scripts/collect_market_snapshots.py` | Budgeted collector with retry/backoff, UTC clock injection, event-time schedule, suspension/state flags, persistent observation IDs |
| `pipeline/fetch_fixtures.py` | Retain provider event IDs, actual/scheduled times, official result status/revisions and confirmed toss/XI evidence |
| `pipeline/availability_tracker.py` | Structured sourced availability records; no injury inferred from missing mention; valid/observed time and certainty |
| **New:** `pipeline/lineup_snapshots.py` | Store confirmed XI/substitute pool separately from predicted roles; reference identities; attach evidence/time |
| `pipeline/fetch_weather.py`, `pipeline/context_features.py` | Retain forecast issue/valid/observed times; replay snapshots, not today's weather or later observations |

Start quote collection as soon as package 3 is ready; do not wait for the final model. Existing feed supports the verified capabilities only. Props/totals historical data and richer live data are explicit external dependencies. Provide an auditable import path, but never silently synthesize data to satisfy a release gate.

**Exit:** a captured event has complete source lineage, no reversal errors, no future/stale quote accepted, and a transparent `unsupported_market` status where data is absent. Tests: `tests/test_odds_snapshots.py`, `tests/test_lineup_snapshots.py`.

## Package 5 — Share historical and serving features

Dependencies: packages 2–4. Addresses A11–A14, A17–A19, A25.

Create `pipeline/feature_store.py` exposing `build_features(request, history, source_cutoff) -> FeatureSnapshot`. Replace divergent training/serving construction in `feature_engineering.py` and `run_models.py` with this entry point.

Implement:

- A pre-toss stable team orientation and explicit batting/bowling orientation for innings models.
- A globally chronological state machine that updates ratings/aggregates only after outcomes are eligible; same-date batches if time is unknown.
- Actual phase statistics, recency-weighted exposure, venue/era distributions, training-only shrinkage, opposition strength, roster/role mixtures, missingness and coverage.
- A feature manifest with units, target scopes, source dependencies, cutoff semantics and train/serve transform version.
- No static `TEAM_PLAYERS` as a production lineup. Retain static lists only in isolated development/demo data if needed.

Update `pipeline/team_elo.py` for explicit result treatment, gender/domain keys and training-only fitted decay/K-factor; tie and no-result updates follow the selected statistical target. Update `phase_models.py`, `death_overs.py`, `matchup_database.py`, `advanced_analytics.py`, `utils/toss_analysis.py`, and `utils/venue_batting_position.py` to share scoring/identity/cutoff utilities. Audit `utils/dew_factor.py` and `utils/pitch_profiles.py`: descriptive heuristics cannot enter a trained probability without a tested feature definition.

**Exit:** identical input snapshot produces identical training/serving feature vector; appending future data does not change an old feature; another same-day match cannot leak. Tests: `tests/test_point_in_time_features.py`, `tests/test_match_intelligence.py`.

## Package 6 — Offline training, baselines and calibration

Dependencies: package 5 and evaluation skeleton from package 8.

| File | Required change |
| --- | --- |
| **New:** `pipeline/models/base.py` | Unified fitted-model protocol, scope checks, distribution output and serializable preprocessing |
| **New:** `pipeline/models/baselines.py` | Base-rate/Elo/logistic winners and shrunk empirical totals/props |
| **New:** `pipeline/models/match_winner.py` | W1–W5 tournament; shallow trees only as challengers; market residual/OOF stack |
| **New:** `pipeline/models/totals.py` | First-innings and powerplay distributions; quantile/parametric challengers with support rules |
| **New:** `pipeline/calibration.py` | Time-split sigmoid/beta/isotonic candidates; input validation; raw/calibrated diagnostics |
| **New:** `pipeline/model_registry.py` | Immutable artifact bundles and scope-aware champion/challenger selection; actual hashes |
| **New:** `scripts/train_models.py` | Offline entry point with dataset manifest, cutoff, horizon, scope, config and output directory |
| **New:** `config/model_experiments.json` | Predeclared model families, search spaces, fold definitions, metrics and seed |
| `pipeline/run_models.py` | Inference only; call registry + shared features; retain thin compatible wrappers where needed; remove model fitting and hardcoded version claims |
| `pipeline/model_validation.py` | Artifact schema/scope/checksum/age validation; distinguish descriptive fallback, research forecast and released market |

Unify `requirements.txt`, `pyproject.toml`, and `uv.lock` with the same tested dependency constraints. Retain existing NumPy/pandas/pyarrow/scikit-learn/joblib/XGBoost/LightGBM where used; declare direct SciPy use if fitting hazards/distributions. Use extras for optional NGBoost, Bayesian samplers, and CatBoost experiments. Do not install every candidate or introduce GPU infrastructure before baselines are tested.

**Exit:** train/save/load/replay equality, no inference-time fitting, deterministic features, out-of-domain abstention, raw/calibrated forward comparisons. Tests: `tests/test_model_artifacts.py`, `tests/test_calibration.py`, `tests/test_model_baselines.py`.

## Package 7 — Player distributions and joint simulation

Dependencies: packages 5–6; priced experiments require package 4.

Create `pipeline/models/player_opportunity.py`, `pipeline/models/batter_runs.py`, `pipeline/models/bowler_wickets.py` implementing the P0–P2 and workload-mixture designs in [05](05_MODEL_DESIGN.md). Replace scalar multipliers in `predict_player_props`. Replace `utils/wicket_props.py` allocation assumptions with a delegating compatibility adapter that exposes PMF and workload.

Create `pipeline/simulation.py` with a pure state transition engine and a separate fitted event-probability provider. Refactor `pipeline/ball_outcome_model.py` into a joint event/conditional-head model; all states are pre-delivery and missing classes/null wickets are handled explicitly. Keep simulation sample IDs shared across targets.

Refactor `pipeline/frontier_models.py` to remove decimal-over state arithmetic and fictitious confidence bands. Keep heuristics only as explicitly unvalidated research baselines. Add a smooth live model in `pipeline/models/live_win.py`. Update `pipeline/fetch_live_cricket.py` to preserve sequence, source/observation times, target revisions, feed gaps and state correction history.

Derived market support must be incremental: runs/wickets first, then boundaries/head-to-heads, then top-player markets only after rule-aware joint payout tests. Full-match totals must come from valid joint innings simulation. Test/Hundred/DLS simulation remains unsupported until a separate rules/model suite passes.

**Exit:** opportunity and distribution benchmarks beat or transparently fail to beat empirical baselines; physical invariants hold; tails/zero mass/calibration validated; no artificial precision. Tests: `tests/test_player_distributions.py`, `tests/test_simulation_rules.py`, `tests/test_live_states.py`.

## Package 8 — Reproducible forward evaluation

Dependencies: data contracts and baseline protocol; expand as models arrive. Addresses A04–A07, A15, A28.

Replace `pipeline/backtesting.py` with a small orchestration layer over:

- **New:** `pipeline/evaluation/splits.py` — UTC expanding folds, global multi-league cutoffs, match grouping, calibration/policy/holdout boundaries.
- **New:** `pipeline/evaluation/metrics.py` — validated probability/count scores, efficient CRPS, logistic calibration, paired baseline deltas, missing-data coverage.
- **New:** `pipeline/evaluation/replay.py` — feature/quote/state replay, fitted artifacts, prediction snapshots, frozen paper policy, settlement.
- **New:** `pipeline/evaluation/uncertainty.py` — match/time-block paired resampling, return intervals, dependence diagnostics.
- **New:** `pipeline/evaluation/report.py` — machine-readable evidence plus Markdown report, every attempted experiment and exclusion reason.
- **New:** `scripts/run_backtest.py` — deterministic CLI, distinct forecast/execution modes; never writes production caches by default.

Suggested future commands:

```bash
python scripts/run_backtest.py --config config/model_experiments.json --mode forecast --output-dir artifacts/research/run-id
python scripts/run_backtest.py --config config/model_experiments.json --mode execution --quotes datasets/odds --output-dir artifacts/research/priced-run-id
```

These commands must refuse unknown config fields, inconsistent time windows, absent execution quotes, mixed settlement definitions and an overwritten holdout. Write input hashes, package versions, seed, code hash and report checksums to the run manifest.

**Exit:** a clean environment can reproduce row counts, selected decisions and metrics from the manifest; leakage/duplicate/missing-price tests fail closed. Tests: `tests/test_forward_replay.py`, `tests/test_evaluation_metrics.py`.

## Package 9 — Pricing, policy and promotion

Dependencies: packages 1, 4, 6 and 8.

Create `pipeline/pricing.py` for validated odds conversion, complete-market margin removal, event probabilities from distributions, exact payout EV, and separately named CLV. Reference algorithms appear in [08](08_CONTRACTS_AND_ALGORITHMS.md).

Create `pipeline/decision_policy.py` for timestamp/freshness/state/coverage checks, uncertainty-aware EV thresholds, abstention reasons, and match exposure limits. Create `pipeline/release_gates.py` with `evaluate_release(evidence, scope, criteria)` and `config/release_criteria.json`. Change `market_policy.py` from a bare status flag to a policy referencing verified evidence/model/policy/rules hashes. Missing evidence never defaults to enabled.

Rewrite `run_pipeline.py::build_value_bets` to consume `Decision` objects approved by all gates. It must continue returning an empty publishable list when none qualify. Add `scripts/promote_model.py --model-id ... --evidence-id ... --dry-run`; promotion changes a model pointer only after exact-scope checks, preserving the previous pointer for rollback. Do not couple deploying code with enabling betting markets.

**Exit:** 300 fabricated or losing rows cannot pass; finite/bounds/scope/chronology checked; a positive mean-minus-line or normalized edge cannot bypass negative EV. Tests: `tests/test_pricing.py`, `tests/test_decision_policy.py`, `tests/test_release_evidence.py`.

## Package 10 — Wire all application and export consumers

Dependencies: canonical forecasts/decisions/reports.

| Existing file(s) | Required integration |
| --- | --- |
| `pipeline/run_pipeline.py` | Load source snapshots -> shared features -> eligible artifact inference -> durable forecast -> paper/eligible decision -> official settlement -> report/cache. Carry exact model mode, scope, evidence, quote and feature hashes |
| `pipeline/build_match_hubs.py` | Preserve target/innings/horizon, distribution summary, model/evidence state and abstention rather than hardcoded market/version labels |
| `utils/data.py`, `utils/cache.py` | Read schema-versioned materialized views; no synthetic fallback for evidence; typed missing values |
| `pages_app/todays_matches.py`, `pages_app/match_hub.py` | Forecast horizon, probability, outcome space, interval definition, provenance status and exact target; no implied production validation from history count |
| `pages_app/player_props.py` | Mean/median and distribution; actual line/price and timestamp; over/under/push probabilities; workload/position uncertainty; explicit unpriced state |
| `pages_app/value_bets.py` | Separate paper and released decisions; EV/costs/price/freshness; expose reasons for abstention; omit stake suggestions for unvalidated markets |
| `pages_app/model_performance.py`, `pages_app/model_health.py` | Baseline comparisons, evidence mode, scope, calibration/CRPS/return intervals, real CLV coverage, unresolved counts, unique-match counts |
| `pages_app/live_win_probability.py` | State age/gaps, pre-delivery snapshot, terminal states, supported rules, correct uncertainty; no stale “live” badge |
| `pages_app/advanced_analytics.py`, `pages_app/leaderboards.py`, `pages_app/matchup_explorer.py` | Reuse corrected stats/identities; display exposure and shrinkage; descriptive rank is not a betting recommendation |
| `predictions.py` | Register any changed routes and shared status/error UI; avoid training or external collection during page rendering |
| `scripts/export_best_bets.py`, `scripts/health_check.py` | Enforce same exact release/quote gates as UI; no legacy cache can bypass policy; missing data yields structured empty output |
| `README.md`, `pipeline/README.md`, `docs/RUNBOOK.md`, `docs/DEPLOYMENT.md` | Replace overstated verification claims with actual evidence states, commands, data dependencies, rollback and release process |

Forecast cache schema changes need a temporary v1->v2 display adapter. It may label old information, but must not invent new probabilities, source times, confirmed roles or validation. Tests include `tests/test_streamlit_pages.py` and export integration cases.

## Package 11 — Operations, freshness and reproducibility

Dependencies: storage, collectors, model registry, reports.

- Update `.github/workflows/ci.yml` with offline golden fixtures, unit/integration checks, artifact/schema compatibility, and a tiny deterministic replay. Full historical replay is an explicit separate job/artifact, not a hidden every-commit expense.
- Update `.github/workflows/nightly.yml` to use the tested dependency lock, refresh history based on verified freshness, reconcile current official results, and generate reports without overwriting evidence. Remove the permanently skipped-download behavior. Retain atomic publication.
- Separate historical refresh/training, scheduled forecast inference, post-toss/XI inference, and price capture. A daily workflow is insufficient for in-play; use a durable event-aware collector only after the execution requirements are met.
- Add `config/collection_policy.json`: provider budgets, per-market quote age, request cadence/backoff, refresh TTL, event windows, and maximum history lag. Values are operational settings to measure and document, not universal research constants.
- Extend `pipeline/model_health.py` and `scripts/health_check.py`: delayed settlement, missing quotes/roles, input/output drift, calibration drift, model/rules incompatibility, ledger write failures and missing prospective observations.
- Log structured reason codes and source hashes; never API keys, query strings containing secrets, or user account tokens. Preserve the existing redaction helper.
- Back up durable evidence and test restore. High-volume quote/delivery snapshots must not be committed as thousands of Git blobs.

**Exit:** collector restart and stale feed drills work; no partial cache/data loss; reproducible model and report artifacts; scoped rollback tested.

## Package 12 — Research sequence and final acceptance

Execute experiments E0–E8 in [09](09_TESTS_AND_ROLLOUT.md). Commit code in the dependency order above, with Markdown descriptions detailing the problem, final behavior and validation, as required by the repository instructions. This documentation delivery performs no commit or push.

Final technical acceptance requires package 1–6 and 8–11 for a trustworthy baseline system. Package 7 is delivered incrementally for each additional market. **Do not label the full redesign complete if props lack a real quote adapter, settlement fixtures, an eligible trained artifact, or prospective evidence.** Forecast-only completion and betting-market release are distinct milestones.

External decisions still needed at implementation time: verified props/totals provider and historical rights, persistent hosted storage location, actual execution venue/jurisdiction, and the economic edge/uncertainty tolerance to preregister. These are dependencies, not placeholders to fill with invented data.
