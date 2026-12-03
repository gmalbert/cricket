# Data and statistics specification

**Use one feature implementation for historical replay and live inference, with explicit availability times.** Adding data that was unavailable when a forecast was made can make a backtest better while making the actual product worse.

## Canonical datasets

Use immutable source snapshots, normalized analytical tables in partitioned Parquet, and a transactional ledger for operational records. SQLite is sufficient for a single local writer; a hosted multi-writer collector needs durable transactional storage. The backend boundary belongs in `pipeline/storage.py`, not scattered through page code. JSON caches remain read-only materialized outputs for Streamlit.

| Dataset | Required information | Key / revision rule |
| --- | --- | --- |
| `source_snapshots` | Provider, request descriptor without secrets, UTC fetch time, source version, payload hash, storage URI, status | Content hash + source observation |
| `matches` | Canonical event ID, provider IDs, competition, season, gender, format, teams, venue, scheduled/actual start, completion time, official result, result method | Event ID; metadata/result corrections append revisions |
| `deliveries` | Innings, super-over flag, delivery sequence, legal-ball count before/after, striker/non-striker/bowler, bat runs, extras breakdown, wicket list, score before, target/revision | Event + innings + sequence + revision; never a floating over number |
| `player_innings` | All eligible participants, batting/bowling exposure, did-bat/did-bowl, entry position, end reason, runs/balls/credited wickets, substitution status | Event + innings + player + revision |
| `identity_crosswalk` | Canonical UUID, entity type, provider ID, alias, competition/gender scope, valid interval, resolution evidence | Provider + entity type + provider ID |
| `lineup_snapshots` | Squad/XI/substitute pool, confirmation type, source publication and observation times, expected role distribution | Event + source + observation + player |
| `weather_snapshots` | Forecast issue time, observation time, valid time, venue, forecast values, missingness | Source + venue + issue/observation/valid time |
| `odds_snapshots` | Exact contract, all selections, line, raw/decimal price, source update, first observation, feed status, rule ID, depth if supplied | Provider quote ID or deterministic content key + observation |
| `feature_snapshots` | Decision time, horizon, feature schema, source references, transform version, coverage, values/hash | Event + subject + horizon + cutoff + schema |
| `model_artifacts` | Training window, data/code/config hashes, fitted transforms/model/calibrator, scope, metrics/evidence | Content-derived model ID |
| `forecast_snapshots` | Outcome distribution, uncertainty definition, model/feature IDs, cutoff, generated time, scope, abstention | Deterministic forecast ID |
| `paper_decisions` | Forecast, quote, decision policy, chosen side, planned unit stake, decision time, rejection reasons | Decision opportunity + frozen policy version |
| `settlement_events` | Decision/forecast reference, official result revision, rule ID, outcome, gross/net return or null | Append-only settlement revision with prior revision reference |

Full contracts and proposed interfaces are in [08](08_CONTRACTS_AND_ALGORITHMS.md). Labels may be known after the prediction cutoff; features may not. Store label provenance separately so a future result cannot enter feature selection accidentally.

## Time semantics

Keep separate fields for `event_time`, `source_published_at`, `observed_at`, and `valid_for`. Not every provider exposes all four. Unknown source time is null, not copied from another timestamp. Store timezone-aware UTC timestamps; retain raw timestamps/timezone metadata for debugging.

For genuinely captured operational data, a feature is eligible only if the source observation and any known publication time are at or before the forecast cutoff. Live score events also must already have occurred. A weather forecast's valid time may legitimately be in the future; its issue/observation time may not.

Historical archives acquired today require a separate `availability_basis=retrospective_archive` designation. A match date or recorded playing XI does not prove historical real-time availability. Replays using completion dates plus a conservative lag are **retrospective forecasting studies**, with assumptions declared. Only authentic historical publication/quote timestamps or prospective captures support an execution study. Do not use today's ingest timestamp as though it existed in 2024, or fabricate a publication time to make an as-of join pass.

When history has dates without trustworthy intraday times, update team/player states in date batches: all forecasts for that date use history strictly before it. For multi-day cricket, start date cannot substitute for completion time. Revisions unavailable at the forecast time must not rewrite the evidence for old predictions.

Horizon definitions:

| Horizon | Allowed | Prohibited |
| --- | --- | --- |
| `pre_toss` | Published squad, prior matches, expected XI/roles, issue-time weather, captured odds | Actual toss, eventual XI/order, current match outcomes |
| `post_toss` | Confirmed toss plus earlier information | Unconfirmed XI presented as certain; later substitutions |
| `post_lineup` | Confirmed player list and known substitution rules, probabilistic roles | Eventual batting order or actual bowler usage |
| `in_play` | State received before decision, target and interruption status then known | Next delivery; later revised score; odds from before the triggering event sold as after-event execution |

## Cricket accounting

