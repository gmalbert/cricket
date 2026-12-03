# Cricket prediction redesign

Research and repository audit: **23 September 2026**.

**Recommendation: rebuild the measurement and data foundations, then compare simple calibrated models with player-level distribution models. Prioritize first-innings totals and powerplay totals for the first research release, with batter runs and bowler wickets next if usable prices and lineup data can be obtained. Keep match-winner predictions as a benchmark; there is currently no verified basis for enabling any betting market.**

This is a documentation-first redesign and complete implementation specification. It does **not** claim that the proposed models have been trained, that their predictive performance has improved, or that a profitable strategy has been established. The code blocks are proposed interfaces and reference algorithms, not installed application changes. Existing application edits were present before this review and have been preserved.

## Read in this order

| File | Purpose |
| --- | --- |
| [01 — Current system audit](01_CURRENT_SYSTEM_AUDIT.md) | Verified defects, existing performance evidence, and reproducible local checks |
| [02 — Research and evidence](02_RESEARCH_AND_EVIDENCE.md) | Research papers, practitioner methods, reported successes, limitations, and sources |
| [03 — Market priorities](03_MARKET_PRIORITIES.md) | Which cricket markets to investigate, why, and which to defer |
| [04 — Data and statistics](04_DATA_AND_STATISTICS.md) | Point-in-time datasets, cricket scoring semantics, and feature definitions |
| [05 — Model design](05_MODEL_DESIGN.md) | Baselines, calibration, player opportunity models, distributions, and simulation |
| [06 — Evaluation and betting decisions](06_EVALUATION_AND_DECISIONS.md) | Forward testing, realistic returns, settlement, uncertainty, and release gates |
| [07 — Complete coding change plan](07_CODING_CHANGE_PLAN.md) | Ordered work packages with exact existing/new files, interfaces, and acceptance criteria |
| [08 — Contracts and reference algorithms](08_CONTRACTS_AND_ALGORITHMS.md) | Data schemas, API contracts, probability/price calculations, and replay pseudocode |
| [09 — Tests and rollout](09_TESTS_AND_ROLLOUT.md) | Concrete regression cases, experiments, deployment wiring, rollback, and completion checklist |

## What changes the recommendation most

1. **Current evaluation cannot reliably measure improvement.** A local diagnostic made the existing release gate pass a strategy with a return of -100%. Other checks reproduced wrong-match settlement and mislabeled closing line value. These are implementation defects, not evidence that cricket itself is unpredictable. [Audit](01_CURRENT_SYSTEM_AUDIT.md).
2. **The existing winner model is trained and served different features.** Synthetic phase statistics, inconsistent team orientation, IPL-only training across broader fixtures, and unlearned context multipliers undermine model tuning. Replacing XGBoost with a more complex algorithm before fixing this would leave the main problems intact.
3. **Props require probabilities and opportunity.** A predicted mean of 30 runs cannot by itself price an over-24.5 bet. The redesign models batting participation, position, innings termination, dismissal risk, and scoring; bowling forecasts model legal-ball allocation and credited wickets. These are engineering hypotheses to test, informed by the literature in [02](02_RESEARCH_AND_EVIDENCE.md).
4. **Price availability determines the implementable market.** The connected provider documents mainly match-winner cricket odds. Historical match-winner coverage does not establish historical cricket prop coverage. The first delivery must therefore include a market-coverage audit and append-only price capture. [Provider documentation](https://the-odds-api.com/sports/cricket-odds.html).
5. **Success means beating appropriate forecasts and executable prices.** Accuracy, forecast calibration, and net betting returns answer different questions. Use log loss/Brier or distribution scores for model selection, then test a frozen selection rule at captured prices with realistic settlement and costs.

## Recommended delivery sequence

| Stage | Concrete result | Condition to proceed |
| --- | --- | --- |
| 0 | Fix identities, scoring, ledger integrity, false metrics, and release-gate defects | Regression fixtures pass; no fabricated evidence |
| 1 | Versioned historical matches/deliveries, price snapshots, shared feature builder, baseline replay | Every feature has a cutoff and every target has a reliable definition |
| 2 | Calibrated winner baselines; first-innings and powerplay distributions | Forward score improvements over simple baselines are reproducible |
| 3 | Batter-run and bowler-wicket distributions | Player IDs, roles, actual market prices, and settlement rules are available |
| 4 | Joint match simulation; head-to-head, boundary, and live experiments | Distribution and execution tests support the additional complexity |
| 5 | Prospective paper operation; separately reviewed market promotion | Market-specific evidence passes the gates in [06](06_EVALUATION_AND_DECISIONS.md) |

Do not budget the project around a promised win rate or ROI. A technically successful outcome may be better forecasts and a measured conclusion that a particular market offers no usable edge.

## Scope and evidence boundaries

- Audited the **working tree**, including pre-existing uncommitted and untracked changes, based on Git HEAD `7a1979a001aef57a957443f64a6450b858191361`.
- Examined the local performance artifact and production manifest; neither is evidence of the current deployed system's performance as of September.
- Ran focused in-memory defect reproductions using the bundled Python runtime. No production pipeline, paid odds request, bet placement, model retraining, or deployment was performed.
- The available runtime lacked `pytest`, `pyarrow`, `scikit-learn`, `xgboost`, and `lightgbm`; this review therefore makes no fresh full-backtest or test-suite claim.
- Research distinguishes peer-reviewed modelling evidence, old historical betting returns, vendor descriptions, provider capabilities, and original recommendations. No source establishes that these changes will be profitable in today's markets.
- Source IDs such as **R1** refer to the annotated bibliography in [02](02_RESEARCH_AND_EVIDENCE.md). All sources were consulted on 23 September 2026; access limitations are stated there.
