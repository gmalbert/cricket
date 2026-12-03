# Evaluation and betting decisions

**Select forecasts using proper predictive scores, then evaluate a frozen betting rule at real prices.** A forecast can improve without creating a usable wager; a short profitable streak can occur without forecast improvement.

## Chronological evaluation design

Use nested expanding windows with explicit time boundaries:

```text
earliest history -> model fit/tuning folds -> later calibration window
                -> later policy-selection window -> untouched test window
```

All feature learning, imputers, player priors, embeddings, hyperparameters, market blend weights and calibrators use only the eligible earlier data. A calibrator cannot see the labels it is evaluated on. Where samples are small, generate chronological out-of-fold predictions within training for tuning/stacking; keep the final test untouched.

Split by actual UTC time/completion availability, not by lexicographically sorted season strings. Keep all rows for a match together. In a multi-league model, a future season in another league must not enter an earlier test period. State whether refitting occurs between matches or only at window boundaries and reproduce the same schedule in deployment.

The already inspected 2024/2025 summaries are development evidence. They cannot now become a pristine final holdout. Identify an untouched later interval after inventorying local data and prior experiments; otherwise use prospective paper collection. Two named seasons are not proof of two honest forward evaluations.

### Separate three evaluation modes

| Mode | Data required | Permitted claim |
| --- | --- | --- |
| Retrospective forecast replay | Official historical outcomes plus declared feature-availability assumptions | Relative forecasting performance under those assumptions |
| Historical execution replay | Authentic timestamped quotes/state/availability, exact rules, costs and fill model | Historical estimated realizable return, with assumptions |
| Prospective shadow/paper evaluation | Forecast and decision captured before outcome, usable quote captured at decision | Live out-of-sample forecast and paper execution evidence |

Do not merge these tracks into one ROI. Missing historical quotes are a limitation to record, not a reason to assign -110.

## Metrics

