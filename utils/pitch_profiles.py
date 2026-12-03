"""Venue pitch profiles and role-specific projection adjustment."""

from __future__ import annotations


PITCH_PROFILES = {
    "Eden Gardens": {"type": "flat", "pace_advantage": 0.2, "spin_advantage": 0.6, "degradation": 0.10},
    "Wankhede Stadium": {"type": "flat", "pace_advantage": 0.3, "spin_advantage": 0.4, "degradation": 0.04},
    "M. Chinnaswamy Stadium": {"type": "bat_friendly", "pace_advantage": 0.2, "spin_advantage": 0.2, "degradation": 0.03},
    "MA Chidambaram Stadium": {"type": "spin", "pace_advantage": 0.1, "spin_advantage": 0.9, "degradation": 0.22},
    "Punjab Cricket Association Stadium": {"type": "pace", "pace_advantage": 0.7, "spin_advantage": 0.3, "degradation": 0.07},
}
DEFAULT_PITCH = {"type": "neutral", "pace_advantage": 0.4, "spin_advantage": 0.4, "degradation": 0.08}


def get_pitch_features(venue: str) -> dict:
    return dict(PITCH_PROFILES.get(venue, DEFAULT_PITCH))


def adjust_for_pitch(player_type: str, player_form_score: float, pitch: dict) -> float:
    role = str(player_type).casefold()
    if "pace" in role:
        multiplier = 1 + float(pitch.get("pace_advantage", 0.4)) * 0.3
    elif "spin" in role:
        multiplier = 1 + float(pitch.get("spin_advantage", 0.4)) * 0.3
    elif "batter" in role or "bat" in role:
        multiplier = 1.08 if pitch.get("type") in {"flat", "bat_friendly"} else 0.96
    else:
        multiplier = 1.0
    return round(float(player_form_score) * multiplier, 4)
