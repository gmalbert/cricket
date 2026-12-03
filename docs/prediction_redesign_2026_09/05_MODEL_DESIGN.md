# Model design

**Use a staged model tournament. Start with trustworthy baselines, then add player opportunity and distributional detail only when forward tests show value.** All parameter choices below are proposed research configurations, not fitted findings.

## Model registry and output contract

An artifact is scoped by `format`, `gender`, competition or explicitly trained competition set, target, horizon, rules version, and feature schema. It bundles the estimator, training-fitted transforms, calibration, support definition, data/code hashes, and evaluation evidence. No eligible artifact means abstention or a clearly labeled descriptive baseline.

Every forecast returns a discrete PMF/CDF or joint simulation samples when the target is counts, and an explicit outcome vector when the target is a result. Also return mean, median, predictive quantiles, participation/void scenarios where modelled, parameter uncertainty if available, and coverage/abstention information. A mean alone is insufficient for pricing.

## Winner model tournament

| Candidate | Inputs | Role |
| --- | --- | --- |
| W0 | Training-only competition/horizon base rate | Sanity benchmark; 50/50 is an additional reference, not the only baseline |
| W1 | Chronological Elo / regularized team-strength logistic | Small, explainable model with strong shrinkage for sparse teams |
| W2 | W1 + projected-XI batting/bowling strength + valid venue/toss context | Establish the incremental value of players and conditions |
| W3 | Shallow regularized boosted trees on the same point-in-time features | Retain XGBoost or LightGBM only if it improves the same forward task |
| W4 | Decision-time complete market outcome vector | Essential pricing/forecast benchmark; no claimed independent cricket signal |
| W5 | Market + independently trained cricket signal | Test incremental information beyond price |
| W6 | Joint match simulation | Later challenger providing cross-market consistency |

Use one registered team orientation independent of batting order. Test swap consistency: swapping sides must swap probability outputs, with role/home features swapped accordingly. Symmetric features or training-only orientation augmentation can enforce this; augmented versions of the same match remain in the same fold.

For binary resolved outcomes, a proposed market-residual model is:

```text
logit(p) = logit(p_market_at_cutoff) + b + g(point_in_time_cricket_features)
```

Penalize `b` and `g` toward zero so the market-only forecast is a nested baseline. An alternative is a regularized stack of chronological out-of-fold logits. Do not fit stacking weights on in-sample component predictions. Compare with the raw model and market-only benchmark; their errors are correlated, so a 50/50 average is not automatically helpful. If no decision-time price exists, W5 cannot run; select an explicitly validated price-free model instead.

For Test/first-class cricket, win/draw/loss requires a separate outcome model and time/rain/innings state. T20 regulation ties and no-results must also remain explicit in sporting simulations, even if the priced moneyline contract resolves the tie through an eliminator. Do not renormalize a missing draw away.

### Calibration

