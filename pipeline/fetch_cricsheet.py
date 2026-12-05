"""
Fetch and process IPL ball-by-ball data from Cricsheet.
Downloads the latest IPL CSV pack and extracts match-level and
player-level aggregates needed for feature engineering.
"""

import io
import json
import logging
import re
import time
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import requests

from pipeline.competitions import get_competition


def _match_csv_files(namelist: list[str]) -> list[str]:
    """Return only per-match CSVs from a Cricsheet zip's file list.

    Cricsheet zips now also ship an ``all_matches.csv`` aggregate alongside
    the per-match files; parsing both would concatenate every delivery twice
    and double every aggregate computed from the archive. Per-match files are
    named ``<match_id>.csv`` (purely numeric), so prefer those and fall back
    to name-based exclusion if the naming convention ever changes.
    """
    csvs = [name for name in namelist if name.endswith(".csv") and "_info" not in name]
    per_match = [name for name in csvs if re.fullmatch(r"\d+\.csv", name.split("/")[-1])]
    if per_match:
        return per_match
    return [name for name in csvs if not name.split("/")[-1].startswith("all_matches")]


def _fallback_to_cache(cached_path: Path) -> pd.DataFrame:
    """Return cached parquet when the upstream Cricsheet download is rejected."""
    if cached_path.exists():
        logger.warning("Falling back to cached parquet at %s", cached_path)
        return pd.read_parquet(cached_path)
    logger.warning("No cached Cricsheet parquet found; returning empty dataset")
    return pd.DataFrame(columns=["match_id", "start_date", "batting_team", "bowling_team"])


logger = logging.getLogger(__name__)

DEFAULT_COMPETITION = get_competition()
CRICSHEET_IPL_URL = DEFAULT_COMPETITION.cricsheet_url
CRICSHEET_IPL_JSON_URL = "https://cricsheet.org/downloads/ipl_male_json.zip"
RAW_DIR = Path(__file__).parent.parent / "cache" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
MATCH_INFO_PATH = RAW_DIR / "ipl_match_info.parquet"
MATCH_INFO_COLUMNS = [
    "match_id", "match_date", "season", "venue", "team1", "team2",
    "toss_winner", "toss_decision", "winner", "stage",
]
_REQUEST_TIMEOUT = (10, 60)
_MAX_RETRIES = 3
_RETRY_BACKOFF = 2
_REQUEST_HEADERS = {
    "User-Agent": "Wicket-Oracle/1.0 (+https://github.com/gmalbert/cricket)",
    "Accept": "application/zip, application/octet-stream, */*",
}


def historical_cache_path(competition_slug: str) -> Path:
    return RAW_DIR / f"{competition_slug}_ball_by_ball.parquet"


def download_competition_data(competition=None) -> pd.DataFrame:
    """Download a registry-selected Cricsheet CSV archive into a namespaced cache.

    The legacy IPL function remains unchanged for compatibility and its
    fallback behavior. New competitions use this generic seam; archives that
    do not expose CSV files are reported as an empty, not-ready dataset rather
    than being silently treated as IPL data.
    """
    competition = competition or DEFAULT_COMPETITION
    if competition.slug == DEFAULT_COMPETITION.slug:
        return download_ipl_data()
    cached_path = historical_cache_path(competition.slug)
    if cached_path.exists():
        return pd.read_parquet(cached_path)
    try:
        response = requests.get(
            competition.cricsheet_url, headers=_REQUEST_HEADERS, timeout=_REQUEST_TIMEOUT, allow_redirects=True
        )
        response.raise_for_status()
        frames = []
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            for name in archive.namelist():
                if not name.endswith(".csv") or "_info" in name:
                    continue
                with archive.open(name) as stream:
                    frames.append(pd.read_csv(stream, low_memory=False))
        if not frames:
            logger.warning("No CSV files found for %s historical archive", competition.slug)
            return pd.DataFrame()
        result = pd.concat(frames, ignore_index=True)
        for column in result.select_dtypes(include="object").columns:
            result[column] = result[column].astype(str)
        result.to_parquet(cached_path, index=False)
        return result
    except Exception as exc:
        logger.warning("Historical download failed for %s: %s", competition.slug, exc)
        return pd.DataFrame()


