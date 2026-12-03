# Current-model backtest audit (2026)

## Verdict

The generated performance artifact labels itself non-mock, but the production manifest records zero prediction-log rows, zero settlements, and zero odds events. Its IPL 2025 summary is 45.8% winner accuracy, -9.0% winner ROI, 61.4-run totals MAE, and +12.0% totals ROI over 72 matches; IPL 2024 was 40.8%, -15.6%, 63.3, and +5.4%. ROI is generated from a standard -110 payoff proxy rather than captured market prices, so it is a diagnostic break-even simulation, not realizable sportsbook return. Props metrics are zeros, not results.

## Changes justified by the result

1. Stop match-winner betting: two recent seasons are below 50% and negative under the generous uniform-price proxy.
2. Rebuild the replay using pre-toss and post-toss feature cutoffs, chronological season windows, team/league hierarchies, and no future player aggregates.
3. Validate totals against actual line/odds snapshots. A 61-run MAE is too coarse to trust the claimed positive totals ROI.
4. Persist every production prediction and reconcile automatically; the current zero-row ledger prevents live accountability.

## Betting strategy decision

- **Winner:** disabled pending market-relative calibration.
- **Totals/team totals:** research-only; test by format, venue, innings, toss state, and line bucket with pushes.
- **Player props:** unavailable; require lineup/role certainty and distributional models, not zero placeholders.
- **In-play:** outside this backtest; latency and state snapshots must be modeled separately.
- **Futures/parlays:** no validated probabilities or dependence model.
- **Staking:** flat paper stakes; no Kelly.

## Release gate

Two forward seasons, real timestamped odds, 300+ settled bets per promoted market, positive CLV, and probability/ROI intervals reported separately for T20, ODI, Test, league, toss state, and pre/post-lineup forecasts.
