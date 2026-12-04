"""Research-analytics pipeline contracts: Cricsheet zip parsing, death-over
classification, career aggregates, and the season leaderboards they feed."""

from __future__ import annotations

import pandas as pd

from pipeline.advanced_analytics import _records, build_leaderboards
from pipeline.death_overs import classify_death_over_bowlers
from pipeline.fetch_cricsheet import _match_csv_files, compute_player_stats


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
