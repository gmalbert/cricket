# Tests, experiments and rollout

These are implementation acceptance requirements. This review executed only the focused defect reproductions reported in [01](01_CURRENT_SYSTEM_AUDIT.md) and documentation/reference-algorithm checks described in the delivery summary. It did not run a fresh cricket backtest or prove a betting edge.

## Validation performed for this document delivery

- All ten Markdown files were checked for balanced code fences and existing relative file links; no failures were found.
- The standalone Python primitives and examples in [08](08_CONTRACTS_AND_ALGORITHMS.md) executed successfully. Sixty-nine checks covered the examples, invalid prices, quote freshness, and fifty comparisons of sorted-sample CRPS against the brute-force pairwise formula.
- The proposed SQL skeleton executed in an in-memory SQLite database, creating nine tables with foreign keys enabled. This checks syntax, not the unimplemented storage/migration workflow.
- Existing production code, caches, model artifacts and pre-existing working-tree edits were not modified by this delivery. The application test suite and model-training dependencies were not installed or executed for this documentation review.

## Required regression fixtures

Use small deterministic, offline fixtures with known expected outcomes. Label synthetic test data clearly and keep it out of production/report datasets.

| Area | Cases and assertions |
| --- | --- |
| Identity | Same teams meet twice; reversed provider ordering; same surname; renamed team; men's/women's teams; delayed/rescheduled match. No ambiguous auto-settlement or wrong quote |
| Winner labels | Normal chase, defended total, DLS win with lower raw score, tie resolved by super over, unresolved tie, no result, Test draw. Correct sporting labels and contract outcomes |
| Deliveries | Dot with null/NaN wicket, wide, no-ball plus bat runs, bye/leg-bye, run-out with completed runs, non-striker dismissal, retirement, multiple wicket events. Correct independent runs/extras/wicket counters |
| Exposure | `17.4` -> 106 legal balls in six-ball rules; incomplete overs; shortened innings; 24 legal-ball T20 bowler cap with additional illegal attempts; Hundred profile kept distinct |
| Phase stats | Known powerplay including extras, five-over death period, truncated death spell, genuine zeros. Economy uses actual legal exposure; no fixed four-over denominator |
| Roles | Confirmed XI with uncertain order, did-not-bat, did-not-bowl, impact substitution, new player, late injury. Opportunity uncertainty preserved; no fabricated historical role |
| Point in time | Add later match/lineup/weather/price and verify old feature/forecast unchanged; same-day unknown times; multi-day overlap; later source correction. No future leakage |
| Preprocessing | Add an unrelated fixture to today's batch and verify existing predictions unchanged; unseen categories; all-null features. Training transforms reused |
| Domains | IPL artifact requested for ODI/Test/women's/Hundred. Explicit unsupported status unless trained scope includes it |
| Distributions | PMF sums to one, nonnegative support, correct zero/tail mass, over/under/push sum, monotone CDF/quantiles, expected wicket cap and target-stop behavior |
| Simulation | Deterministic seed, legal strike/bowler changes, target reached, all out, no legal balls left, free-hit restrictions, innings-end/censoring, joint prop consistency |
| Probabilities | NaN/inf/out-of-range inputs rejected; terminal state 0/1; reversed teams swap probabilities; three-way market retains draw |
| Prices | American conversion, asymmetric prices, incomplete market, future/stale/naive timestamp, suspended state, changed line, mixed books, decimal price <=1 |
| EV | 51% vs 1.90 is negative despite positive normalized disagreement; integer push; void; market-net commission adapter; negative/non-finite costs rejected |
| Ledger | Exact retry deduplicated; new cutoff retained; selected decision not multiplied by snapshots; append-only correction; failed reconcile cannot erase old rows |
| Settlement | Missing price on wins/losses -> null P/L; push/void; no participation; rain; two-way vs three-way winner; dead heat; unresolved official result |
| Metrics | New-ledger `.8` correct -> Brier `.04`; empty/unsettled -> null; paired baseline rows; CRPS efficient vs brute force; nonuniform stake ROI |
| CLV | No close -> null; entry quote cannot self-close; same selection/contract/line; valid pre-start close; changed line handled separately |
| Release | Duplicate 300 rows, malformed timestamps, mixed markets, wrong model hash, two season strings without folds, -100% ROI, fabricated CLV, inadequate prospective evidence all fail |
| App/export | Missing feeds show abstention; legacy diagnostics labeled; disabled policy applies identically to pages, cache and exported picks |
| Operations | Process restart, partial write, stale historical cache, clock disagreement, failed feed, artifact corruption, schema rollback, backup restore |

Property-based checks can complement these fixtures for probability conservation, monotonicity, identity invariance and scoring transitions, but do not substitute for expected-value examples from actual cricket rules.

## Preregistered experiment sequence