def historical_coverage(frame: pd.DataFrame, competition) -> dict:
    """Return the auditable coverage summary used by the publish gate."""
    seasons = sorted(str(value) for value in frame.get("season", pd.Series(dtype=str)).dropna().unique())
    matches = int(frame.get("match_id", pd.Series(dtype=str)).nunique()) if "match_id" in frame else 0
    team_cols = [column for column in ("batting_team", "bowling_team") if column in frame]
    player_cols = [column for column in ("striker", "bowler") if column in frame]
    team_rate = float(frame[team_cols].notna().all(axis=1).mean()) if team_cols else 0.0
    player_rate = float(frame[player_cols].notna().all(axis=1).mean()) if player_cols else 0.0
    return {
        "competition": competition.slug,
        "dataset": competition.historical_dataset,
        "seasons": seasons,
        "completed_matches": matches,
        "team_identity_rate": round(team_rate, 4),
        "player_identity_rate": round(player_rate, 4),
        "last_update": datetime.now(UTC).isoformat(),
        "ready": len(seasons) >= 2 and matches >= 100 and team_rate >= 0.80 and player_rate >= 0.90,
    }


def run_competition(competition=None) -> dict:
    """Load and aggregate one registry competition without IPL assumptions."""
    competition = competition or DEFAULT_COMPETITION
    bbb = download_competition_data(competition)
    if bbb.empty:
        return {
            "team_form": {},
            "player_stats": {"batters": {}, "bowlers": {}},
            "venue_stats": {},
            "historical_coverage": historical_coverage(bbb, competition),
        }
    return {
        "team_form": compute_team_form(bbb, last_n=10),
        "player_stats": compute_player_stats(bbb),
        "venue_stats": compute_venue_stats(bbb),
        "historical_coverage": historical_coverage(bbb, competition),
    }


def download_ipl_data() -> pd.DataFrame:
    """Download the Cricsheet IPL CSV zip and return a combined ball-by-ball DataFrame."""
    cached_path = RAW_DIR / "ipl_ball_by_ball.parquet"

    logger.info("Downloading Cricsheet IPL data from %s", CRICSHEET_IPL_URL)

    for attempt in range(1, _MAX_RETRIES + 1):
        try:
            resp = requests.get(
                CRICSHEET_IPL_URL,
                headers=_REQUEST_HEADERS,
                timeout=_REQUEST_TIMEOUT,
                allow_redirects=True,
                stream=True,
            )
            resp.raise_for_status()
            if "zip" not in resp.headers.get("Content-Type", "").lower() and not resp.content.startswith(b"PK"):
                raise RuntimeError("Cricsheet response did not look like a ZIP archive")

            frames = []
            with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
                csv_files = _match_csv_files(zf.namelist())
                logger.info("Found %d per-match CSV files in archive", len(csv_files))
                for name in csv_files:
                    try:
                        with zf.open(name) as f:
                            df = pd.read_csv(f, low_memory=False)
                            frames.append(df)
                    except Exception as e:
                        logger.warning("Could not parse %s: %s", name, e)

            if not frames:
                raise RuntimeError("No valid CSVs found in Cricsheet zip")

            combined = pd.concat(frames, ignore_index=True)
            break
        except Exception as exc:
            status_code = None
            if isinstance(exc, requests.HTTPError) and exc.response is not None:
                status_code = exc.response.status_code
            if status_code in (403, 415, 429):
                logger.warning(
                    "Cricsheet download was rejected by the upstream server (HTTP %s); using cached parquet",
                    status_code,
                )
                return _fallback_to_cache(cached_path)
            if attempt < _MAX_RETRIES:
                logger.warning(
                    "Cricsheet download attempt %d failed: %s; retrying in %ds", attempt, exc, _RETRY_BACKOFF
                )
                time.sleep(_RETRY_BACKOFF)
            else:
                logger.warning("Cricsheet download failed after %d attempts: %s", _MAX_RETRIES, exc)
                return _fallback_to_cache(cached_path)
    else:
        return _fallback_to_cache(cached_path)

    combined = pd.concat(frames, ignore_index=True)
    logger.info("Loaded %d rows of ball-by-ball data", len(combined))

    # Normalise mixed-type string columns so parquet serialisation doesn't fail
    # (e.g. 'season' contains both "2020" and "2020/21")
    for col in combined.select_dtypes(include="object").columns:
        combined[col] = combined[col].astype(str)

    out_path = RAW_DIR / "ipl_ball_by_ball.parquet"
    combined.to_parquet(out_path, index=False)
    logger.info("Saved raw data to %s", out_path)
    return combined


