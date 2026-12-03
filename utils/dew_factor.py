"""Second-innings dew scenario adjustment."""

from __future__ import annotations

from datetime import datetime


DEW_HUMID_THRESHOLD = 70.0


def _is_evening_match(match_time: str) -> bool:
    text = str(match_time or "").strip()
    for parser in (datetime.fromisoformat,):
        try:
            return parser(text.replace("Z", "+00:00")).hour >= 19
        except ValueError:
            pass
    try:
        hour = int(text.split(":", 1)[0][-2:])
        return hour >= 19
    except (ValueError, IndexError):
        return False


def compute_dew_factor(match_time: str, humidity: float, venue: str) -> float:
    if not _is_evening_match(match_time) or float(humidity) < DEW_HUMID_THRESHOLD:
        return 1.0
    effect = min(0.10, (float(humidity) - DEW_HUMID_THRESHOLD) / 100 * 0.5)
    venue_mult = {"Eden Gardens": 1.3, "Wankhede Stadium": 1.2, "MA Chidambaram Stadium": 1.1}.get(venue, 1.0)
    return round(1.0 + effect * venue_mult, 4)
