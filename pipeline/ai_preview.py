"""Evidence-grounded match previews through OpenCode Zen with safe fallback."""

from __future__ import annotations

import json
import os
from typing import Any, Callable

import requests

from pipeline.market_policy import policy_manifest
from utils.redaction import redact_sensitive


OPENCODE_RESPONSES_URL = "https://opencode.ai/zen/v1/responses"
DEFAULT_MODEL = "gpt-5.6-terra"


def _fallback_preview(match: dict[str, Any]) -> str:
    team1, team2 = match.get("team1", "Team 1"), match.get("team2", "Team 2")
    venue = match.get("venue") or "a venue to be confirmed"
    format_name = match.get("format", "T20")
    probability = match.get("team1_win_prob")
    probability_text = f" The research model gives {team1} a {float(probability):.0%} chance." if probability is not None else ""
    toss = "The toss and playing XIs remain important scenario inputs." if not match.get("toss_winner") else f"{match['toss_winner']} won the toss and chose to {match.get('toss_decision', 'decide')}."
    return (
        f"{team1} face {team2} at {venue} in {format_name} conditions.{probability_text} "
        f"{toss} Weather, role certainty, recent form, and batter-bowler matchups should be checked against the data-coverage badges. "
        "Winner betting is disabled and totals remain research-only until the forward-validation release gates pass."
    )


def _extract_text(payload: dict[str, Any]) -> str:
    if payload.get("output_text"):
        return str(payload["output_text"]).strip()
    parts = []
    for item in payload.get("output", []):
        for content in item.get("content", []):
            if content.get("type") in {"output_text", "text"} and content.get("text"):
                parts.append(str(content["text"]))
    return "\n".join(parts).strip()


def generate_match_preview(
    match_data: dict[str, Any], *, request_fn: Callable[..., Any] | None = None,
    use_provider: bool | None = None,
) -> dict[str, Any]:
    """Generate a preview without ever putting the API key in content or logs."""
    key = os.getenv("OPENCODE_API_KEY", "").strip()
    enabled = bool(key) if use_provider is None else bool(use_provider and key)
    if not enabled:
        return {"text": _fallback_preview(match_data), "provider": "deterministic", "model": None}
    evidence = {
        key_name: match_data.get(key_name)
        for key_name in (
            "team1", "team2", "venue", "format", "team1_form", "team2_form", "weather",
            "team1_win_prob", "team2_win_prob", "toss_winner", "toss_decision", "key_matchups",
            "coverage", "lineup_confirmed",
        )
    }
    prompt = (
        "Write a concise cricket match preview using only the supplied JSON evidence. "
        "Mention uncertainty and missing data. Do not invent players, injuries, prices, or recommend a bet. "
        f"Market policy: {json.dumps(policy_manifest())}. Evidence: {json.dumps(evidence, default=str)}"
    )
    caller = request_fn or requests.post
    response = caller(
        os.getenv("OPENCODE_API_URL", OPENCODE_RESPONSES_URL),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": os.getenv("OPENCODE_MODEL", DEFAULT_MODEL), "input": prompt, "max_output_tokens": 300},
        timeout=45,
    )
    response.raise_for_status()
    text = _extract_text(response.json())
    if not text:
        raise ValueError("OpenCode returned no preview text")
    return {"text": text, "provider": "opencode_zen", "model": os.getenv("OPENCODE_MODEL", DEFAULT_MODEL)}


def generate_match_previews(matches: list[dict[str, Any]], *, enabled: bool | None = None) -> dict[str, dict[str, Any]]:
    if enabled is None:
        setting = os.getenv("OPENCODE_PREVIEWS_ENABLED")
        enabled = bool(os.getenv("OPENCODE_API_KEY", "").strip()) if setting is None else setting.casefold() in {"1", "true", "yes"}
    previews = {}
    for match in matches:
        try:
            previews[str(match.get("match_id"))] = generate_match_preview(match, use_provider=enabled)
        except (requests.RequestException, ValueError) as exc:
            previews[str(match.get("match_id"))] = {
                "text": _fallback_preview(match),
                "provider": "deterministic",
                "model": None,
                "error": redact_sensitive(exc),
            }
    return previews
