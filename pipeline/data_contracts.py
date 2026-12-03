"""Point-in-time data contracts, stable identities, and coverage metadata."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any, Iterable


def stable_id(entity_type: str, name: object, namespace: str = "cricket") -> str:
    """Build a stable, non-reversible ID for renamed teams, players, and venues."""
    canonical = " ".join(str(name or "").casefold().replace("&", " and ").split())
    digest = hashlib.sha256(f"{namespace}:{entity_type}:{canonical}".encode()).hexdigest()[:16]
    return f"{entity_type}_{digest}"


@dataclass(frozen=True)
class Delivery:
    match_id: str
    innings: int
    over_no: int
    ball_no: int
    batter_id: str
    bowler_id: str
    runs: int
    wicket_type: str | None
    event_time: str
    available_time: str
    source: str

    @property
    def key(self) -> tuple[str, int, int, int]:
        return (self.match_id, self.innings, self.over_no, self.ball_no)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CoverageMetadata:
    competition: str
    season: str
    format: str
    fixtures: int = 0
    ball_by_ball_matches: int = 0
    timestamped_odds_events: int = 0
    lineup_timestamps: int = 0
    toss_records: int = 0
    weather_snapshots: int = 0
    stale_after_minutes: int = 30
    generated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    @property
    def ball_by_ball_pct(self) -> float:
        return self.ball_by_ball_matches / self.fixtures if self.fixtures else 0.0

    @property
    def odds_pct(self) -> float:
        return self.timestamped_odds_events / self.fixtures if self.fixtures else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "ball_by_ball_pct": self.ball_by_ball_pct, "odds_pct": self.odds_pct}


def validate_deliveries(rows: Iterable[dict[str, Any]]) -> tuple[list[Delivery], list[str]]:
    """Validate delivery uniqueness and point-in-time ordering."""
    deliveries: list[Delivery] = []
    errors: list[str] = []
    seen: set[tuple[str, int, int, int]] = set()
    for index, row in enumerate(rows):
        try:
            delivery = Delivery(**{name: row.get(name) for name in Delivery.__dataclass_fields__})
            if delivery.key in seen:
                errors.append(f"row {index}: duplicate delivery {delivery.key}")
                continue
            event = datetime.fromisoformat(str(delivery.event_time).replace("Z", "+00:00"))
            available = datetime.fromisoformat(str(delivery.available_time).replace("Z", "+00:00"))
            if available < event:
                errors.append(f"row {index}: available_time precedes event_time")
                continue
            if delivery.innings < 1 or delivery.over_no < 0 or delivery.ball_no < 1:
                errors.append(f"row {index}: invalid innings/ball coordinates")
                continue
            seen.add(delivery.key)
            deliveries.append(delivery)
        except (TypeError, ValueError) as exc:
            errors.append(f"row {index}: {exc}")
    return deliveries, errors


def forecast_availability(
    *,
    lineup_confirmed: bool,
    coverage: CoverageMetadata | dict[str, Any],
    required_feed: str = "fixtures",
    stale: bool = False,
) -> dict[str, Any]:
    """Return an explicit publish/abstain decision for a forecast horizon."""
    data = coverage.to_dict() if isinstance(coverage, CoverageMetadata) else coverage
    reasons: list[str] = []
    if stale:
        reasons.append("source feed is stale")
    if required_feed == "ball_by_ball" and not data.get("ball_by_ball_matches", 0):
        reasons.append("ball-by-ball coverage is unavailable")
    if required_feed == "lineup" and not lineup_confirmed:
        reasons.append("playing XI is not confirmed")
    return {
        "decision": "abstain" if reasons else "available",
        "reasons": reasons,
        "lineup_confirmed": lineup_confirmed,
        "required_feed": required_feed,
    }
