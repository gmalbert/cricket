"""Fetch timestamped ESPN cricket scoreboard snapshots for cache ingestion."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import requests


CRICINFO_API = "https://site.api.espn.com/apis/site/v2/sports/cricket/ipl/scoreboard"


def fetch_live_cricket(session: requests.Session | None = None) -> dict[str, Any]:
    response = (session or requests.Session()).get(CRICINFO_API, timeout=10)
    response.raise_for_status()
    payload = response.json()
    observed_at = datetime.now(UTC).isoformat()
    events = []
    for event in payload.get("events", []):
        competition = (event.get("competitions") or [{}])[0]
        competitors = competition.get("competitors", [])
        teams = [
            {
                "team": item.get("team", {}).get("displayName"),
                "team_id": item.get("team", {}).get("id"),
                "score": item.get("score"),
                "winner": item.get("winner"),
            }
            for item in competitors
        ]
        events.append(
            {
                "event_id": event.get("id"),
                "name": event.get("name"),
                "date": event.get("date"),
                "status": event.get("status", {}).get("type", {}).get("state"),
                "teams": teams,
                "observed_at": observed_at,
                "available_time": observed_at,
                "source": "ESPN scoreboard",
            }
        )
    return {"events": events, "observed_at": observed_at, "source": CRICINFO_API}
