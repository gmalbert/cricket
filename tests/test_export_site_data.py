"""The static-site export produces the data bundle the React app fetches."""

from __future__ import annotations

import json
from pathlib import Path

from pipeline.export_site_data import main as export_site_data

REQUIRED_FILES = {
    "site_meta.json",
    "todays_matches.json",
    "market_policy.json",
    "model_health.json",
    "player_profiles.json",
    "competition_options.json",
    "venue_profiles.json",
    "team_deep_dive.json",
    "rivalries.json",
}


def test_export_writes_expected_bundle(tmp_path: Path):
    out_dir = export_site_data(tmp_path)
    written = {path.name for path in out_dir.glob("*.json")}
    assert REQUIRED_FILES <= written, f"missing: {REQUIRED_FILES - written}"


def test_export_envelopes_keep_metadata_and_data(tmp_path: Path):
    out_dir = export_site_data(tmp_path)
    envelopes = REQUIRED_FILES - {"site_meta.json"}
    for name in envelopes:
        payload = json.loads((out_dir / name).read_text(encoding="utf-8"))
        assert "data" in payload, f"{name} is missing the data field"
        assert "exported_at" in payload, f"{name} is missing the export timestamp"
    site_meta = json.loads((out_dir / "site_meta.json").read_text(encoding="utf-8"))
    assert "exported_at" in site_meta
    assert "export_script" in site_meta


def test_market_policy_has_disabled_match_winner(tmp_path: Path):
    out_dir = export_site_data(tmp_path)
    policy = json.loads((out_dir / "market_policy.json").read_text(encoding="utf-8"))["data"]
    assert policy["match_winner"]["status"] == "disabled"
    assert policy["totals"]["staking"] == "flat_paper"


def test_model_health_has_release_gates(tmp_path: Path):
    out_dir = export_site_data(tmp_path)
    health = json.loads((out_dir / "model_health.json").read_text(encoding="utf-8"))["data"]
    assert isinstance(health, dict)
    assert "release_gates" in health
    assert "probability_metrics" in health


def test_competition_options_registry_list(tmp_path: Path):
    out_dir = export_site_data(tmp_path)
    options = json.loads((out_dir / "competition_options.json").read_text(encoding="utf-8"))["data"]
    assert isinstance(options, list) and len(options) > 0
    assert all("slug" in option and "name" in option for option in options)


def test_player_profiles_cover_rosters(tmp_path: Path):
    out_dir = export_site_data(tmp_path)
    profiles = json.loads((out_dir / "player_profiles.json").read_text(encoding="utf-8"))["data"]
    batters = profiles["batters"]
    bowlers = profiles["bowlers"]
    # The Streamlit app always produced a profile per rostered player; the
    # export must keep doing so (cache values when present, defaults otherwise).
    assert len(batters) >= 50
    assert len(bowlers) >= 40
    sample = next(iter(batters.values()))
    assert {"career_avg", "career_sr", "recent_scores"} <= set(sample)


def test_export_bundle_is_browser_parseable(tmp_path: Path):
    """Every exported file must strict-parse: JavaScript's JSON.parse rejects
    bare NaN/Infinity tokens that Python's json module happily writes."""
    import json as jsonlib

    def reject(value):
        raise ValueError(f"bare {value} literal")

    out_dir = export_site_data(tmp_path)
    files = sorted(out_dir.glob("*.json"))
    assert len(files) >= 25
    for path in files:
        jsonlib.loads(path.read_text(encoding="utf-8"), parse_constant=reject)
