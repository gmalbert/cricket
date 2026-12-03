# Contracts and reference algorithms

Proposed contracts for the implementation in [07](07_CODING_CHANGE_PLAN.md). The Python block below is a standalone, standard-library reference for arithmetic and validation; it is **not a replacement for the full event, rules, model, or persistence system**. The SQL and replay snippets are design specifications, not migrations already applied.

## Common conventions

- `schema_version=2`; identifiers opaque and immutable; retain provider IDs and names separately.
- All times are aware UTC and serialized in one RFC 3339 format. Use an injected clock in tests.
- Store odds as decimal plus the raw source format/value. Preserve full numeric precision until display; canonicalize lines with `Decimal`, not binary-float stringification.
- `availability_basis`: `prospective_capture`, `historical_source_timestamp`, or `retrospective_archive`. Evaluation cannot upgrade a weaker basis merely because a field is populated.
- Distinguish `forecast_status` (`available`, `abstained`), `evidence_mode` (`retrospective_forecast`, `historical_execution`, `prospective_paper`), and `market_release_status` (`unavailable`, `research_only`, `enabled`).
- Statistical missing values are null. A missing wicket is not a wicket; a missing label is not a loss.

## Contract fields

### `MarketContract`

Required: `contract_id`, `event_id`, `market_type`, `period` (match/innings/phase), `innings`, `subject_id`, `opponent_subject_id` for head-to-head, `line_key` where relevant, `selection_set`, `bookmaker`, `jurisdiction`, `rules_id`, `currency` if relevant, and `sporting_target_id`.

Example exact target IDs: `innings_runs:1:team-A`, `powerplay_runs:1:team-A`, `batter_runs:1:player-X`, `bowler_wickets:2:player-Y`. Winner contract specifies regulation or final official result and whether draw/tie is an offered outcome. `selection_set` must be complete for margin removal; `contract_id` excludes changing price but includes changing line and rules.

Required rule settings: participation treatment, retirement/substitution treatment, super-over inclusion, rain/reduction thresholds and exceptions, tie/dead-heat rules, official result source, scheduled-date/reserve-day treatment and effective interval. Unknown settings mean unsupported contract.

### `QuoteSnapshot`

Required: `quote_id`, `contract_id`, `selection_id`, `provider`, `provider_event_id`, `provider_market_id`, `raw_price`, `raw_odds_format`, `decimal_price`, `source_updated_at` (nullable), `observed_at`, `source_snapshot_id`, `status` (open/suspended/closed), and `availability_basis`.

Optional: `provider_quote_id`, `max_stake`, `available_size`, `back_lay_side`, `min_stake`, `latency_estimate_ms`. Null depth means unknown execution capacity. A line/price is not executable merely because it was once present. Derived complete-market normalization is stored with method/version and input quote IDs.

### `FeatureSnapshot`

Required: `snapshot_id`, `event_id`, `subject_id`, `target_id`, `horizon`, `cutoff_at`, `schema_id`, `transform_version`, `values`, `source_refs`, `source_max_observed_at`, `availability_basis`, `coverage`, and `content_hash`.

`source_refs` records immutable source IDs and fields used, including modelled role scenarios. Future labels are never included. A historical descriptive target encoding or player rating is rebuilt inside each training fold; no globally fitted encoding is reused.

### `ModelArtifact`

Required: `model_id`, `code_hash`, `data_manifest_hash`, `config_hash`, `feature_schema_id`, `training_start`, `training_end`, `calibration_start/end`, `scope`, `model_family`, `package_versions`, `estimator_uri/hash`, `transform_uri/hash`, `calibrator_uri/hash` (nullable), `supported_outcomes`, `rules_ids`, `evidence_ids`, and `created_at`.

The model hash changes when data, preprocessing, calibration, parameters or rules change. Load only trusted artifacts produced by this project; a joblib file is executable serialization, not arbitrary data. Inference cannot silently refit, change support, or use a mismatched schema.

### `ForecastSnapshot`

Required: `forecast_id`, `event_id`, `subject_id`, `target_id`, `horizon`, `feature_snapshot_id`, `model_id`, `cutoff_at`, `generated_at`, `scope`, `distribution`, `uncertainty`, `forecast_status`, `abstention_reasons`, and `evidence_mode`.

`distribution` is one of:

