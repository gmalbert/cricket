# Current system audit

Audited 23 September 2026 against the working tree, not just committed HEAD. Severity denotes impact if the component is used; the current policy already disables bet publication.

## Existing evidence does not establish realizable ROI

The local [performance artifact](../../cache/model_performance.json), generated 25 July 2026, contains:

| Season | Winner accuracy | Reported winner ROI | Reported totals MAE | Reported totals ROI | Records |
| --- | ---: | ---: | ---: | ---: | ---: |
| IPL 2024 | 40.8% | -15.6% | 63.3 runs | +5.4% | 71 |
| IPL 2025 | 45.8% | -9.0% | 61.4 runs | +12.0% | 72 |

These values were read from JSON, not recalculated. Player metrics are zero placeholders. The [28 July manifest](../../cache/run_manifest.json) records zero prediction-log records, zero new settlements, zero odds events, zero player features, and zero value bets. It belongs to a different run from the performance artifact. That discrepancy requires provenance work; it does not prove the JSON is fabricated, nor show a current live track record.

SHA-256 of the inspected files, for reproducing this audit:

```text
cache/model_performance.json  1f104be4a5bab9d6cce400307cf7abbec66f179482b5f01d17a5aa365b3d04eb
cache/run_manifest.json       5b546dfe086bb4186dc13a5d541e36a39cf5f37632e7c3303b5ce0f851a954dc
```

The earlier [2026 audit](../CURRENT_MODEL_BACKTEST_AUDIT_2026.md) describes ROI as a uniform -110 proxy. The current tree contains no located production generator that reproduces these season summaries. Do not call them a validated forward betting backtest. Archive as legacy diagnostics with explicit provenance gaps. Positive totals ROI and poor total-score MAE are not logically incompatible, but neither can establish an edge without the actual line, chosen side, prices, and settlement records.

A sub-50% hit rate is not itself proof of negative expected return: underdogs can be profitable below 50%, and expensive favorites can lose money well above it. Replace the hardcoded policy reason based on 50% with the absence of verified, price-relative out-of-sample evidence.

## Verified implementation findings

