"""Squad, travel/rest, ground-dimension, weather-radar, and cutoff context."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any

from pipeline.data_contracts import stable_id


GROUND_DIMENSIONS = {
    "Melbourne Cricket Ground": {"straight_m": 83, "square_m": 86, "altitude_m": 31},
    "Sydney Cricket Ground": {"straight_m": 78, "square_m": 72, "altitude_m": 6},
    "Wankhede Stadium": {"straight_m": 70, "square_m": 65, "altitude_m": 14},
    "MA Chidambaram Stadium": {"straight_m": 68, "square_m": 66, "altitude_m": 9},
    "Eden Gardens": {"straight_m": 76, "square_m": 66, "altitude_m": 9},
}


def squad_snapshot(
    team: str, players: list[dict[str, Any]], *, announced_at: str, source: str,
) -> dict[str, Any]:
    """Normalize a timestamped squad/playing-XI announcement."""
    timestamp = datetime.fromisoformat(announced_at.replace("Z", "+00:00"))
    return {
        "team_id": stable_id("team", team),
        "team": team,
        "announced_at": timestamp.astimezone(UTC).isoformat(),
        "source": source,
        "players": [
            {
                **player,
                "player_id": player.get("player_id") or stable_id("player", player.get("name")),
                "role_confirmed": bool(player.get("role")),
            }
            for player in players
        ],
        "lineup_confirmed": len(players) == 11,
    }


def haversine_km(origin: tuple[float, float], destination: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*origin, *destination))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    value = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(value))


def travel_rest_features(
    *, current_start: str, previous_end: str | None, previous_coordinates: tuple[float, float] | None,
    current_coordinates: tuple[float, float] | None,
) -> dict[str, Any]:
    current = datetime.fromisoformat(current_start.replace("Z", "+00:00"))
    previous = datetime.fromisoformat(previous_end.replace("Z", "+00:00")) if previous_end else None
    rest_hours = max((current - previous).total_seconds() / 3600, 0) if previous else None
    distance = haversine_km(previous_coordinates, current_coordinates) if previous_coordinates and current_coordinates else None
    return {
        "rest_hours": round(rest_hours, 2) if rest_hours is not None else None,
        "travel_km": round(distance, 1) if distance is not None else None,
        "short_rest": rest_hours is not None and rest_hours < 72,
        "long_haul": distance is not None and distance >= 1500,
    }


def ground_features(venue: str, observed_dimensions: dict[str, float] | None = None) -> dict[str, Any]:
    dimensions = dict(GROUND_DIMENSIONS.get(venue, {}))
    dimensions.update(observed_dimensions or {})
    straight = dimensions.get("straight_m")
    square = dimensions.get("square_m")
    dimensions["venue"] = venue
    dimensions["boundary_area_proxy"] = round(math.pi * straight * square, 1) if straight and square else None
    dimensions["coverage"] = "observed" if observed_dimensions else ("registry" if venue in GROUND_DIMENSIONS else "unavailable")
    return dimensions


def weather_risk_snapshot(
    *, observed_at: str, precipitation_probability: float, radar_age_minutes: float | None,
    dls_available: bool,
) -> dict[str, Any]:
    precipitation = min(max(float(precipitation_probability), 0), 1)
    stale = radar_age_minutes is None or float(radar_age_minutes) > 15
    return {
        "observed_at": observed_at,
        "precipitation_probability": precipitation,
        "radar_age_minutes": radar_age_minutes,
        "stale": stale,
        "dls_available": bool(dls_available),
        "abstain_in_play": stale or (precipitation >= 0.6 and not dls_available),
    }