| ID | Comparison | Primary question / metric | Stop rule |
| --- | --- | --- | --- |
| E0 | Current corrected baseline vs base-rate/Elo/empirical distributions | Does any model beat simple forward baselines? | If data/labels disagree, stop modelling and repair |
| E1 | Shared real features vs current proxy features | Effect of actual phase/opposition/venue measurements | Keep only reproducible improvement; proxies removed regardless where semantically false |
| E2 | Team-only vs projected-XI/player ability | Incremental log loss/Brier or CRPS | Drop costly feature if uncertain/unstable outside development |
| E3 | Static recent averages vs shrinkage/decay/opportunity | Prop/total CRPS, line-event calibration and zero/tail checks | No blanket per-player model unless it beats pooled baseline |
| E4 | Uncalibrated vs sigmoid/beta/isotonic | Held-out probability loss and calibration | Keep uncalibrated model if calibration worsens it |
| E5 | Cricket-only vs market-only vs market-residual | Added information at the same cutoff | No claim of edge from merely reproducing price |
| E6 | Empirical/parametric/quantile vs joint simulator | Aggregate distribution skill, coherence and latency | Retain simpler model if simulator adds no measured value |
| E7 | Frozen real-price selection under costs/latency | Clustered net ROI/CLV intervals and executable capacity | No promotion if result depends on optimistic fills or a few matches |
| E8 | Untouched prospective paper period | Reproduce forecast and decision quality in operation | Remain research-only until predeclared gates pass |

Primary targets: first-innings runs, powerplay runs, top-order batter runs, stable-workload bowler wickets. Other markets remain exploratory until these work. Compare on the same eligible events and report how many observations were excluded for each reason. Never pick only the best-performing player/venue after evaluating the holdout.

Each experiment report must contain scope/horizon, cutoff rules, target semantics, exact training/calibration/policy/test periods, unique-match count, effective sample information, all tried variants, baseline deltas/intervals, calibration, distribution checks, price coverage, execution assumptions, and explicit pass/fail/inconclusive conclusions.

## Deployment stages

1. **Integrity repair deployment:** preserve disabled publication. Display correct unknown/legacy states and keep a durable ledger.
2. **Offline baseline release:** versioned data, reproducible replay and trained artifacts. No new betting-market enablement.
3. **Shadow forecasts:** run champion/challenger together at declared horizons; keep every forecast and rejected decision. Review role/feed coverage and operational costs.
4. **Priced paper release:** only supported exact markets, rules, quotes and artifacts. Flat paper stakes and match-level limits. Market status remains research-only.
5. **Scope-specific promotion:** evidence hash/criteria review, not a global switch. A batter-runs T20 approval does not authorize wickets, ODI, another bookmaker's rules, or in-play.

Data acquisition may be the longest dependency. A daily scheduler cannot provide the price/state sampling needed for in-play. Current day/season gaps cannot be repaired by generating artificial old snapshots. Reserve a separate prospective observation period; its length is set by precision and market frequency, not a calendar promise.

## Monitoring and rollback

Track source/quote age and completeness, stale lineup state, unknown player rates, outside-domain requests, calibration and score drift, settlement delays/corrections, duplicate decisions, prospective ROI/CLV with intervals, and forecast/decision coverage. Review at predetermined intervals. A data integrity or artifact/schema failure immediately suppresses affected recommendations while retaining evidence.

Rollback switches the artifact/policy/read-view pointer to the last compatible version and records the reason. It must not delete forecasts, quotes, decisions, results or failed experiments. If the previous model is also unvalidated, rollback returns to research-only/abstention rather than reopening betting.

## Definition of done

- [ ] Every critical/high audit issue relevant to supported markets is fixed and covered by a meaningful test.
- [ ] A canonical match/innings/delivery/player model passes golden scorecard reconciliation.
- [ ] Features and model parameters respect their documented availability/cutoff assumptions.
- [ ] Shared training/serving features and immutable artifacts reproduce forecasts.
- [ ] Baseline and challenger results are reproducible from versioned inputs.
- [ ] Player forecasts expose role/opportunity and a validated distribution, not just a point projection.
- [ ] Real quote coverage and exact settlement rules exist for each priced market.
- [ ] Reported P/L, ROI and CLV trace to actual quote/result records with explicit costs and missingness.
- [ ] Release gate cannot pass fabricated, mixed, duplicated or statistically unsupported evidence.
- [ ] UI and external export obey the same market policy and distinguish paper from released recommendations.
- [ ] Durable storage, collector schedules, dependency lock, backup and rollback have been tested.
- [ ] Prospective evidence passes the declared market-specific criteria before enabling betting.

If the final item does not pass, ship the forecasting and research improvements with a clear no-bet conclusion. That is a valid result of this research, not a reason to lower the gate after seeing the data.
