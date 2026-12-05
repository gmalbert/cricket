"""Research-analytics pipeline contracts: Cricsheet zip parsing, death-over
classification, career aggregates, and the season leaderboards they feed."""

from __future__ import annotations

import pandas as pd

from pipeline.advanced_analytics import (
    _records,
    build_advanced_analytics,
    build_ipl_leaderboards,
    build_leaderboards,
)
from pipeline.death_overs import classify_death_over_bowlers
from pipeline.fetch_cricsheet import _match_csv_files, compute_player_stats, parse_match_info


def test_match_csv_files_excludes_aggregate():
    namelist = ["README.txt", "all_matches.csv", "335650.csv", "1426269_info.csv", "sub/501265.csv"]
    assert _match_csv_files(namelist) == ["335650.csv", "sub/501265.csv"]


def test_match_csv_files_falls_back_to_name_exclusion():
    # If the per-match naming convention changes, the aggregate must still go.
    namelist = ["all_matches.csv", "match-a.csv", "match-b.csv"]
    assert _match_csv_files(namelist) == ["match-a.csv", "match-b.csv"]


def _ball_frame(rows: list[tuple[str, str, str, int, str | None]]) -> pd.DataFrame:
    return pd.DataFrame(
        rows,
        columns=["ball", "bowler", "striker", "runs_off_bat", "wicket_type"],
    )


def test_records_float_nan_becomes_null_not_bare_nan():
    """_records must not let float64 NaN leak into JSON as a bare NaN token."""
    frame = pd.DataFrame({"player": ["A", "B"], "rate": [1.5, float("nan")]})
    records = _records(frame)
    assert records[1]["rate"] is None


def test_death_overs_derives_one_based_over_from_delivery_label():
    rows = [
        # over index 14 -> over 15 (non-death), over index 15 -> over 16 (death)
        ("14.1", "Bowler A", "Batter X", 1, None),
        ("14.2", "Bowler A", "Batter X", 6, None),
        ("15.1", "Bowler A", "Batter X", 2, "bowled"),
        ("15.2", "Bowler A", "Batter X", 1, None),
    ]
    stats = classify_death_over_bowlers(_ball_frame(rows))
    row = stats[stats["bowler"] == "Bowler A"].iloc[0]
    assert row["death_balls"] == 2
    assert row["non_death_balls"] == 2
    assert row["death_runs"] == 3
    assert row["death_wickets"] == 1


def test_death_overs_accepts_explicit_over_num_column():
    frame = _ball_frame([("0.1", "Bowler A", "Batter X", 1, None)])
    frame["over_num"] = [17]
    stats = classify_death_over_bowlers(frame)
    assert stats.loc[0, "death_balls"] == 1


def _bbb_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "match_id": ["m1", "m1", "m1", "m1", "m2", "m2"],
            "striker": ["Batter X", "Batter X", "Batter Y", "Batter X", "Batter Y", "Batter X"],
            "bowler": ["Bowler A", "Bowler A", "Bowler B", "Bowler A", "Bowler B", "Bowler B"],
            "runs_off_bat": [6, 4, 1, 2, 6, 0],
            "extras": [0, 0, 0, 0, 0, 0],
            "wicket_type": [None, None, "caught", None, None, None],
            "start_date": ["2026-01-01"] * 6,
        }
    )


def test_compute_player_stats_includes_career_aggregates():
    stats = compute_player_stats(_bbb_frame())
    batter = stats["batters"]["Batter X"]
    assert batter["total_runs"] == 12
    assert batter["total_sixes"] == 1
    assert batter["total_fours"] == 1
    assert batter["matches"] == 2
    # The lone dismissal is caught off Bowler B in match m1.
    bowler_a = stats["bowlers"]["Bowler A"]
    assert bowler_a["total_wickets"] == 0
    assert bowler_a["balls"] == 3
    assert bowler_a["matches"] == 1
    bowler_b = stats["bowlers"]["Bowler B"]
    assert bowler_b["total_wickets"] == 1
    assert bowler_b["balls"] == 3
    assert bowler_b["matches"] == 2


def test_build_leaderboards_populates_all_four_categories():
    stats = {
        "batters": {
            "Batter X": {"total_runs": 500, "total_sixes": 30, "matches": 10},
            "Batter Y": {"total_runs": 400, "total_sixes": 45, "matches": 10},
        },
        "bowlers": {
            "Bowler A": {"total_wickets": 20, "recent_economy": 7.5, "balls": 300, "matches": 10},
            "Bowler B": {"total_wickets": 14, "recent_economy": 6.9, "balls": 90, "matches": 10},
            "Bowler C": {"total_wickets": 5, "recent_economy": 5.0, "balls": 30, "matches": 3},
        },
    }
    leaderboards = build_leaderboards(stats)
    assert leaderboards["orange_cap"][0]["player"] == "Batter X"
    assert leaderboards["most_sixes"][0]["player"] == "Batter Y"
    assert leaderboards["purple_cap"][0]["player"] == "Bowler A"
    # Economy is ascending (lower is better) and requires >= 60 career balls,
    # so Bowler B leads and the small-sample Bowler C is excluded.
    assert leaderboards["best_economy"][0]["player"] == "Bowler B"
    assert all(row["player"] != "Bowler C" for row in leaderboards["best_economy"])


