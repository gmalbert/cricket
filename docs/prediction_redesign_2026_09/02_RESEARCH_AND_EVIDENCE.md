# Research and evidence

Consulted 23 September 2026. This is a targeted review of primary research and provider documentation, not an exhaustive systematic review. Selection favored probabilistic forecasts, cricket-specific mechanisms, actual price comparisons, reproducible methods, and clear evaluation design. Search-engine crawl dates were not treated as publication dates.

**The evidence favors modelling opportunity, player ability, match state, and uncertainty. It does not establish a universally profitable cricket market or a superior off-the-shelf classifier.** Recommendations in the other documents are our proposed design and experiments, not results already demonstrated in this repository.

## What has actually worked elsewhere

| Evidence | What the source reports | Limits and decision |
| --- | --- | --- |
| **R1: Bailey & Clarke (2004), player head-to-head runs** | Author-reported 99 actual wagers during the 2003 World Cup returned 16%; theoretical returns were higher and reduced by price changes before placement | One old tournament, modest dependent sample, author report rather than audited modern record. Test player head-to-head only after modelling both players jointly and capturing executable quotes |
| **R2: Norton, Gray & Faff (2015), ODI in-play** | 186 odds-covered out-of-sample games. A restricted first-innings wicket strategy returned 20.8% after commission on 300 trades; it required model probability 40–60% and a tight spread | Historical exchange study; many strategy variants and multiple trades per match. Quarantined games are not the same as strict calendar-forward validation. Replicate only with modern latency/depth data, match-cluster inference, and frozen selection |
| **R3: Easton & Uylangco, in-play market behavior** | More than 8,000 delivery news events showed rapid incorporation of news and some subsequent price drift | Microstructure evidence, not a ready-made net-profit strategy. Fast state/price alignment is essential |
| **R4: Opta/Stats Perform (2022), commercial simulation** | Describes a linked system of win probability, projected score, and player/venue ability ratings adjusted for context and opposition | Evidence of a deployed methodology, not public proof of bettor profitability. Borrow the architecture; do not copy undocumented coefficients |

The full R2 table also contains losing strategies. Its selected successful row is a reason to investigate a specific mechanism, not permission to bet after every wicket. R1 directly illustrates execution risk: a price captured earlier is not necessarily the price available when a decision is acted on.

## Forecasting methods to adopt or challenge

| Source | Supported modelling idea | Proposed use and boundary |
| --- | --- | --- |
| **R5: Davis, Perera & Swartz (2015)** | T20 delivery simulation with empirical-Bayes pooling, overs/wickets context, batter/bowler effects, and chase-target adjustment; goodness-of-fit checks | Hierarchical delivery model and joint simulation challenger. Its 250-game, 2005–2013 international sample is not contemporary IPL validation |
| **R6: Stevenson & Brewer (2017)** | Hierarchical survival model for Test batting ability and within-innings adaptation | Distinguish dismissal risk from scoring rate; pool sparse players. T20 transfer is a hypothesis, not an established result |
| **R7: Stevenson & Brewer (2021)** | Time-varying batting ability using a Gaussian process; compares predictive ability with traditional summaries and ICC ratings | Test recency weighting and dynamic skill before expensive GP fitting; do not use a player's future career to rate their past |
| **R8: Asif & McHale (2016)** | ODI logistic coefficients evolve smoothly through a match; example forecasts resemble market probabilities | A parsimonious live benchmark. Similarity in two illustrated matches does not establish persistent market outperformance |
| **R9: Gneiting & Raftery (2007)** | Proper scoring rules for evaluating probability distributions | Use log loss/Brier for events and CRPS for run/wicket distributions. Report calibration and sharpness; accuracy alone is insufficient |
| **R10: Kull, Silva Filho & Flach (2017)** | Beta calibration; isotonic can overfit small samples; calibration can also worsen forecasts | Compare no calibration, sigmoid, beta, and sufficiently supported isotonic on strictly later calibration data |
| **R11: Štrumbelj (2014)** | Bookmaker choice and margin-removal method affect forecast quality across several sports | Store raw prices; compare proportional, power, and, where appropriate, Shin transforms. This is not cricket-specific proof that Shin is best |
| **R12: Duan et al. (2020), NGBoost** | Boosting conditional distribution parameters rather than only a mean | Optional distributional-regression challenger for totals, subject to tail/support tests; not a required dependency for the first release |
| **R13: Busseti, Ryu & Boyd (2016)** | Explicit growth/drawdown tradeoffs in a Kelly framework | Defer sizing optimization until the probabilities and execution are trustworthy; portfolio dependence matters |