def parse_match_info(match_id: str, payload: dict) -> dict:
    """Extract the match-level facts that only the JSON archive carries.

    The ball-by-ball CSVs have no toss, result, or stage fields; the per-match
    JSONs do. ``team1`` is the side that batted first and ``team2`` the chaser,
    which is what the stadium-finals analysis expects.
    """
    info = payload.get("info") or {}
    teams = list(info.get("teams") or [])
    innings = payload.get("innings") or []
    first_batting = None
    if innings and isinstance(innings[0], dict):
        first_batting = innings[0].get("team")
    if first_batting in teams and len(teams) == 2:
        team1 = first_batting
        team2 = next(team for team in teams if team != first_batting)
    elif len(teams) == 2:
        team1, team2 = teams[0], teams[1]
    else:
        team1, team2 = None, None
    toss = info.get("toss") or {}
    outcome = info.get("outcome") or {}
    dates = info.get("dates") or [None]
    season = info.get("season")
    return {
        "match_id": str(match_id),
        "match_date": dates[0],
        # Stringify: Cricsheet seasons are mixed int (2017) and str ("2020/21").
        "season": str(season) if season is not None else (str(dates[0])[:4] if dates[0] else None),
        "venue": info.get("venue"),
        "team1": team1,
        "team2": team2,
        "toss_winner": toss.get("winner"),
        "toss_decision": toss.get("decision"),
        "winner": outcome.get("winner"),
        "stage": (info.get("event") or {}).get("stage"),
    }


def download_ipl_match_info(max_age_hours: float = 23.0) -> pd.DataFrame:
    """Per-match toss/result/stage table from the Cricsheet JSON archive.

    Feeds compute_toss_advantage and build_stadium_finals. The archive is
    small (~5 MB) and its numeric match ids align exactly with the
    ball-by-ball CSV archive.
    """
    if MATCH_INFO_PATH.exists():
        age_hours = (time.time() - MATCH_INFO_PATH.stat().st_mtime) / 3600
        if age_hours < max_age_hours:
            logger.info("Match info archive is fresh (%.1fh) — reusing", age_hours)
            return pd.read_parquet(MATCH_INFO_PATH)

    logger.info("Downloading Cricsheet IPL match info from %s", CRICSHEET_IPL_JSON_URL)
    rows: list[dict] = []
    try:
        response = requests.get(
            CRICSHEET_IPL_JSON_URL,
            headers=_REQUEST_HEADERS,
            timeout=_REQUEST_TIMEOUT,
            allow_redirects=True,
        )
        response.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            for name in archive.namelist():
                if not name.endswith(".json"):
                    continue
                try:
                    rows.append(parse_match_info(Path(name).stem, json.loads(archive.read(name))))
                except Exception as exc:
                    logger.warning("Could not parse match info %s: %s", name, exc)
    except Exception as exc:
        logger.warning("Cricsheet match info download failed: %s", exc)
        if MATCH_INFO_PATH.exists():
            logger.warning("Falling back to cached match info at %s", MATCH_INFO_PATH)
            return pd.read_parquet(MATCH_INFO_PATH)
        return pd.DataFrame(columns=MATCH_INFO_COLUMNS)

    frame = pd.DataFrame(rows, columns=MATCH_INFO_COLUMNS)
    if not frame.empty:
        MATCH_INFO_PATH.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(MATCH_INFO_PATH, index=False)
        logger.info("Saved %d match info rows to %s", len(frame), MATCH_INFO_PATH)
    return frame