Fit only on earlier held-out predictions. Compare uncalibrated, sigmoid, and beta calibration; try isotonic only with enough independent support. The [beta-calibration paper](https://proceedings.mlr.press/v54/kull17a.html) motivates a candidate, not a guaranteed improvement for this data.

Calibration reports include raw and calibrated log loss/Brier, reliability bins with counts/intervals, and logistic recalibration intercept/slope. Estimate the latter from outcomes versus `logit(p)`; unweighted least squares through binned points is not the same diagnostic. Sparse/one-class calibration sets must return unavailable diagnostics or shrink to a pooled, earlier-data calibrator.

## First-innings and powerplay totals

Build explicit targets for batting team, innings and phase. A pre-toss first-innings forecast mixes both batting-order scenarios; post-toss inference chooses the known one. For example, `P(R <= r) = sum_s P(s | information_at_cutoff) F_s(r)` over toss/lineup/role scenarios. Scenario probabilities must be estimated or declared, not arbitrary post-hoc boosts.

Compare:

- **T0:** Recency-weighted empirical score distribution pooled by competition, venue and season, with shrinkage. This is the first usable distribution baseline.
- **T1:** Distribution regression using actual phase/attack/XI inputs. Compare overdispersed count models and a suitably constrained conditional score distribution. Assess bounded or nonnegative support and tails, not just mean error.
- **T2:** Quantile boosting on a predeclared quantile grid. Enforce monotonic quantiles and define an explicit integer CDF/tail interpolation before deriving prices. A few quantiles alone do not identify every prop probability.
- **T3:** Joint delivery simulation, described below.
- **Optional:** NGBoost as a probabilistic-regression experiment ([R12](https://proceedings.mlr.press/v119/duan20a.html)). Do not assume its default continuous family is appropriate for all cricket counts.

Choose by forward CRPS plus line-event Brier/log loss where real lines exist, interval coverage, and stability. Report MAE of the median and RMSE of the mean as secondary diagnostics. Compare on identical match subsets. Avoid an arbitrary universal “good MAE” threshold across powerplay, T20 totals, and ODI totals.

## Batter runs

The modelling target is **the runs relevant to the specific market**, usually completed innings runs under its participation and interruption rules. A not-out score is a valid observed final score for such a target; it is censored evidence only when fitting a latent time-to-dismissal process. This distinction prevents survival modelling from inventing runs beyond the end of a chase.

Proposed factorization:

```text
lineup participation / substitution scenario
    -> batting-position and entry-state distribution
    -> opportunities until dismissal or innings termination
    -> bat-run increments given player, opponent, phase and state
    -> completed runs and market settlement outcome
```

Models:

1. **P0:** Shrunk empirical completed-score distribution conditional on role/position and innings, including actual zero scores and correct participation state.
2. **P1:** Hurdle/mixture distribution: did-bat probability, role/opportunity, then an overdispersed count distribution for completed runs. Fit distribution parameters, not a mean plus a guessed variance. Validate duck frequency, right tail and key market thresholds.
3. **P2:** Joint scoring and dismissal model with context-dependent hazard and scoring events. Handle non-striker run-outs, partner strike share, innings end, and target completion. The Test survival literature ([R6](https://arxiv.org/abs/1609.04078), [R7](https://arxiv.org/abs/1908.11490)) motivates the structure; modern T20 performance must be established separately.

Use partial pooling across batter, role, competition and format. Learn opposing bowling-strength/style effects before fitting individual pair interactions. Separate a player's long-term ability from short-term recency and current-innings adaptation. Compare stationary, decayed and dynamic ability models without using future innings to smooth past forecasts.

For a run line `L`, calculate over/under/push from the **same** distribution. For a half-integer line, `P(over) = 1 - F(floor(L))`. For an integer line, `P(push) = P(R=L)` and neither over nor under includes it. No-bat/retirement/rain conditions pass through the settlement contract, not an assumed universal loss or void rule.

## Bowler wickets

The current helper's fixed four balls per opponent must be removed. Predict opportunity before wickets:

```text
P(W=k | x) = sum_a P(allocation=a | x) * P(W=k | allocation=a, x)
```

An allocation includes legal balls, attempted deliveries, phases, opposing batting exposure, and probability of no bowling. For full T20 innings, legal-ball quotas and bowler-switch rules are enforced by the competition profile; illegal deliveries can create additional attempts and, in some cases, dismissals. A legal-ball-only Bernoulli model misses those cases.

Compare a workload-conditioned, capped overdispersed count baseline with a delivery-level wicket hazard. Poisson is a benchmark, not a settled assumption. A beta-binomial can model an appropriate finite number of eligible opportunities; validate its opportunity definition and dispersion instead of equating all opportunities with legal balls. A later joint simulation enforces the whole team's remaining wickets and exposure limits.

Output `P(0)`, `P(1)`, `P(2)`, `P(3+)`, full PMF, expected legal balls, phase shares, and their uncertainty. Estimate **credited bowler wickets**, not all dismissals. Account for batting-first versus bowling-first exposure, target-induced early finish, and substitute/injury scenarios. Do not hardcode a universal pitch multiplier.

## Joint delivery simulation

The eventual common engine samples a coherent match trajectory and derives totals, runs, wickets, boundaries, head-to-heads, and winner from it. This is an architecture informed by [R5](https://www.sfu.ca/~tswartz/papers/t20sim.pdf) and [R4](https://theanalyst.com/articles/introducing-cricket-simulation-models), not a claim of reproducing either implementation.

State must include innings, legal balls, attempts, runs, wickets, striker/non-striker, eligible batting order, bowler/quota history, target, rules and interruption state. Sample legal/illegal delivery and a compatible joint event tuple: bat runs, extras, wicket type, dismissed player and strike transition. Reject impossible combinations instead of relying on eight exclusive labels.

Implementation requirements:

1. Sample shared conditions and player-ability parameters once per trajectory or posterior draw, not independently for every prop.
2. Sample lineup/position and bowling policies from information known at the cutoff; never use realized future allocations.
3. Apply exact cricket state transitions, including extras, free-hit restrictions, strike changes, bowling quotas, substitutions, and terminating states supported by the rules profile.
4. Stop on innings completion/all-out/target achieved. Resolve ties using the competition and market contract. Unsupported DLS changes cause abstention, not improvised revised targets.
5. Return joint samples keyed by simulation ID. Head-to-head probabilities and top-player/dead-heat payoffs are computed from those same samples.
6. Validate delivery and aggregate distributions. Good next-ball classification does not automatically produce realistic totals or tails.

Use repeated seeds to estimate Monte Carlo error; distinguish it from uncertainty about model parameters and from the predictive spread of match outcomes. At `p=.5`, 10,000 independent simulation draws give probability Monte Carlo standard error about 0.005; that is not a model confidence interval. Increase simulations until numerical error is small relative to the proposed betting edge. Do not create “90% confidence” by adding normal noise to a hardcoded win probability.

## In-play and advanced features

Before the simulator, use a regularized live logistic benchmark with smooth functions/interactions of legal balls remaining, wickets, runs needed, prior strength and innings. [R8](https://www.sciencedirect.com/science/article/abs/pii/S0169207015000618) supports investigating smooth state dependence. Fit on pre-delivery states; terminal states are handled by rules, not a clipped sigmoid.

Keep Test, Hundred, weather/DLS event modelling, richer spatial ball tracking, neural sequence models, and tactical reinforcement learning as separate experiments. They are not prerequisites for the first reliable T20 totals/prop system. Availability/news text can provide sourced structured inputs; generated prose is never an independent numerical signal or a calibration mechanism.
