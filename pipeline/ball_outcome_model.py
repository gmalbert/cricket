"""Ball-outcome distribution model used by in-play simulation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd


BALL_FEATURES = [
    "over_num", "ball_in_over", "runs_scored_so_far", "wickets_lost",
    "required_run_rate", "current_run_rate", "batting_avg_l10",
    "bowler_economy_l10", "bowler_wicket_rate_l10", "is_powerplay",
    "is_death_overs", "pitch_type_encoded", "format_overs", "target",
]
OUTCOME_LABELS = ("dot", "single", "two", "three", "four", "six", "extra", "wicket")
MODEL_PATH = Path(__file__).parent.parent / "cache" / "models" / "ball_outcome_model.joblib"


def encode_ball_outcome(row: pd.Series | dict[str, Any]) -> int:
    wicket = row.get("player_dismissed") or row.get("wicket_type")
    if wicket:
        return 7
    extras = float(row.get("extras", 0) or 0)
    if extras and (row.get("wides") or row.get("noballs") or row.get("noball")):
        return 6
    runs = int(row.get("batsman_runs", row.get("runs_off_bat", 0)) or 0)
    return {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 6: 5}.get(runs, 6)


def _features(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    for column in BALL_FEATURES:
        if column not in out:
            out[column] = 0.0
        out[column] = pd.to_numeric(out[column], errors="coerce").fillna(0.0)
    return out[BALL_FEATURES]


def train_ball_outcome_model(
    pbp: pd.DataFrame, *, model_path: Path = MODEL_PATH,
) -> dict[str, Any]:
    """Train a multiclass classifier and persist its feature/label contract."""
    if pbp.empty:
        raise ValueError("ball-by-ball training data is empty")
    target = pbp["ball_outcome_code"] if "ball_outcome_code" in pbp else pbp.apply(encode_ball_outcome, axis=1)
    if target.nunique() < 2:
        raise ValueError("at least two ball outcome classes are required")
    try:
        from xgboost import XGBClassifier

        estimator = XGBClassifier(
            n_estimators=300, max_depth=5, learning_rate=0.05,
            objective="multi:softprob", num_class=len(OUTCOME_LABELS),
            random_state=42, eval_metric="mlogloss",
        )
    except ImportError:
        from sklearn.ensemble import HistGradientBoostingClassifier

        estimator = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, random_state=42)
    estimator.fit(_features(pbp), target.astype(int))
    model_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"model": estimator, "features": BALL_FEATURES, "labels": OUTCOME_LABELS}
    joblib.dump(payload, model_path)
    return {"path": str(model_path), "rows": len(pbp), "classes": sorted(int(v) for v in target.unique())}


def predict_ball_outcomes(ball_state: pd.DataFrame, *, model_path: Path = MODEL_PATH) -> np.ndarray:
    if not model_path.exists():
        raise FileNotFoundError(f"Ball outcome model is unavailable: {model_path}")
    payload = joblib.load(model_path)
    probabilities = payload["model"].predict_proba(_features(ball_state))
    full = np.zeros((len(ball_state), len(OUTCOME_LABELS)), dtype=float)
    for index, label in enumerate(payload["model"].classes_):
        full[:, int(label)] = probabilities[:, index]
    return full
