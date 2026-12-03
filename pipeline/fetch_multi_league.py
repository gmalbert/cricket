"""Competition-aware Cricsheet archive ingestion."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from pipeline.competitions import COMPETITIONS, get_competition
from pipeline.normalization import canonical_team


LEAGUES = {slug: competition.cricsheet_url for slug, competition in COMPETITIONS.items() if competition.cricsheet_url}
DATA_DIR = Path(__file__).parent.parent / "cache" / "raw" / "competitions"


def _safe_members(archive: zipfile.ZipFile, destination: Path) -> list[zipfile.ZipInfo]:
    root = destination.resolve()
    members = []
    for member in archive.infolist():
        target = (destination / member.filename).resolve()
        if target != root and root not in target.parents:
            raise ValueError(f"Unsafe archive path: {member.filename}")
        members.append(member)
    return members


def download_league(
    league: str, *, data_dir: Path | None = None, session: requests.Session | None = None,
) -> dict[str, Any]:
    """Download and safely extract a configured Cricsheet competition."""
    competition = get_competition(league)
    if not competition.cricsheet_url:
        raise ValueError(f"{competition.display_name} has no configured Cricsheet archive")
    destination = (data_dir or DATA_DIR) / competition.slug
    destination.mkdir(parents=True, exist_ok=True)
    client = session or requests.Session()
    response = client.get(competition.cricsheet_url, timeout=60)
    response.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        archive.extractall(destination, members=_safe_members(archive, destination))
    files = [path for path in destination.rglob("*") if path.is_file()]
    return {
        "competition": competition.slug,
        "format": competition.format,
        "destination": str(destination),
        "files": len(files),
        "source": competition.cricsheet_url,
    }


def normalize_team_names(frame: pd.DataFrame, league: str) -> pd.DataFrame:
    """Map source aliases to competition-scoped canonical team names."""
    competition = get_competition(league)
    out = frame.copy()
    aliases = {canonical_team(alias): target for alias, target in competition.team_aliases.items()}
    columns = ("batting_team", "bowling_team", "team1", "team2", "winner", "toss_winner")
    for column in columns:
        if column not in out:
            continue
        out[column] = out[column].map(
            lambda value: aliases.get(canonical_team(value), " ".join(str(value or "").split()))
        )
    out["competition"] = competition.slug
    out["format"] = competition.format
    return out