def compute_team_form(bbb: pd.DataFrame, last_n: int = 10) -> dict:
    """
    For each team, compute rolling form over their last N T20 matches.
    Returns dict keyed by team name.
    """
    required = {
        "match_id",
        "start_date",
        "batting_team",
        "bowling_team",
        "runs_off_bat",
        "extras",
        "wicket_type",
        "innings",
    }
    missing = required - set(bbb.columns)
    if missing:
        logger.warning("Missing columns for team form: %s", missing)
        return {}

    bbb = bbb.copy()
    bbb["start_date"] = pd.to_datetime(bbb["start_date"], errors="coerce")

    # Derive over number from the ball column (format: over.delivery, e.g. 5.3)
    if "ball" in bbb.columns:
        bbb["over"] = bbb["ball"].astype(float).apply(lambda x: int(x))

    match_meta = (
        bbb.groupby("match_id")
        .agg(
            start_date=("start_date", "first"),
            team1=("batting_team", "first"),
            team2=("bowling_team", "first"),
        )
        .reset_index()
    )

    innings_agg = (
        bbb.groupby(["match_id", "innings", "batting_team"])
        .agg(
            runs=("runs_off_bat", "sum"),
            extras=("extras", "sum"),
            wickets=("wicket_type", lambda x: x.notna().sum()),
        )
        .reset_index()
    )
    innings_agg["total_runs"] = innings_agg["runs"] + innings_agg["extras"]

    # Per-match totals for both teams (to compute opponent score and W/L)
    match_totals = (
        innings_agg[innings_agg["innings"].isin([1, 2])]
        .groupby(["match_id", "batting_team"])["total_runs"]
        .sum()
        .reset_index()
    )

    powerplay = bbb[bbb["over"].between(0, 5)] if "over" in bbb.columns else pd.DataFrame()
    death = bbb[bbb["over"].between(15, 19)] if "over" in bbb.columns else pd.DataFrame()

    pp_agg = (
        (
            powerplay.groupby(["match_id", "batting_team"])["runs_off_bat"]
            .sum()
            .reset_index()
            .rename(columns={"runs_off_bat": "powerplay_runs"})
        )
        if not powerplay.empty
        else pd.DataFrame(columns=["match_id", "batting_team", "powerplay_runs"])
    )

    death_bowl = (
        (
            death.groupby(["match_id", "bowling_team"])
            .agg(
                death_runs=("runs_off_bat", "sum"),
                death_extras=("extras", "sum"),
            )
            .reset_index()
        )
        if not death.empty
        else pd.DataFrame(columns=["match_id", "bowling_team", "death_runs", "death_extras"])
    )

    all_teams = set(bbb["batting_team"].dropna().unique())
    form_by_team = {}

    for team in all_teams:
        team_innings = innings_agg[innings_agg["batting_team"] == team].copy()

        # Defensive: ensure match_meta has the columns we need
        merge_cols = ["match_id"]
        if "start_date" in match_meta.columns:
            merge_cols.append("start_date")

        team_innings = team_innings.merge(match_meta[merge_cols], on="match_id", how="left")

        # Sort by start_date if available, otherwise keep original order
        if "start_date" in team_innings.columns:
            team_innings = team_innings.sort_values("start_date", ascending=False).head(last_n)
        else:
            team_innings = team_innings.head(last_n)

        pp_team = pp_agg[pp_agg["batting_team"] == team]
        death_team = death_bowl[death_bowl["bowling_team"] == team]

        # Build a lookup: match_id → {opponent, team_score, opp_score, winner}
        team_scores = match_totals[match_totals["batting_team"] == team][["match_id", "total_runs"]].rename(
            columns={"total_runs": "team_score"}
        )
        opp_scores = match_totals[match_totals["batting_team"] != team][
            ["match_id", "batting_team", "total_runs"]
        ].rename(columns={"total_runs": "opp_score", "batting_team": "opponent"})
        match_lookup = team_scores.merge(opp_scores, on="match_id", how="left").set_index("match_id")

        results = []
        for _, row in team_innings.iterrows():
            mid = row["match_id"]

            inns_pp = pp_team[pp_team["match_id"] == mid]
            pp_runs = int(inns_pp["powerplay_runs"].values[0]) if not inns_pp.empty else None

            inns_death = death_team[death_team["match_id"] == mid]
            if not inns_death.empty:
                d_runs = inns_death["death_runs"].values[0] + inns_death["death_extras"].values[0]
                death_econ = round(d_runs / 4, 2) if d_runs else None
            else:
                death_econ = None

            meta = match_lookup.loc[mid] if mid in match_lookup.index else None
            opponent = str(meta["opponent"]) if meta is not None and pd.notna(meta.get("opponent")) else None
            team_score = (
                int(meta["team_score"])
                if meta is not None and pd.notna(meta.get("team_score"))
                else int(row["total_runs"])
            )
            opp_score = int(meta["opp_score"]) if meta is not None and pd.notna(meta.get("opp_score")) else None
            won = (team_score > opp_score) if opp_score is not None else None

            # Defensive: check if start_date exists in row before accessing
            if "start_date" in row.index and pd.notna(row["start_date"]):
                match_date = (
                    str(row["start_date"].date()) if hasattr(row["start_date"], "date") else str(row["start_date"])
                )
            else:
                match_date = None

            results.append(
                {
                    "match_id": mid,
                    "date": match_date,
                    "innings": int(row["innings"]),
                    "opponent": opponent,
                    "result": ("W" if won else "L") if won is not None else None,
                    "score": team_score,
                    "opp_score": opp_score,
                    "wickets": int(row["wickets"]),
                    "powerplay_runs": pp_runs,
                    "death_economy": death_econ,
                }
            )

        form_by_team[team] = results

    return form_by_team


