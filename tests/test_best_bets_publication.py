import json

from pipeline import run_manager
from scripts import export_best_bets


def _write(cache, key, data, run_id):
    (cache / f"{key}.json").write_text(
        json.dumps({"source_run_id": run_id, "data": data}), encoding="utf-8"
    )


def _paths(monkeypatch, tmp_path):
    for key in ("value_bets", "todays_matches", "market_policy", "out"):
        monkeypatch.setattr(export_best_bets, f"{key.upper()}_PATH", tmp_path / f"{key}.json")


def test_successful_empty_promotion_retires_legacy_bets(monkeypatch, tmp_path):
    cache = tmp_path / "cache"
    runs = cache / "runs"
    runs.mkdir(parents=True)
    monkeypatch.setattr(run_manager, "CACHE_DIR", cache)
    monkeypatch.setattr(run_manager, "RUNS_DIR", runs)
    _paths(monkeypatch, cache)
    _write(cache, "value_bets", [{"match": "old"}], "legacy")
    _write(cache, "player_props", [{"match": "old"}], "legacy")

    with run_manager.PipelineRun() as run:
        for key, data in {
            "value_bets": [],
            "player_props": [],
            "todays_matches": [{"match_id": "current"}],
            "market_policy": {"match_winner": {"status": "disabled"}},
        }.items():
            run.write_output(key, {"source_run_id": run.run_id, "data": data})
        assert run.validate_outputs(["value_bets", "todays_matches", "market_policy"])
        run.mark_success()

    assert json.loads((cache / "value_bets.json").read_text())["data"] == []
    assert json.loads((cache / "player_props.json").read_text())["source_run_id"] == "legacy"
    export_best_bets.main()
    output = json.loads((cache / "out.json").read_text())
    assert output["bets"] == []
    assert output["meta"]["source_run_id"] == run.run_id
    assert output["meta"]["empty_reason"] == "all_markets_held_by_policy"


def test_mismatched_bets_are_withheld_and_explained(monkeypatch, tmp_path):
    _paths(monkeypatch, tmp_path)
    _write(tmp_path, "value_bets", [{"match": "old"}], "legacy")
    _write(tmp_path, "todays_matches", [{"match_id": "current"}], "current")
    export_best_bets.main()
    output = json.loads((tmp_path / "out.json").read_text())
    assert output["bets"] == []
    assert output["meta"]["empty_reason"] == "cache_run_mismatch"