| ID | Severity | Location | Observed behavior | Required correction |
| --- | --- | --- | --- | --- |
| A01 | Critical | `pipeline/reconcile_predictions.py::reconcile` | Results keyed only by the two team names; a later meeting can settle an earlier prediction | Canonical event ID plus validated provider crosswalk; ambiguous matches remain unresolved |
| A02 | Critical | Same | `predictions=None` is accepted by the signature but raises while iterating | Normalize optional input; preserve existing ledger on errors |
| A03 | Critical | `pipeline/run_pipeline.py::run` | Reconciliation failure resets the local `prediction_log` to `[]`, which can later be published | Recover the existing durable ledger; abort ledger promotion if integrity is uncertain |
| A04 | Critical | `pipeline/backtesting.py::release_gate` | Counts rows, accepts invalid timestamp strings, checks positive supplied CLV but not profitable returns or model improvement; does not enforce market/format isolation | Versioned evidence object, deduplication, per-scope evaluation, strict timestamps, statistical and operational gates |
| A05 | High | Same | `profit=None` raises in the win count | Explicit missing-evidence states; exclude unknown P/L from return estimates without treating it as a loss |
| A06 | High | `pipeline/performance.py` | Brier uses `model_pick_prob`, while new ledger uses `probability`; default 0.5 hides mismatch; empty metrics become 0 | Typed scoring input; unresolved rows filtered; absent evidence is null |
| A07 | Critical | `pipeline/performance.py::calculate_clv` | Model probability minus contemporaneous market probability is labeled CLV | Rename to forecast-market disagreement; compute CLV only from independent entry and closing snapshots |
| A08 | High | `pipeline/fetch_odds.py::parse_odds` | Every fetched quote is labeled both first-observed and closing; missing source update time becomes local naive time | Preserve raw source and UTC observed times separately; derive opening/closing views from a history |
| A09 | Critical | Odds lookup and `merge_match_predictions` | Team-name-only joins; reversed teams can retain unswapped prices; Test draw outcome discarded by two-way normalization | Join event + selection IDs; complete outcome-set checks; three-way/void semantics |
| A10 | High | `pipeline/run_models.py::_build_match_training_set` | Winner inferred from innings score comparison | Use official winner/tie/eliminator/DLS/no-result metadata; separate sporting result from bookmaker settlement |
| A11 | Critical | Same; `feature_engineering.py::build_match_features` | Training `team1` means first batting side; serving `team1` means provider fixture order | Stable team orientation for winner, explicit batting/bowling orientation for innings totals; pre-toss mixtures |
| A12 | High | Same | Powerplay feature = mean score × 0.35; death economy = own mean score / 20 × 0.25; venue chase rate = share of first-innings scores above venue mean | Compute actual legal-ball phase aggregates and official chase outcomes |
| A13 | High | Same; `_safe_fill` | Training context is constant or missing; serving context varies. Imputation recomputes medians on the prediction batch | Shared feature code and training-fitted transforms; remove unsupported features |
| A14 | High | `_load_training_data`, `step_models` | Only IPL parquet trains the winner/totals models; all fixture formats can receive those outputs | Scope-specific artifact registry; unsupported domain abstains |
| A15 | High | Winner/totals prediction functions | Fit on all available training rows at inference; no actual calibration or out-of-time model selection in these functions; 50/50 model weights | Offline training, chronological calibration and selection, immutable inference artifact |
| A16 | High | Totals predictor | Match total approximated as first innings × 2 − 10 | First-innings target first; simulate chase termination before supporting full-match totals |
| A17 | High | Player feature/prediction functions | Static `TEAM_PLAYERS`; averages multiplied by venue/165 and 1.05 home or 1.15 pitch factors; no fitted prop distribution | Timestamped roster/role data; separate opportunities from performance rates |
| A18 | High | `fetch_cricsheet.py::compute_team_form` | Death window covers overs 15–19 (five nominal overs), but divides runs by four; powerplay omits extras; zero-valued observations can be filtered out | Sum actual phase runs; divide economy by actual legal balls; preserve zeros |
| A19 | High | `compute_player_stats` | Counts rows as balls; counts all non-null wicket types for bowler; bowler economy uses bat runs only | Distinct balls-faced/legal-delivery rules, bowler-credit wickets, charged runs; include innings keys |
| A20 | High | `utils/wicket_props.py::bowler_lineup_distribution` | Four balls against each of 11 batters implies 44 exposures for one bowler | Valid opportunity distribution and format-specific caps, excluding extras from the legal-ball cap |
| A21 | High | `pipeline/ball_outcome_model.py::encode_ball_outcome` | Missing-value truthiness can create wicket labels; runs, extras, and wickets treated as exclusive classes | Null-safe joint delivery representation; a run-out ball can also score runs |
| A22 | High | `pipeline/frontier_models.py` | Hardcoded win logits; decimal-over arithmetic; no terminal-state certainty; normal noise around a probability described as uncertainty | Legal-ball state, terminal-state handling, trained models and defensible uncertainty |
| A23 | High | `pipeline/backtesting.py::settle_total` | Unpriced losses get -1 but unpriced wins get null; numeric validity is not checked | Unknown price means unknown monetary result on either side; distinguish result from P/L |
| A24 | High | Ledger and reconciliation | Totals/props appended but reconciliation skips non-winner rows; metadata differs across market types | Shared forecast contract and dispatching settlement adapters |
| A25 | Medium | `pipeline/data_contracts.py::stable_id`, `identity.py` | A name hash is not stable across renames; surname-only matching can misidentify a player | Provider/Cricsheet UUID crosswalk and reviewed aliases; ambiguous identities abstain |
| A26 | High | `merge_match_predictions`, model readiness | Hardcoded model version; raw-history readiness substitutes for validation; mode/abstention can be lost | Actual artifact hash, scope and evidence ID propagated end-to-end |
| A27 | High | `.github/workflows/nightly.yml` | One daily run; scheduled runs always pass skip-Cricsheet; no demonstrated event-time lineup/closing capture | Separate refresh cadence, bounded price collector, post-XI inference, durable evidence store |
| A28 | Medium | `crps_samples` | Allocates an N×N pairwise array | Sorted-sample O(N log N) CRPS |