def compute_player_stats(bbb: pd.DataFrame) -> dict:
    """
    Compute rolling batter and bowler stats for the last 10 T20 innings.
    Returns {"batters": {...}, "bowlers": {...}}
    """
    required_bat = {"striker", "runs_off_bat", "match_id"}
    required_bowl = {"bowler", "runs_off_bat", "wicket_type", "match_id"}

    bbb = bbb.copy()

    # Only convert start_date if it exists
    if "start_date" in bbb.columns:
        bbb["start_date"] = pd.to_datetime(bbb["start_date"], errors="coerce")

    batters = {}
    if required_bat.issubset(bbb.columns):
        agg_dict = {
            "runs": ("runs_off_bat", "sum"),
            "balls": ("runs_off_bat", "count"),
            "sixes": ("runs_off_bat", lambda values: int((values == 6).sum())),
            "fours": ("runs_off_bat", lambda values: int((values == 4).sum())),
        }
        # Only include start_date in aggregation if it exists
        if "start_date" in bbb.columns:
            agg_dict["start_date"] = ("start_date", "first")

        bat_agg = (
            bbb.groupby(["match_id", "striker"]).agg(**agg_dict).reset_index().rename(columns={"striker": "batter"})
        )

        # Sort by start_date if available
        if "start_date" in bat_agg.columns:
            bat_agg = bat_agg.sort_values("start_date", ascending=False)

        for player, grp in bat_agg.groupby("batter"):
            last10 = grp.head(10)
            scores = last10["runs"].tolist()
            avg = round(last10["runs"].mean(), 1) if not last10.empty else 0
            sr = round(last10["runs"].sum() / last10["balls"].sum() * 100, 1) if last10["balls"].sum() > 0 else 0
            batters[player] = {
                "recent_scores": scores,
                "recent_avg": avg,
                "recent_sr": sr,
                # Career aggregates feed the season leaderboards
                # (orange cap / most sixes) with verified archive totals.
                "total_runs": int(grp["runs"].sum()),
                "total_sixes": int(grp["sixes"].sum()),
                "total_fours": int(grp["fours"].sum()),
                "matches": int(len(grp)),
            }

    bowlers = {}
    if required_bowl.issubset(bbb.columns):
        bowl_agg_dict = {
            "runs": ("runs_off_bat", "sum"),
            "extras": ("extras", "sum") if "extras" in bbb.columns else ("runs_off_bat", lambda x: 0),
            "wickets": ("wicket_type", lambda x: x.notna().sum()),
            "balls": ("runs_off_bat", "count"),
        }
        # Only include start_date in aggregation if it exists
        if "start_date" in bbb.columns:
            bowl_agg_dict["start_date"] = ("start_date", "first")

        bowl_agg = bbb.groupby(["match_id", "bowler"]).agg(**bowl_agg_dict).reset_index()

        # Sort by start_date if available
        if "start_date" in bowl_agg.columns:
            bowl_agg = bowl_agg.sort_values("start_date", ascending=False)

        for player, grp in bowl_agg.groupby("bowler"):
            last5 = grp.head(5)
            total_balls = last5["balls"].sum()
            total_runs = last5["runs"].sum()
            economy = round(total_runs / (total_balls / 6), 2) if total_balls > 0 else 0
            wickets_list = last5["wickets"].tolist()
            bowlers[player] = {
                "wickets_last5": wickets_list,
                "recent_economy": economy,
                "recent_wickets_per_match": round(sum(wickets_list) / len(wickets_list), 2) if wickets_list else 0,
                # Career aggregates feed the purple-cap leaderboard.
                "total_wickets": int(grp["wickets"].sum()),
                "balls": int(grp["balls"].sum()),
                "matches": int(len(grp)),
            }

    return {"batters": batters, "bowlers": bowlers}