```json
{"kind":"categorical","probabilities":{"team-A":0.57,"team-B":0.43},"conditioning":"resolved_two_way_contract"}
```

```json
{"kind":"integer_pmf","support":[0,1,2],"probabilities":[0.3,0.4,0.3],"tail_mass":0.0,"target":"illustrative_count_only"}
```

```json
{"kind":"joint_samples","sample_uri":"artifacts/run/samples.parquet","sample_hash":"content-hash","n":10000,"seed":42,"sample_id_column":"simulation_id"}
```

These are synthetic schema examples, not forecasts. Do not truncate a real distribution and renormalize away non-negligible tail mass. Either represent the tail with a defined model or expand support. Define whether uncertainty is predictive, parameter, calibration, or Monte Carlo; unsupported intervals are null.

### `Decision` and `SettlementEvent`

`Decision`: `decision_id`, `opportunity_id`, `forecast_id`, `contract_id`, `quote_id`, `selection_id`, `policy_id`, `decision_at`, `mode` (paper/released), `accepted_stake`, `risk_exposure`, `payout_expectation`, `ev_interval`, `coverage_checks`, `release_evidence_id`, `rejection_reasons`. A decision may be rejected and retained for denominator/selection auditing.

`SettlementEvent`: `settlement_id`, `decision_id` (nullable for forecast-only target observations), `forecast_id`, `result_revision_id`, `rules_id`, `outcome` (win/loss/push/void/dead_heat/unresolved), `target_actual`, `gross_profit`, `fees`, `net_profit`, `currency`, `settled_at`, `supersedes_id`.

Forecast-only observations get target scores without betting returns. A corrections view selects the newest valid settlement chain. Prior records remain immutable. The report must state whether it reflects first official results or latest corrected results.

## Minimal relational integrity skeleton