def test_parse_match_info_extracts_toss_result_and_stage():
    payload = {
        "info": {
            "teams": ["Gujarat Titans", "Royal Challengers Bengaluru"],
            "dates": ["2026-05-31"],
            "season": 2026,
            "venue": "Narendra Modi Stadium, Ahmedabad",
            "event": {"name": "Indian Premier League", "stage": "Final"},
            "toss": {"winner": "Royal Challengers Bengaluru", "decision": "field"},
            "outcome": {"winner": "Royal Challengers Bengaluru", "by": {"wickets": 5}},
        },
        "innings": [{"team": "Gujarat Titans"}],
    }
    row = parse_match_info("1535465", payload)
    assert row["team1"] == "Gujarat Titans"  # batted first
    assert row["team2"] == "Royal Challengers Bengaluru"  # chased
    assert row["toss_winner"] == "Royal Challengers Bengaluru"
    assert row["toss_decision"] == "field"
    assert row["winner"] == "Royal Challengers Bengaluru"
    assert row["stage"] == "Final"
    # Cricsheet seasons mix int (2017) and str ("2020/21"); always stringify.
    assert row["season"] == "2026"


def test_build_advanced_analytics_feeds_toss_and_finals_from_match_info(tmp_path):
    match_info = pd.DataFrame([
        {"venue": "V", "toss_winner": "A", "toss_decision": "bat", "winner": "A", "team2": "B", "stage": "Final"},
        {"venue": "V", "toss_winner": "B", "toss_decision": "field", "winner": "B", "team2": "B", "stage": "Final"},
        {"venue": "V", "toss_winner": "A", "toss_decision": "field", "winner": "A", "team2": "A", "stage": None},
    ])
    adv = build_advanced_analytics(tmp_path / "missing.parquet", {}, match_info=match_info)
    assert len(adv["toss_advantage"]) == 1
    assert adv["toss_advantage"][0]["sample_size"] == 3
    assert len(adv["stadium_finals"]) == 1
    assert adv["stadium_finals"][0]["finals"] == 2
    assert adv["stadium_finals"][0]["chasing_wins"] == 1  # B chased and won once
    # Result analytics ran even though the ball-by-ball archive is missing.
    assert any("Raw ball-by-ball archive" in note for note in adv["errors"])


def test_build_advanced_analytics_notes_missing_match_info(tmp_path):
    adv = build_advanced_analytics(tmp_path / "missing.parquet", {})
    assert adv["toss_advantage"] == []
    assert adv["stadium_finals"] == []
    assert any("match info archive is unavailable" in note for note in adv["errors"])


def _ipl_balls_frame() -> pd.DataFrame:
    """A six, a four, a bowler-credited wicket, a run-out, and filler dots.

    The filler exists so the bowler clears the 60-delivery qualification the
    bowling leaderboards require (same threshold the merged-pool version used).
    """
    rows = [
        {"match_id": "m1", "striker": "IPL Batter", "bowler": "IPL Bowler", "runs_off_bat": 6, "wicket_type": None},
        {"match_id": "m1", "striker": "IPL Batter", "bowler": "IPL Bowler", "runs_off_bat": 4, "wicket_type": None},
        {"match_id": "m1", "striker": "Other Batter", "bowler": "IPL Bowler", "runs_off_bat": 0, "wicket_type": "bowled"},
        {"match_id": "m1", "striker": "Other Batter", "bowler": "IPL Bowler", "runs_off_bat": 0, "wicket_type": "run out"},
    ]
    rows.extend(
        {"match_id": "m1", "striker": "Other Batter", "bowler": "IPL Bowler", "runs_off_bat": 0, "wicket_type": None}
        for _ in range(57)
    )
    return pd.DataFrame(rows)


def test_build_ipl_leaderboards_scope_and_credit():
    lb = build_ipl_leaderboards(_ipl_balls_frame())
    orange = lb["orange_cap"][0]
    assert orange["player"] == "IPL Batter"
    assert orange["total_runs"] == 10
    assert orange["total_sixes"] == 1
    assert orange["total_fours"] == 1
    assert orange["matches"] == 1
    purple = lb["purple_cap"][0]
    # Run-outs are not credited to the bowler: only the "bowled" counts.
    assert purple["player"] == "IPL Bowler"
    assert purple["total_wickets"] == 1
    assert purple["matches"] == 1


def test_build_ipl_leaderboards_requires_core_columns():
    empty = build_ipl_leaderboards(pd.DataFrame(columns=["match_id"]))
    assert empty == {"orange_cap": [], "purple_cap": [], "most_sixes": [], "best_economy": []}


def test_build_advanced_analytics_scopes_leaderboards_to_archive(tmp_path):
    raw = tmp_path / "balls.parquet"
    _ipl_balls_frame().to_parquet(raw)
    # A Test-only player in the merged pool must NOT appear in the
    # archive-scoped leaderboards.
    merged_stats = {
        "batters": {"Test Legend": {"total_runs": 99999, "total_sixes": 999, "matches": 10}},
        "bowlers": {},
    }
    adv = build_advanced_analytics(raw, merged_stats)
    assert adv["leaderboards"]["orange_cap"][0]["player"] == "IPL Batter"
    assert all(row["player"] != "Test Legend" for row in adv["leaderboards"]["orange_cap"])
    # Without the archive, the merged-pool fallback keeps working.
    fallback = build_advanced_analytics(tmp_path / "missing.parquet", merged_stats)
    assert fallback["leaderboards"]["orange_cap"][0]["player"] == "Test Legend"
