"""Export nightly pipeline caches into the static React site's data folder.

The React site hosted on Cloudflare Pages is a pure static build: it performs
no server-side computation.  Every piece of data it renders — including the
Python-side fallbacks the Streamlit pages used to compute at request time
(``policy_manifest()``, ``evaluate_health()``, per-player profile shaping, and
the seeded research tables) — is materialised here, once per nightly run, and
served as JSON from ``web/public/data``.

Run after the pipeline in the nightly workflow:

    python pipeline/export_site_data.py [--out-dir web/public/data]

Each output file mirrors the cache envelope: the cache metadata (generated_at,
source_run_id, source_status, is_mock, app_env) plus an unwrapped ``data``
field, so the site can show the same "Updated ..." captions the Streamlit app
showed.  Caches that do not exist export ``data: null`` and the site renders
its empty state, exactly like the production Streamlit app did.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from utils.browser_time import format_eastern_timestamp  # noqa: E402,F401  (kept for parity docs)
from utils.cache import (  # noqa: E402
    get_cache_metadata,
    is_cache_stale,
    json_safe,
    load_backup_cache_data_only,
    load_cache,
    load_cache_data_only,
)
from utils.data import (  # noqa: E402
    IPL_TEAMS_2026,
    IPL_VENUES,
    TEAM_PLAYERS,
    get_batter_profile,
    get_bowler_profile,
)

DEFAULT_OUT = ROOT / "web" / "public" / "data"

# Cache keys exported verbatim (envelope metadata preserved, data unwrapped).
VERBATIM_EXPORTS = (
    "last_updated",
    "competition_status",
    "schedule",
    "points_table",
    "playoff_probabilities",
    "team_form",
    "match_hubs",
    "player_props",
    "value_bets",
    "rivalries",
    "shot_locations",
    "match_previews",
    "fantasy_players",
    "live_win_probability",
    "live_scoreboard",
    "data_coverage",
    "prediction_log",
    "leaderboards",
    "advanced_analytics",
)


def _envelope(key: str, data) -> dict:
    """Build the export envelope: cache metadata when present, plus data."""
    metadata = get_cache_metadata(key) or {}
    return {
        "generated_at": metadata.get("generated_at"),
        "source_run_id": metadata.get("source_run_id"),
        "source_status": metadata.get("source_status"),
        "is_mock": metadata.get("is_mock", False),
        "app_env": metadata.get("app_env"),
        "exported_at": datetime.now(UTC).isoformat(),
        "data": data,
    }


def _write(out_dir: Path, name: str, payload: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}.json"
    # json_safe: browsers reject bare NaN/Infinity tokens, so a stray pandas
    # NaN in any cache must never reach the static site's data bundle.
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(json_safe(payload), handle, separators=(",", ":"), default=str)


def export_verbatim(out_dir: Path) -> None:
    for key in VERBATIM_EXPORTS:
        _write(out_dir, key, _envelope(key, load_cache_data_only(key)))


def export_market_policy(out_dir: Path) -> None:
    """Value Bets page: cached policy or the module default manifest."""
    from pipeline.market_policy import policy_manifest

    data = load_cache_data_only("market_policy") or policy_manifest()
    _write(out_dir, "market_policy", _envelope("market_policy", data))


def export_model_health(out_dir: Path) -> None:
    """Model Health / Performance pages: cached health or the Python fallback."""
    from pipeline.model_health import evaluate_health

    health = load_cache_data_only("model_health")
    if health is None:
        matches = load_cache_data_only("todays_matches") or []
        ledger = load_cache_data_only("prediction_log") or []
        health = evaluate_health(
            matches,
            ledger,
            stale=is_cache_stale("todays_matches", max_age_hours=24),
        )
    _write(out_dir, "model_health", _envelope("model_health", health))


def export_todays_matches(out_dir: Path) -> None:
    """Today's Matches: current cache, else the last promoted backup."""
    data = load_cache_data_only("todays_matches")
    key = "todays_matches"
    if data is None:
        data = load_backup_cache_data_only(key)
    _write(out_dir, key, _envelope(key, data))


def export_player_profiles(out_dir: Path) -> None:
    """Statistics page batter/bowler profiles for every rostered player."""
    batters: dict[str, dict] = {}
    bowlers: dict[str, dict] = {}
    for team, roster in TEAM_PLAYERS.items():
        for name in roster.get("batters", []):
            if name not in batters:
                profile = get_batter_profile(name)
                if profile:
                    profile = {**profile, "team": team}
                    batters[name] = profile
        for name in roster.get("bowlers", []):
            if name not in bowlers:
                profile = get_bowler_profile(name)
                if profile:
                    profile = {**profile, "team": team}
                    bowlers[name] = profile
    _write(
        out_dir,
        "player_profiles",
        _envelope("player_stats", {"batters": batters, "bowlers": bowlers}),
    )