Do not equate goodness of fit, a model's in-sample accuracy, a vendor's deployment, or a published profitable historical strategy with future profit for this app. Millions of deliveries still represent far fewer independent matches. Neural networks or large ensembles must earn their complexity against the same chronological baselines.

## Data and market evidence

**R14: Cricsheet JSON documentation.** Provides match outcomes, player registries, toss information, innings, deliveries, extras, wickets, and related metadata. Use these fields rather than reconstructing official outcomes from totals. Historical recorded XIs do not establish when the XI became public. The archive is a match-history source, not a historical executable-odds feed. [Format documentation](https://cricsheet.org/format/json/).

**R15: The Odds API cricket coverage.** Documents primarily match-winner odds and paid historical cricket coverage, including IPL from 2020. This does not establish cricket player-prop availability for DraftKings. Generic additional-market endpoints must not be assumed to cover every sport. [Cricket coverage](https://the-odds-api.com/sports/cricket-odds.html), [v4 documentation](https://the-odds-api.com/liveapi/guides/v4/).

**R16: DraftKings cricket rules.** The indexed rules distinguish official-result settlement, super-over treatment, player participation, and weather/format-specific market conditions. Store the exact applicable bookmaker/jurisdiction/rule version before supporting a contract. General sportsbook market categories are not evidence of current API availability. [Cricket rules](https://sportsbook.draftkings.com/es/help/sport-rules/cricket).

**R17: ICC playing conditions.** Cricket rules differ by format, competition, and effective date. The 2026 men's T20 World Cup document specifies a four-over bowler limit in a full innings and separate reduced-overs provisions. Implement a rules profile rather than global constants. [Current document index](https://www.icc-cricket.com/about/cricket/rules-and-regulations/playing-conditions), [2026 T20 World Cup conditions](https://images.icc-cricket.com/image/upload/prd/igqt8cceiusrtat0ru5u.pdf).

## Annotated bibliography and access record

The notes above and below refer to the same studies; duplicate links are alternatives, not independent corroboration.

1. **R1 — Michael J. Bailey & Stephen R. Clarke (2004).** *Market Inefficiencies in Player Head to Head Betting on the 2003 Cricket World Cup.* In *Economics, Management and Optimization in Sports*. DOI: [10.1007/978-3-540-24734-0_11](https://doi.org/10.1007/978-3-540-24734-0_11). Read author-uploaded text through the [ResearchGate record](https://www.researchgate.net/publication/264949566_Market_Inefficiencies_in_Player_Head_to_Head_Betting_on_the_2003_Cricket_World_Cup); institutional/conference PDF links were discoverable but could not be opened reliably. Return figure is the authors' report, not independently replicated here.
2. **R2 — Hugh Norton, Steve Gray & Robert Faff (2015).** *Yes, one-day international cricket 'in-play' trading strategies can be profitable!* *Journal of Banking & Finance* 61, S164–S176. DOI: [10.1016/j.jbankfin.2015.08.031](https://doi.org/10.1016/j.jbankfin.2015.08.031). Read the [accepted manuscript](https://pure.bond.edu.au/ws/portalfiles/portal/83703831/AM_Yes_One_day_International_Cricket.pdf), especially research design, Table 4 and conclusion. Do not substitute the earlier 2014 SSRN version for the final study.
3. **R3 — Steve Easton & Katherine Uylangco.** *An Examination of In-Play Sports Betting Using One-Day Cricket Matches.* *Journal of Prediction Markets* 1(2), issue labeled 2007; website publication timestamp is 2012. DOI: [10.5750/jpm.v1i2.422](https://doi.org/10.5750/jpm.v1i2.422). Read [publisher abstract](https://www.ubplj.org/index.php/jpm/article/view/422), not the paywalled full article.
4. **R4 — Opta Analyst / Stats Perform (2022).** *Introducing Cricket Simulation Models.* Read [first-party methodology article](https://theanalyst.com/articles/introducing-cricket-simulation-models). Vendor methodology, not peer-reviewed performance evidence.
5. **R5 — Jack Davis, Harsha Perera & Tim B. Swartz (2015).** *A Simulator for Twenty20 Cricket.* *Australian & New Zealand Journal of Statistics* 57(1), 55–71. DOI: [10.1111/anzs.12109](https://doi.org/10.1111/anzs.12109). Read [author-hosted manuscript](https://www.sfu.ca/~tswartz/papers/t20sim.pdf), including sample description, model, and validation discussion.
6. **R6 — Oliver G. Stevenson & Brendon J. Brewer (2017).** *Bayesian survival analysis of batsmen in Test cricket.* *Journal of Quantitative Analysis in Sports* 13(1), 25–36. DOI: [10.1515/jqas-2016-0090](https://doi.org/10.1515/jqas-2016-0090). Read [publisher abstract](https://www.degruyterbrill.com/document/doi/10.1515/jqas-2016-0090/html) and [author preprint abstract](https://arxiv.org/abs/1609.04078); full numerical reanalysis not performed.
7. **R7 — Oliver G. Stevenson & Brendon J. Brewer (2021).** *Finding Your Feet: A Gaussian Process Model for Estimating the Abilities of Batsmen in Test Cricket.* *JRSS Series C* 70(2), 481–506. DOI: [10.1111/rssc.12470](https://doi.org/10.1111/rssc.12470). Read [revised preprint abstract](https://arxiv.org/abs/1908.11490) and [publisher text extract](https://academic.oup.com/jrsssc/article/70/2/481/7033927).
8. **R8 — Muhammad Asif & Ian G. McHale (2016).** *In-play forecasting of win probability in One-Day International cricket: A dynamic logistic regression model.* *International Journal of Forecasting* 32(1), 34–43. DOI: [10.1016/j.ijforecast.2015.02.005](https://doi.org/10.1016/j.ijforecast.2015.02.005). Read [publisher abstract/extract](https://www.sciencedirect.com/science/article/abs/pii/S0169207015000618); full article open requests failed. Conclusions here are limited to the methodology and illustration described there.
9. **R9 — Tilmann Gneiting & Adrian E. Raftery (2007).** *Strictly Proper Scoring Rules, Prediction, and Estimation.* *JASA* 102(477), 359–378. DOI: [10.1198/016214506000001437](https://doi.org/10.1198/016214506000001437). Consulted [author-hosted paper extract](https://sites.stat.washington.edu/people/raftery/Research/PDF/Gneiting2007jasa.pdf).
10. **R10 — Meelis Kull, Telmo Silva Filho & Peter Flach (2017).** *Beta calibration: a well-founded and easily implemented improvement on logistic calibration for binary classifiers.* AISTATS, PMLR 54, 623–631. Read [proceedings and paper extract](https://proceedings.mlr.press/v54/kull17a.html). Its cross-validation experiments do not authorize random splits for cricket time series.
11. **R11 — Erik Štrumbelj (2014).** *On determining probability forecasts from betting odds.* *International Journal of Forecasting* 30(4), 934–943. DOI: [10.1016/j.ijforecast.2014.02.008](https://doi.org/10.1016/j.ijforecast.2014.02.008). Read [publisher abstract and introduction extract](https://www.sciencedirect.com/science/article/pii/S0169207014000533); examined sports exclude cricket.
12. **R12 — Tony Duan, Anand Avati, Daisy Yi Ding, Khanh K. Thai, Sanjay Basu, Andrew Ng & Alejandro Schuler (2020).** *NGBoost: Natural Gradient Boosting for Probabilistic Prediction.* ICML, PMLR 119, 2690–2700. Read [proceedings abstract](https://proceedings.mlr.press/v119/duan20a.html) and [paper extract](https://proceedings.mlr.press/v119/duan20a/duan20a.pdf). Author ordering follows the PDF.
13. **R13 — Enzo Busseti, Ernest K. Ryu & Stephen Boyd (2016).** *Risk-Constrained Kelly Gambling.* *Journal of Investing* 25(3), 118–134. Read [authors' summary](https://stanford.edu/~boyd/papers/kelly.html) and [paper extract](https://web.stanford.edu/~boyd/papers/pdf/kelly.pdf). Theoretical risk constraints depend on modelling assumptions.
14. **R14–R17 — Data/provider/rule documentation**, linked above. Live provider coverage and jurisdiction-specific rules require rechecking at implementation. The DraftKings English page returned a navigation shell; rule details were available through the indexed first-party `/es/` page, which redirects. Capture and verify the applicable full rules before implementation.

## Evidence not used as proof

- Social-media accuracy claims and public hobby projects without reproducible event-time predictions, executable odds, and independent holdouts.
- Recent preprints on tactics or player profiling as proof of profitable pricing; a tactical model answers a different question.
- Generic sports-model calibration results as proof of cricket ROI.
- A provider's claim of a generic props endpoint as proof of cricket coverage.
- Assertions that smaller leagues, women's cricket, or props are automatically inefficient. Sparse data can remove any apparent advantage.

The most promising incremental advantage is **better measurement of player opportunity and known lineups, evaluated against the information already in the price**. This remains an inference to test.
