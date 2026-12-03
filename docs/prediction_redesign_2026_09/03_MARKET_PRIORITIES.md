# Market priorities

**Investigate a small number of precisely defined markets first. More markets create more chances to fit noise, and additional bets from one match do not create independent evidence.** These rankings are engineering/research priorities, not claims of an established edge.

## Recommended order

| Priority | Market / exact target | Why investigate | Model | Main obstacle | Initial decision |
| --- | --- | --- | --- | --- | --- |
| 1 | Batting-first team innings runs O/U | Clear target; less chase-termination complexity; venue and XI can be measured | Conditional empirical distribution, quantile model, then joint simulator | Real line/side prices; reduced-overs settlement | First distributional research market |
| 1 | First-innings powerplay runs O/U | Short, defined exposure; expected openers and new-ball attack matter | Phase count distribution, then delivery simulator | Powerplay rule/version and complete phase data; prices | Alongside first-innings totals if feed exists |
| 2 | Batter innings runs O/U, initially expected top three after XI | Role and opportunity information can differ from raw career averages | Participation/position mixture plus runs/dismissal model | Confirmed player identity, role changes, applicable non-participation rules, historical quotes | Preferred initial player market |
| 2 | Bowler innings wickets O/U or 1+ | Separates bowling allocation from wicket-taking ability | Workload mixture plus overdispersed wicket distribution | Bowling quota, impact-sub risk, injury, bowling-first/chasing truncation | Start with stable expected workloads |
| 3 | Batter head-to-head runs | Direct historical betting evidence exists (R1); relative outcomes may remove some common conditions | Joint samples for both players, with tie and participation settlement | Thin price history, price movement, dependence | Challenger after individual props work |
| 3 | Batter fours/sixes, team boundaries | Per-delivery scoring style and bowling matchups are measurable | Boundary event model × opportunity, joint simulation | Rare tails, stadium/era change, boundary definition, price availability | Paper experiment after runs models |
| 3 | Match winner | Best available baseline market; useful for validating team and player signal | Elo/logistic, calibrated trees, market-informed model | Already embeds broad information; two-way/three-way contract distinctions | Keep benchmark; retain disabled betting policy |
| 4 | Full match runs; batting-second team totals | Model must stop a successful chase; first and second innings are dependent | Joint two-innings simulation | `2 × first innings − 10` is invalid; rain rules | Defer until simulator passes tests |
| 4 | Top batter/top bowler | Uses the whole lineup distribution | Joint rankings and bookmaker tie-break/dead-heat payout | Multiway margin, tie probabilities, role uncertainty | Defer; never normalize independent 1+ probabilities into rankings |
| 4 | In-play winner / end-of-over totals | Public research supports state-based models and historical pricing hypotheses (R2/R8) | Smooth logistic benchmark and state simulator | Latency, suspensions, available depth, DLS, historical state/price synchronization | No live recommendations until execution replay exists |
| 5 | Extras, run-outs, next-ball result, dismissal method, hat-tricks | Potentially priceable but generally sparse or operationally demanding here | Dedicated event model | Small effective sample, rule ambiguity, feed delay, rare events | No initial implementation |
| 5 | Toss winner, same-game parlays, season futures | No demonstrated incremental signal or suitable dependence/season model in the audit | Separate systems required | Toss randomness; dependence; squad/format changes; locked capital | Exclude from first release |

Powerplay and first-innings totals can share modelling infrastructure but must have separate evidence, contract definitions, and release decisions. The priorities above assume prices are obtainable. If not, run unpriced forecast research and collect prices prospectively; do not manufacture historical lines.

## What players to model

Use full eligible squads and confirmed lineups in the data layer. For the first prop experiment, predeclare a narrower selection universe: expected top-three batters and bowlers with a stable allocation distribution. This reduces opportunity uncertainty without cherry-picking based on realized performance.

Record the expected batting position distribution at the decision time. A confirmed XI does not confirm batting order, bowling spell assignment, or whether an impact substitute will bat/bowl. Expected role must therefore remain probabilistic. Do not exclude a selected player from a backtest because they later failed to bat or bowl; apply the actual market's rules.

Start with IPL men's T20 because the repository has its deepest integration there, not because the audit establishes it as the most profitable competition. Train cross-league player priors only after validating identity, rule, competition-strength, and chronology alignment. Women's T20, ODI, Hundred, and Test require their own model scopes and release evidence. A model that pools data hierarchically is different from blindly applying IPL coefficients to every format.

## The distinction between a good player and a good bet

Each decision needs:

1. An exact contract: player/team, innings, market, line, side, book, and rules.
2. A probability or payout distribution conditional on information available at that moment.
3. An executable price for that same contract and timestamp.
4. Evidence that this model and decision rule generalize to that scope.

An illustrative distribution with 65% probability of 0 runs and 35% probability of 80 runs has mean 28. Its probability of going over 24.5 is only 35%. A mean above the line does not justify an over. At decimal 1.90, that over has expected unit profit `0.35 × 1.90 − 1 = −0.335`. This is a mathematical example, not an empirical cricket distribution.

Similarly, beating a bookmaker's **margin-removed** probability is not enough to make money. With both sides priced at 1.90, normalized probabilities are 50/50, but break-even is 52.63%. A 51% estimate has a positive disagreement with the normalized market and negative expected profit.

## Feed feasibility must precede betting expansion

The current implementation requests only `h2h`, filters to DraftKings, and keeps no reliable closing series. The provider documents mainly match-winner cricket coverage ([R15](https://the-odds-api.com/sports/cricket-odds.html)). A new `markets` string alone is not a complete props integration.

Add a coverage report keyed by provider, competition, bookmaker, jurisdiction, market, season, and decision horizon. For each, record discovered events, available selections, complete opposing-price sets, timestamps, historical start/end dates, settlement-rule availability, quote update frequency, and any usable stake/depth information.

Two implementable paths:

- **Existing feed:** build winner benchmarks and price collection; keep other models as unpriced forecast research.
- **Verified licensed secondary feed or auditable imports:** enable props/totals *research* only for the actually covered contracts. Imports need timestamp provenance; a spreadsheet entered today cannot retroactively become a historical quote.

Do not assume that another book, region, or exchange is accessible to the user. Research feeds can be reference prices; execution assumptions must use a book and market actually available for the intended deployment. No provider purchase or account change is part of this document delivery.

## Stop criteria

Retire a candidate if its benefit disappears under chronological calibration, simple-baseline comparison, realistic prices/costs, or role uncertainty; if its confidence interval remains too wide for the required edge; or if reliable quotes cannot be acquired. Keep a rejected-experiment log so the same failed idea is not repeatedly tested under different names.