Use [Cricsheet metadata](https://cricsheet.org/format/json/) for official results and structured delivery facts, and a versioned competition rules profile based on applicable [playing conditions](https://www.icc-cricket.com/about/cricket/rules-and-regulations/playing-conditions).

- `delivery_sequence` counts attempted deliveries. `legal_balls` counts deliveries that advance the allotted innings length. Distinguish them throughout the model.
- Parse displayed overs as notation. In six-ball cricket, `17.4` means 106 legal balls, not 17.4 decimal overs. Hundred uses its own ball/set rules; Test is not one 90-over limited innings.
- Preserve bat runs and each extra separately. Team total includes relevant extras/penalties; batter runs exclude extras; bowler runs charged exclude byes/leg-byes and unrelated penalties. Verify special cases against official scorecards.
- Balls faced and legal balls bowled are different statistics. Exclude wides from ordinary batter balls faced; validate no-ball/dead-ball conventions against the source scorecard instead of applying one counter to both.
- Bowler wickets exclude run-outs, retired hurt, and other non-bowler dismissals. Team dismissals and bowler-credit dismissals are separate fields, governed by the rules profile.
- A delivery can contain runs, extras, and a wicket together; support a list of wicket events. Missing wicket type (`None`, empty, NaN) is not a wicket.
- Keep regular innings and super overs separate. Determine official match winner, regulation tie, and eliminator winner independently.
- Successful chases stop. Runs not scored because the target was reached are not equivalent to poor batting performance.
- Use innings keys everywhere; aggregating a player's two Test innings or super-over runs into one observation silently changes the target.
- Include zero opportunities explicitly where lineups are known. A player who did not bat is different from a dismissed batter who made zero.

## Replace existing statistics

| Current feature/summary | Replacement | Definition / constraint |
| --- | --- | --- |
| Last-five raw team score | Recency-weighted batting and bowling rates by phase and innings | Own/opponent runs, legal-ball exposure, target censoring, venue/era adjustment |
| Synthetic powerplay average | Actual powerplay runs, wickets, rate and completion fraction | Actual rule-defined window; include relevant extras; shortened phase flagged |
| Death runs / four overs | Death bowling runs charged per actual legal-ball exposure | `balls_per_over × charged_runs / legal_balls`; never fixed denominator |
| All-history venue mean | Shrunk venue × format × season scoring distribution | Pool sparse grounds to competition/format; avoid treating every strip as identical |
| Share above venue mean as chase rate | Official chase outcome rate | Restrict/segment by result method, format and decision horizon |
| Raw batter average | Dismissal hazard, runs per exposure, boundary/dot/rotation rates | Separate ability from not-out/innings termination and batting opportunity |
| Raw wickets per match | Credited wicket rate and predicted workload | Model bowl/no-bowl probability, phase allocation and exposure uncertainty |
| Tiny head-to-head sample | Shrunk matchup deviation | Batter/bowler main effects, style/hand priors, pair interaction only if supported |
| Static pitch/home bonuses | Learned effects with support and missingness | Remove fixed +5%/+15% boosts; no evidence means omit or shrink |
| Name hash | Canonical player/team identity | Registry/provider crosswalk; aliases preserve identity across renames |
| Hand-set 'confidence' | Interval and coverage metadata | Define predictive vs parameter uncertainty; sample size and out-of-domain status |

For decay weights `w_i = 2 ** (-age_days_i / half_life_days)`, expose effective sample size `n_eff = (sum w_i)^2 / sum(w_i^2)`. Choose half-life inside the forward training/tuning windows. Test short, medium, long, and no decay; do not declare a recent-five window intrinsically predictive.

For a categorical event estimate, a simple training-only pooled baseline is `p_k = (weighted_count_k + alpha * prior_k) / (weighted_exposure + alpha)`. Fit `alpha` on earlier data. A player with no history inherits the relevant role/competition prior with greater uncertainty. Direct pair-level evidence is added only after batter, bowler, role, and phase effects; a few sixes in a matchup do not justify an extreme rate.

## Feature groups to test, in order

1. **Structural:** format/rules, innings, legal balls, wickets, target where known, team orientation, venue, season/era.
2. **Ability:** chronological team ratings; player scoring and dismissal rates adjusted for opposition and phase; projected-XI aggregates; bowling attack composition.
3. **Opportunity:** expected batting position, probability of batting/bowling, ball/share allocations, substitution risk, recent role changes.
4. **Context:** toss × innings × venue, rest/travel, weather issue-time snapshots, actual ground dimensions if verified, pitch/ball/rule regime.
5. **Market:** decision-time normalized probabilities, line, spread/margin, movement observable by cutoff, book dispersion; closing prices are evaluation-only.

Feature availability is part of the ablation. A useful feature with only 5% historical coverage may need a separate experiment. Missing should not silently become a league-neutral zero. Inference uses training-fitted imputation and schema checks, never medians computed from today's fixture batch.

## Leakage and accounting assertions

Before generating a training row, assert its feature sources satisfy the cutoff, all historical matches used are complete under the declared availability basis, the current event is absent from prior aggregates, and the model's domain matches the event. Reject duplicate provider events and overlapping player aliases. Validate team totals, player totals, legal-ball counts, and dismissals against representative scorecards before training.

For rain-affected games, keep the original observation and rule status. A clean full-length subset is valid for a clearly labeled conditional model, but the betting backtest must include all decisions made before rain became known and settle them under the recorded rules. Deleting inconvenient interrupted matches after seeing outcomes creates survivorship bias.
