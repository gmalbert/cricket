"""Central betting-market policy derived from the 2026 backtest audit.

Predictions remain useful research outputs even when a market is not eligible
for publication as a bet.  Keeping policy separate from model inference makes
that distinction explicit and testable.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class MarketPolicy:
    market: str
    status: str
    staking: str
    reason: str
    requires_timestamped_prices: bool = True


MARKET_POLICIES: dict[str, MarketPolicy] = {
    "match_winner": MarketPolicy(
        market="match_winner",
        status="disabled",
        staking="none",
        reason="Two recent forward seasons were below 50% accuracy with negative ROI.",
    ),
    "totals": MarketPolicy(
        market="totals",
        status="research_only",
        staking="flat_paper",
        reason="Totals require real line/price snapshots and materially lower score error.",
    ),
    "team_totals": MarketPolicy(
        market="team_totals",
        status="research_only",
        staking="flat_paper",
        reason="Team totals require format-, innings-, toss-, venue-, and line-bucket validation.",
    ),
    "player_props": MarketPolicy(
        market="player_props",
        status="unavailable",
        staking="none",
        reason="A confirmed XI, role certainty, a distributional model, and captured prices are required.",
    ),
    "in_play": MarketPolicy(
        market="in_play",
        status="research_only",
        staking="flat_paper",
        reason="Latency, available-time snapshots, rain, and DLS state must be validated separately.",
    ),
    "futures": MarketPolicy(
        market="futures",
        status="unavailable",
        staking="none",
        reason="No validated probability or dependence model is available.",
    ),
}


def market_policy(market: str) -> MarketPolicy:
    """Return policy for a market, defaulting unknown markets to unavailable."""
    key = str(market or "").strip().casefold().replace(" ", "_")
    return MARKET_POLICIES.get(
        key,
        MarketPolicy(key or "unknown", "unavailable", "none", "Market has not passed a release gate."),
    )


def publishable_markets() -> set[str]:
    return {name for name, policy in MARKET_POLICIES.items() if policy.status == "enabled"}


def policy_manifest() -> dict[str, dict]:
    return {name: asdict(policy) for name, policy in MARKET_POLICIES.items()}