Create migrations around typed tables; the JSON payloads below retain optional metadata without weakening the key relationships. Application validation handles full schema/time/rules checks; SQL foreign keys and uniqueness protect persistence.

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE source_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    storage_uri TEXT NOT NULL
);
CREATE TABLE events (
    event_id TEXT PRIMARY KEY,
    competition TEXT NOT NULL,
    format TEXT NOT NULL,
    gender TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
CREATE TABLE contracts (
    contract_id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL REFERENCES events(event_id),
    rules_id TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
CREATE TABLE quotes (
    quote_id TEXT PRIMARY KEY,
    contract_id TEXT NOT NULL REFERENCES contracts(contract_id),
    selection_id TEXT NOT NULL,
    snapshot_id TEXT NOT NULL REFERENCES source_snapshots(snapshot_id),
    observed_at TEXT NOT NULL,
    decimal_price REAL NOT NULL CHECK (decimal_price > 1),
    payload_json TEXT NOT NULL
);
CREATE TABLE artifacts (
    model_id TEXT PRIMARY KEY,
    artifact_hash TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
CREATE TABLE features (
    feature_id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL REFERENCES events(event_id),
    cutoff_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
CREATE TABLE forecasts (
    forecast_id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL REFERENCES events(event_id),
    feature_id TEXT NOT NULL REFERENCES features(feature_id),
    model_id TEXT NOT NULL REFERENCES artifacts(model_id),
    cutoff_at TEXT NOT NULL,
    generated_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
CREATE TABLE decisions (
    decision_id TEXT PRIMARY KEY,
    opportunity_id TEXT NOT NULL,
    policy_id TEXT NOT NULL,
    forecast_id TEXT NOT NULL REFERENCES forecasts(forecast_id),
    contract_id TEXT NOT NULL REFERENCES contracts(contract_id),
    quote_id TEXT REFERENCES quotes(quote_id),
    payload_json TEXT NOT NULL,
    UNIQUE (opportunity_id, policy_id)
);
CREATE TABLE settlements (
    settlement_id TEXT PRIMARY KEY,
    forecast_id TEXT NOT NULL REFERENCES forecasts(forecast_id),
    decision_id TEXT REFERENCES decisions(decision_id),
    supersedes_id TEXT UNIQUE REFERENCES settlements(settlement_id),
    result_revision_id TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
CREATE INDEX quotes_asof ON quotes(contract_id, selection_id, observed_at);
CREATE INDEX forecasts_event ON forecasts(event_id, cutoff_at);
```

Add identity, lineup, weather, result revision, evidence, and promotion tables following the full dataset specification in [04](04_DATA_AND_STATISTICS.md). Cross-check that quote, contract, forecast and decision refer to the same event and compatible target/selection in one transaction; foreign keys alone do not enforce that invariant. Prevent update/delete on append-only records through repository methods and backend permissions. Do not impose uniqueness on `event_id` alone: different target/horizon forecasts are legitimate.

## Reference pricing and scoring primitives

```python
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import math


def finite_number(value):
    if isinstance(value, bool):
        raise ValueError("boolean is not a numeric observation")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("invalid numeric observation") from exc
    if not math.isfinite(number):
        raise ValueError("non-finite numeric observation")
    return number


def decimal_odds(value, odds_format="decimal"):
    number = finite_number(value)
    if odds_format == "american":
        if abs(number) < 100:
            raise ValueError("invalid American odds")
        number = 1 + number / 100 if number > 0 else 1 + 100 / abs(number)
    elif odds_format != "decimal":
        raise ValueError("unsupported odds format")
    if number <= 1:
        raise ValueError("decimal price must exceed one")
    return number


def fair_probabilities(prices, expected_selections):
    # Only call for one compatible, complete outcome set at one snapshot.
    expected = set(expected_selections)
    if len(expected) < 2 or set(prices) != expected:
        raise ValueError("incomplete or unexpected market outcome set")
    implied = {key: 1 / decimal_odds(value) for key, value in prices.items()}
    total = math.fsum(implied.values())
    return {key: value / total for key, value in implied.items()}, total - 1


def count_probabilities(pmf, line):
    try:
        threshold = Decimal(str(line))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("invalid line") from exc
    if not threshold.is_finite() or threshold < 0:
        raise ValueError("invalid count line")
    if threshold * 2 != (threshold * 2).to_integral_value():
        raise ValueError("only integer/half-integer lines supported here")
    if not pmf:
        raise ValueError("empty PMF")
    values = {}
    for count, mass in pmf.items():
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("invalid count support")
        mass = finite_number(mass)
        if mass < 0 or mass > 1:
            raise ValueError("invalid PMF mass")
        values[count] = mass
    if not math.isclose(math.fsum(values.values()), 1, abs_tol=1e-9, rel_tol=0):
        raise ValueError("PMF must include all probability mass")
    return {
        "over": math.fsum(p for k, p in values.items() if Decimal(k) > threshold),
        "under": math.fsum(p for k, p in values.items() if Decimal(k) < threshold),
        "push": math.fsum(p for k, p in values.items() if Decimal(k) == threshold),
    }


def expected_unit_profit(*, p_win, p_loss, p_push=0., p_void=0.,
                         price, commission=0., expected_cost=0.):
    p = [finite_number(x) for x in (p_win, p_loss, p_push, p_void)]
    if any(x < 0 or x > 1 for x in p):
        raise ValueError("invalid probability")
    if not math.isclose(math.fsum(p), 1, abs_tol=1e-9, rel_tol=0):
        raise ValueError("outcomes do not sum to one")
    c, cost = finite_number(commission), finite_number(expected_cost)
    if not 0 <= c < 1 or cost < 0:
        raise ValueError("invalid cost")
    # Isolated fixed-odds wager; exchange net-market commission needs a portfolio adapter.
    return p[0] * (decimal_odds(price) - 1) * (1 - c) - p[1] - cost


def unit_profit(outcome, price=None, *, dead_heat_count=1):
    if price is None:
        return None
    d = decimal_odds(price)
    if outcome == "win":
        return d - 1
    if outcome == "loss":
        return -1.
    if outcome in {"push", "void"}:
        return 0.
    if outcome == "dead_heat":
        if (isinstance(dead_heat_count, bool)
                or not isinstance(dead_heat_count, int) or dead_heat_count < 2):
            raise ValueError("invalid dead heat count")
        return d / dead_heat_count - 1
    if outcome == "unresolved":
        return None
    raise ValueError("unknown settlement outcome")


def aware_utc(value):
    instant = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("timestamp must have a timezone")
    return instant.astimezone(timezone.utc)


def quote_is_fresh(*, observed_at, source_updated_at, decision_at,
                   max_age_seconds, status):
    now, observed = aware_utc(decision_at), aware_utc(observed_at)
    maximum = finite_number(max_age_seconds)
    if maximum < 0:
        raise ValueError("negative quote age limit")
    if status != "open" or observed > now:
        return False
    source = aware_utc(source_updated_at) if source_updated_at else None
    if source is not None and source > observed:
        return False  # Clock disagreement requires explicit reconciliation.
    age_from = source if source is not None else observed
    return 0 <= (now - age_from).total_seconds() <= maximum


def sample_crps(actual, samples):
    # Equal-weight empirical distribution, O(N log N) time and O(N) storage.
    y = finite_number(actual)
    values = sorted(finite_number(value) for value in samples)
    if not values:
        return None
    n = len(values)
    distance = math.fsum(abs(value - y) for value in values) / n
    pair_term = math.fsum((2 * i - n - 1) * value
                          for i, value in enumerate(values, start=1)) / (n * n)
    return max(0., distance - pair_term)  # Protect only floating roundoff.
```

The freshness helper establishes only timestamp/status eligibility. It does not establish feed latency, quote fillability, event identity, price/feature state alignment, market completeness, or model validity; policy must check those independently. Missing source-update time lowers provenance confidence and may be disallowed for the intended horizon. The PMF helper concerns a completed-count target; market void/participation/rain probabilities must be handled by the contract model before unconditional EV is published.

Reference examples:

```python
assert math.isclose(decimal_odds(-110, "american"), 1 + 100/110)
fair, margin = fair_probabilities({"a": 1.90, "b": 1.90}, {"a", "b"})
assert fair == {"a": .5, "b": .5}
assert expected_unit_profit(p_win=.51, p_loss=.49, price=1.90) < 0
assert count_probabilities({0: .65, 80: .35}, 24.5)["over"] == .35
assert count_probabilities({0: .3, 1: .4, 2: .3}, 1)["push"] == .4
assert unit_profit("loss", None) is None
assert unit_profit("dead_heat", 6., dead_heat_count=2) == 2.
assert sample_crps(1, [0, 2]) == .5
```

## Training/replay orchestration

Pseudocode; named services are specified in [07](07_CODING_CHANGE_PLAN.md):

```text
load immutable data manifest, experiment config, original source availability
validate official labels and target definitions
for each global chronological outer fold:
    build training features through shared feature service as of each cutoff
    select hyperparameters using earlier inner forward folds only
    fit transforms, role priors, model on allowed training observations
    predict strictly later calibration rows; fit candidate calibration
    evaluate/freeze calibration and betting policy before outer holdout
    persist immutable model bundle and exact fold manifest
    for each predeclared holdout opportunity:
        reconstruct feature snapshot using information available by cutoff
        infer eligible artifact; persist forecast even if no bet
        obtain exact contract quote available at decision time
        apply scope/evidence/freshness/rules/cost policy
        persist selected or rejected paper decision once per opportunity
    attach later official result revisions through settlement service
    score all eligible forecasts and separately all valid priced decisions
    compute paired, match-clustered baseline and return intervals
write raw records, diagnostics, attempted variants and immutable evidence report
```

When rolling refits are part of the experiment, refits and state updates occur only at the predefined boundaries and use observations eligible by then. Holdout data cannot be reused to select a new threshold while still being labeled holdout.

## Release evidence object

Required fields: `evidence_id`, `report_hash`, `model_id`, `policy_id`, `rules_ids`, `scope`, `feature_schema_id`, `dataset_manifest_hash`, `evaluation_mode`, `fold_manifest`, `n_unique_matches`, `n_decisions`, `n_priced_settled`, `unresolved_share`, `quote_provenance_coverage`, `baseline_score_deltas_and_intervals`, `calibration_diagnostics`, `distribution_diagnostics`, `net_roi_and_interval`, `clv_and_coverage`, `cost_sensitivity`, `tested_variants`, `integrity_checks`, `prospective_period`, `criteria_version`.

Gate evaluation returns `passed`, `reason_codes`, `scope`, `evidence_id`, `criteria_version`, and check-level results. Gate functions must recompute/verify evidence hashes and counts from referenced artifacts; accepting arbitrary caller-supplied `profit`/`clv` rows reproduces the current weakness. Market-level policy cannot override an integrity failure.
