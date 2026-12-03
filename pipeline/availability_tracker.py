"""Timestamped player availability ingestion with conservative status parsing."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import requests
from bs4 import BeautifulSoup


STATUS_TERMS = {
    "out": ("ruled out", "unavailable", "withdrawn", "injury replacement"),
    "doubtful": ("doubtful", "fitness test", "injury concern"),
    "available": ("fit to play", "available for selection", "cleared to play"),
}


def classify_availability(text: str) -> str | None:
    normalized = " ".join(str(text).casefold().split())
    for status, terms in STATUS_TERMS.items():
        if any(term in normalized for term in terms):
            return status
    return None


def parse_availability_items(items: list[dict[str, Any]], source: str) -> list[dict[str, Any]]:
    observed_at = datetime.now(UTC).isoformat()
    parsed = []
    for item in items:
        headline = " ".join(str(item.get("headline") or item.get("text") or "").split())
        status = classify_availability(headline)
        if not status:
            continue
        parsed.append({
            "player": item.get("player"), "team": item.get("team"), "status": status,
            "headline": headline[:240], "source": source, "source_url": item.get("url"),
            "published_at": item.get("published_at"), "available_time": observed_at,
            "confidence": "reported" if item.get("player") else "unresolved",
        })
    return parsed


def scrape_espncricinfo_injuries(session: requests.Session | None = None) -> list[dict[str, Any]]:
    """Collect availability-like headlines; downstream identity resolution is required."""
    url = "https://www.espncricinfo.com/cricket-match/live-cricket-scores"
    response = (session or requests.Session()).get(url, headers={"User-Agent": "WicketOracle/1.0"}, timeout=15)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    items = [{"headline": node.get_text(" ", strip=True), "url": url} for node in soup.select("article, a")]
    return parse_availability_items(items, "ESPNcricinfo")