def compute_venue_stats(bbb: pd.DataFrame) -> dict:
    """Compute first-innings avg and chase win rate per venue."""
    required = {"venue", "innings", "batting_team", "bowling_team", "runs_off_bat", "extras", "match_id"}
    if not required.issubset(bbb.columns):
        logger.warning("Missing columns for venue stats")
        return {}

    bbb = bbb.copy()
    innings_totals = (
        bbb.groupby(["match_id", "venue", "innings", "batting_team"])
        .agg(runs=("runs_off_bat", "sum"), extras=("extras", "sum"))
        .reset_index()
    )
    innings_totals["total"] = innings_totals["runs"] + innings_totals["extras"]

    first_inn = innings_totals[innings_totals["innings"] == 1]
    venue_avg = first_inn.groupby("venue")["total"].mean().round(1).to_dict()

    # Restrict to regular innings only (super overs create innings 3/4 etc.)
    reg_innings = innings_totals[innings_totals["innings"].isin([1, 2])]
    match_results = reg_innings.pivot_table(
        index=["match_id", "venue"], columns="innings", values="total"
    ).reset_index()
    match_results.columns = ["match_id", "venue", "inn1", "inn2"]
    match_results = match_results.dropna(subset=["inn1", "inn2"])
    match_results["chaser_won"] = match_results["inn2"] > match_results["inn1"]
    chase_rate = match_results.groupby("venue")["chaser_won"].mean().round(3).to_dict()

    venues = {}
    for v in set(list(venue_avg.keys()) + list(chase_rate.keys())):
        venues[v] = {
            "avg_first_innings": venue_avg.get(v),
            "chase_win_rate": chase_rate.get(v),
        }
    return venues


def run(save_path: Path | None = None) -> dict:
    """Full Cricsheet pipeline: download → process → return aggregates."""
    bbb = download_ipl_data()
    team_form = compute_team_form(bbb)
    player_stats = compute_player_stats(bbb)
    venue_stats = compute_venue_stats(bbb)
    return {
        "team_form": team_form,
        "player_stats": player_stats,
        "venue_stats": venue_stats,
        "historical_coverage": historical_coverage(bbb, DEFAULT_COMPETITION),
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = run()
    logger.info("Team form computed for %d teams", len(result["team_form"]))
    logger.info(
        "Player stats: %d batters, %d bowlers",
        len(result["player_stats"]["batters"]),
        len(result["player_stats"]["bowlers"]),
    )
    logger.info("Venue stats: %d venues", len(result["venue_stats"]))