Review the functions named above in [run_models](../../pipeline/run_models.py), [features](../../pipeline/feature_engineering.py), [Cricsheet ingestion](../../pipeline/fetch_cricsheet.py), [odds](../../pipeline/fetch_odds.py), [reconciliation](../../pipeline/reconcile_predictions.py), [backtesting](../../pipeline/backtesting.py), [performance](../../pipeline/performance.py), [ledger](../../pipeline/prediction_ledger.py), [pipeline](../../pipeline/run_pipeline.py), [live primitives](../../pipeline/frontier_models.py), and [wicket props](../../utils/wicket_props.py).

## Executed diagnostic results

Focused in-memory checks returned the following. These are synthetic test inputs designed to expose defects, not simulated betting performance:

| Diagnostic | Observed result | Correct behavior |
| --- | --- | --- |
| `old-game` forecast, only `different-game` result for A vs B | Old forecast became settled with the other game's winner | Remain unresolved |
| `reconcile(None, [], [])` | `TypeError: 'NoneType' object is not iterable` | Empty or unchanged ledger |
| 300 losing rows, two season strings, all dimensions set, CLV +0.01, timestamp `not-a-timestamp` | `passed=True`, `roi=-1.0` | Reject invalid evidence and failing return/quality gates |
| Settled row with `profit=None` | `TypeError` comparing null to an integer | Insufficient return evidence |
| Over 170 loses, no odds | `profit=-1.0` | Result lost, P/L unknown |
| Model 0.70, entry market 0.50, no close | CLV +0.20 | CLV null |
| Ledger probability 0.80 and correct | Brier 0.25 | Brier 0.04 |
| All-out chase, 100 runs vs target 171 | Win probability 0.406127 | 0 under a resolved, ordinary chase |
| Target already reached | Win probability 0.996010 | 1 under the same conditions |
| 11 opponents × 4 balls in wicket helper | 44 assumed exposures, expected wickets 4.3918 | Workload must respect the bowling allocation |

Minimal reproducer, run from the repository root with NumPy/pandas installed:

```python
from pipeline.backtesting import SEGMENT_FIELDS, release_gate, settle_total
from pipeline.reconcile_predictions import reconcile

forecast = [{"match_id": "old-game", "team1": "A", "team2": "B",
             "team1_win_prob": .6, "team2_win_prob": .4,
             "market": "match_winner", "settled": False}]
result = [{"match_id": "different-game", "team1": "A", "team2": "B",
           "played": True, "winner": "B"}]
print(reconcile([], result, forecast)[0][0]["settled"])

rows = []
for i in range(300):
    row = {field: "known" for field in SEGMENT_FIELDS}
    row.update(settled=True, season=2024 + i % 2, profit=-1., clv=.01,
               odds_timestamp="not-a-timestamp", actual=0, probability=.6)
    rows.append(row)
print(release_gate(rows)["passed"])
print(settle_total({"line": 170, "direction": "OVER"}, 160))
```

## Preserve useful existing work

Keep the central market policy, atomic cache publication, no-mock production behavior, initial forward-season splitter, timestamp fields, fallback labels, and all-prediction logging concept. They are useful foundations. Existing tests check some bounds and abstentions but do not establish prediction skill or cover the defects above.

Do not delete historical observations during migration. Retain legacy rows with `schema_version=1`, `evidence_status=legacy_unverified`, and original payload hashes. New evaluation must explicitly exclude them until each required field is backed by evidence. Never invent old quote timestamps, lineups, or closing odds.