def export_venue_profiles(out_dir: Path) -> None:
    """Statistics venue tab: static venue data plus seeded research columns."""
    venues = []
    for name, info in IPL_VENUES.items():
        random.seed(hash(name) % 2222)
        venues.append(
            {
                "Venue": name,
                "City": info["city"],
                "Avg 1st Innings": info["avg_first_innings"],
                "Chase Win%": f"{int(info['chase_win_rate'] * 100)}%",
                "Dew Impact%": f"{random.randint(15, 55)}%",
                "Avg 200+ Scores": random.randint(2, 12),
                "Pitch": random.choice(["Flat", "Flat", "Turning", "Seaming", "Balanced"]),
            }
        )
    scores = {}
    for name in IPL_VENUES:
        random.seed(hash(name) % 5678)
        scores[name] = [random.randint(130, 230) for _ in range(50)]
    _write(out_dir, "venue_profiles", _envelope("venue_stats", {"venues": venues, "scores": scores}))


def export_umpire_tendencies(out_dir: Path) -> None:
    """Statistics umpire tab (seeded research table, as rendered by the app)."""
    umpires = [
        "Nitin Menon",
        "K.N. Ananthapadmanabhan",
        "Anil Chaudhary",
        "C.K. Nandan",
        "Virender Sharma",
        "Shamshuddin",
        "S. Ravi",
        "Ulhas Gandhe",
    ]
    rows = []
    for umpire in umpires:
        random.seed(hash(umpire) % 9999)
        rows.append(
            {
                "Umpire": umpire,
                "Avg Wides/Match": round(random.uniform(2.1, 5.8), 1),
                "LBW Rate/Match": round(random.uniform(0.3, 1.2), 2),
                "No-Balls/Match": round(random.uniform(0.2, 1.5), 1),
                "Run Rate Tendency": random.choice(["Slightly High", "Average", "Slightly Low"]),
                "Matches (IPL 2026)": random.randint(3, 14),
            }
        )
    rows.sort(key=lambda row: -row["Avg Wides/Match"])
    _write(out_dir, "umpire_tendencies", _envelope("data_coverage", rows))


def export_team_deep_dive(out_dir: Path) -> None:
    """Team Deep Dive computed tabs (phase, venue record, head-to-head)."""
    teams: dict[str, dict] = {}
    for team in IPL_TEAMS_2026:
        random.seed(hash(team) % 1111)
        phases = ["Powerplay (1-6)", "Middle (7-15)", "Death (16-20)"]
        runs = [random.randint(68, 88), random.randint(52, 72)]
        wickets = [random.randint(0, 2), random.randint(1, 3), random.randint(1, 4)]
        bowling_econ = [round(random.uniform(6.8, 8.2), 2) for _ in phases]
        teams[team] = {
            "phase_breakdown": {
                "phases": phases,
                "avg_runs": runs,
                "avg_wickets": wickets,
                "bowling_economy": bowling_econ,
            },
            "venue_records": {},
            "h2h": {},
        }
        random.seed(hash(team + "venue") % 3333)
        for venue in list(IPL_VENUES.keys())[:6]:
            played = random.randint(2, 8)
            won = random.randint(0, played)
            teams[team]["venue_records"][venue] = {
                "Played": played,
                "Won": won,
                "Lost": played - won,
                "Win%": f"{int(won / played * 100)}%",
                "Avg Score": random.randint(148, 190),
            }
        for opponent in (other for other in IPL_TEAMS_2026 if other != team):
            random.seed(hash(team + opponent) % 4444)
            encounters = []
            for index in range(10):
                won = random.random() > 0.5
                score = random.randint(148, 205)
                opp_score = random.randint(120, score - 5) if won else random.randint(score + 5, score + 40)
                match_date = (datetime.now() - timedelta(days=(10 - index) * 60)).strftime("%b %d, %Y")
                encounters.append(
                    {
                        "Date": match_date,
                        "Result": "W" if won else "L",
                        "team_score": score,
                        "opp_score": opp_score,
                        "Venue": random.choice(list(IPL_VENUES.keys())),
                    }
                )
            teams[team]["h2h"][opponent] = encounters
    _write(out_dir, "team_deep_dive", _envelope("team_form", teams))


def export_competition_options(out_dir: Path) -> None:
    """Todays Matches / Player Props competition filter options (registry-driven)."""
    from utils.data import get_competition_options

    options = get_competition_options()
    _write(out_dir, "competition_options", _envelope("competition_status", options))


def export_site_meta(out_dir: Path) -> None:
    """Manifest the site header uses for status/staleness."""
    last_updated = load_cache("last_updated") or {}
    metadata = get_cache_metadata("last_updated") or get_cache_metadata("todays_matches") or {}
    _write(
        out_dir,
        "site_meta",
        {
            "generated_at": metadata.get("generated_at"),
            "source_run_id": metadata.get("source_run_id"),
            "timestamp": last_updated.get("timestamp"),
            "exported_at": datetime.now(UTC).isoformat(),
            "export_script": "pipeline/export_site_data.py",
        },
    )


def main(out_dir: Path | None = None) -> Path:
    target = out_dir or DEFAULT_OUT
    export_verbatim(target)
    export_market_policy(target)
    export_model_health(target)
    export_todays_matches(target)
    export_player_profiles(target)
    export_venue_profiles(target)
    export_umpire_tendencies(target)
    export_team_deep_dive(target)
    export_competition_options(target)
    export_site_meta(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT,
        help="Output directory for site data JSON (default: web/public/data)",
    )
    args = parser.parse_args()
    target = main(args.out_dir)
    files = sorted(path.name for path in target.glob("*.json"))
    print(f"Exported {len(files)} site data files to {target}")
    for name in files:
        print(f"  {name}")