For binary event labels `y` and predictions `p`, use Brier `mean((p-y)^2)` and log loss. For multiway results, use explicitly defined multiclass scores. Normalize market probabilities over the complete applicable outcome set. For run/wicket distributions use CRPS or a discrete ranked probability score, plus predictive interval coverage/width and log scores for observed counts where numerically supported. [Proper scoring framework, R9](https://sites.stat.washington.edu/people/raftery/Research/PDF/Gneiting2007jasa.pdf).

Report model-minus-baseline score differences on the same observations, including market-only at the same horizon when available. Negative differences in loss are better. Compute paired intervals by resampling matches or time blocks; keep both models and all related predictions in the same sampled cluster. For in-play, report per-match-weighted scores and state/phase breakdowns so long games do not dominate.

Calibration: probability-bin counts and intervals, logistic recalibration slope/intercept, and event-frequency checks around the offered lines. Report coverage/missingness for every metric. Null denotes unknown; zero denotes an observed zero. Brier 0.20 is not universally good: its usefulness depends on the base rate and benchmark.

Segment by the exact release scope (`market`, `format`, `gender`, competition set, horizon, rules/model/policy version), with diagnostic breakdowns by innings, role, venue, line, era, rain, and coverage. Do not require a statistically impossible sample in every cross-product cell; sparse cells are shown as sparse and cannot independently authorize broader release.

## Price, edge and expected value

Persist raw American/decimal odds and separately derived margin-removed probabilities. With decimal odds `d`, unit stake, win/loss/push/void probabilities that sum to one, and no fees:

```text
EV = p_win * (d - 1) - p_loss
```

For a fully resolved binary contract this becomes `p*d - 1`. For a single isolated wager charged commission `c` on winnings, use `p_win*(d-1)*(1-c) - p_loss - expected_other_cost`. Exchange portfolios generally charge commission on net market winnings; their simulator must aggregate market P/L before commission. Do not subtract a made-up universal spread or fee.

The selection policy is an explicit versioned object. It requires an eligible model/evidence scope, exact current contract, sufficient freshness/coverage, supported rules, and a positive conservative EV after applicable costs. Estimate probability/EV uncertainty from time-block refits or a validated posterior; calibration error is not zero just because the model returns a precise number.

Choose candidate EV thresholds only on the policy-selection window. Record every threshold/model/market tried. Include fixed flat paper stakes first. Probability-market disagreement, expected ROI, mean-minus-line, and confidence interval are distinct fields.

## Settlement and return accounting

Separate sporting outcome, market outcome, and monetary result. An unpriced forecast can be scored against its statistical target, but has null P/L whether it wins or loses. A missing/ambiguous official result remains unresolved. Settlement must be idempotent and support append-only corrections.

| Case | Required treatment |
| --- | --- |
| Winner | Resolve exact event and selection; apply tie, eliminator, no-result and draw rules |
| Total/prop at integer line | Equality is push if contract specifies; preserve point mass |
| Player did not play/bat/bowl | Apply that market's participation rules, not a global assumption |
| Rain/reduced overs/retirement | Apply exact rule version and unconditional-determination provisions where applicable |
| Super over | Include in official winner only as specified; exclude/include statistical markets according to recorded rules |
| Top-player tie | Apply documented tie-break or dead-heat reduction; for a simple k-way dead heat the unit-stake return is `d/k - 1`, not `(d-1)/k` |
| Missing price | Market result may resolve; P/L stays null |
| Repeated forecasts | Score predeclared horizons; do not count repeated snapshots as repeated bets |

Version settlement from the applicable [bookmaker rules](https://sportsbook.draftkings.com/es/help/sport-rules/cricket). Keep rule source/effective date and jurisdiction in the contract. Unknown rules cause abstention.

Report net P/L, accepted stake/exposure, voided stake, settled turnover, ROI, max drawdown, number of unique matches, decisions, fills/rejections, and unresolved share. Declare ROI denominator: recommended primary fixed-odds ROI is net P/L / settled non-void stake, including pushes; also report return on all submitted paper stake. Lay exposure needs its own liability convention. Report flat-stake results separately from any later sizing strategy.

## Closing line value

CLV requires a later, independently captured **pre-start closing quote for the same contract**, from a declared reference book/consensus and with the same settlement basis. The entry quote is not its own close.

Useful separate metrics:

- `clv_probability = fair_probability_close - fair_probability_entry` for the selected side, using the same normalization method and comparable reference series.
- `clv_price_ratio = taken_decimal_price / closing_decimal_price - 1` for the same book/contract/line where meaningful.

When a totals line changes, do not compare the price at 169.5 to the price at 174.5 as if they were the same contract. Use a documented closing distribution to evaluate the entry line, report line movement separately, or leave price CLV null. In-play close-to-match-start CLV is not applicable; use a separately named, predefined post-decision markout aligned to state/latency and avoid treating outcome information as a closing benchmark.

Positive CLV is corroboration, not proof of profitable execution or accurate true probabilities. A market may itself be biased; missing close coverage must be visible.

## Release gates

Replace `release_gate(records)` with `evaluate_release(evidence, scope, criteria)`; criteria and evidence must be versioned. Proposed policy:

1. **Integrity:** exact IDs, source/timestamp provenance, correct rules, valid finite probabilities, no test contamination, model/features/evidence hash linkage, no duplicate decisions. These are hard gates.
2. **Predictive value:** forward paired improvement over a declared simple baseline; market-informed winner models additionally demonstrate incremental loss reduction against market-only. A no-improvement result remains research-only.
3. **Distribution quality:** calibrated relevant line events, defensible tail support, acceptable interval coverage and opportunity diagnostics; tolerance set before the holdout.
4. **Betting evidence:** authentic prices, modeled execution/costs, a frozen selection rule, adequate independent match support, positive net ROI with an interval excluding zero under the predeclared conservative method, and a sensitivity analysis to worse fills. Do not promote from a win-rate interval alone.
5. **Corroboration:** comparable positive CLV where a valid close exists; analyze missingness and book/era concentration. No fake CLV substitute for unsupported markets.
6. **Prospective confirmation:** sufficient untouched, prospectively logged paper evidence; no integrity regression, operational stale-state/fill failure, or unexplained concentrated return.

The existing “two seasons and 300 bets” can remain minimum descriptive support checks, but neither is sufficient and 300 rows must not include duplicated forecasts. Require meaningful unique-match coverage and plan sample size around the smallest useful net edge. Illustratively, with independent unit-return SD 0.95, 300 observations have an approximate 95% ROI half-width of 10.8 percentage points. A 3-point half-width needs roughly 3,853 independent observations. This is an interval-width illustration, not a power calculation; correlated props require more evidence or clustered estimates.

Multiple markets/models/thresholds inflate false discoveries. Predeclare the small primary experiment set; keep the broader exploration exploratory; use a fresh holdout or a multiple-comparison adjustment for formal claims. Monitoring should use fixed review intervals or a predeclared sequential method, not daily significance hunting.

## Staking and portfolio dependence

Keep the app's no-Kelly policy for unvalidated research. Flat paper stakes make model comparisons interpretable. If a market eventually qualifies, evaluate conservative capped sizing on held-out data and joint match-level risk; do not optimize stakes on the same sample used to claim an edge. [R13](https://stanford.edu/~boyd/papers/kelly.html) supplies risk-aware theory, not verified parameters for this app.

Treat batter over, team over, and opponent bowler under in the same match as related exposures. Initial paper policy should cap the number of correlated decisions per match and report combined outcomes. Parlays remain excluded until a validated joint probability and actual payout model exist.
