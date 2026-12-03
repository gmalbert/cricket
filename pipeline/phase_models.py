"""Powerplay and death-overs score distribution models."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd


POWERPLAY_FEATURES = [
    "batting_team_pp_avg_l10", "bowling_team_pp_avg_conceded_l10", "opening_bat1_sr_l10",
    "opening_bat2_sr_l10", "opening_bowl1_economy_l10", "pitch_type_encoded",
    "toss_winner_batting", "venue_pp_avg", "format_overs",
]
DEATH_FEATURES = [
    "batting_team_death_avg_l10", "bowling_team_death_avg_conceded_l10", "finishers_sr_l10",
    "death_bowler_economy_l10", "wickets_in_hand", "pitch_type_encoded", "dew_factor",
    "innings", "venue_death_avg", "format_overs",
]
MODEL_DIR = Path(__file__).parent.parent / "cache" / "models"


def _matrix(frame: pd.DataFrame, features: list[str], medians: dict[str, float] | None = None) -> tuple[pd.DataFrame, dict[str, float]]:
    out = frame.copy()
    learned = dict(medians or {})
    for feature in features:
        values = pd.to_numeric(out.get(feature, pd.Series(0, index=out.index)), errors="coerce")
        if feature not in learned:
            learned[feature] = float(values.median()) if values.notna().any() else 0.0
        out[feature] = values.fillna(learned[feature])
    return out[features], learned


def train_phase_model(frame: pd.DataFrame, phase: str, *, model_dir: Path = MODEL_DIR) -> dict[str, Any]:
    if phase not in {"powerplay", "death"}:
        raise ValueError("phase must be 'powerplay' or 'death'")
    target = f"{phase}_runs"
    if frame.empty or target not in frame:
        raise ValueError(f"Training data requires {target}")
    features = POWERPLAY_FEATURES if phase == "powerplay" else DEATH_FEATURES
    matrix, medians = _matrix(frame, features)
    try:
        from xgboost import XGBRegressor

        estimator = XGBRegressor(n_estimators=300, max_depth=4, learning_rate=0.05, random_state=42)
    except ImportError:
        from sklearn.ensemble import HistGradientBoostingRegressor

        estimator = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, random_state=42)
    estimator.fit(matrix, pd.to_numeric(frame[target], errors="coerce").fillna(frame[target].median()))
    residuals = pd.to_numeric(frame[target], errors="coerce") - estimator.predict(matrix)
    payload = {"model": estimator, "features": features, "medians": medians, "residual_std": float(np.nanstd(residuals))}
    model_dir.mkdir(parents=True, exist_ok=True)
    path = model_dir / f"{phase}_model.joblib"
    joblib.dump(payload, path)
    return {"path": str(path), "rows": len(frame), "residual_std": payload["residual_std"]}


def predict_phase(frame: pd.DataFrame, phase: str, *, model_dir: Path = MODEL_DIR) -> pd.DataFrame:
    path = model_dir / f"{phase}_model.joblib"
    if not path.exists():
        raise FileNotFoundError(path)
    payload = joblib.load(path)
    matrix, _ = _matrix(frame, payload["features"], payload["medians"])
    point = payload["model"].predict(matrix)
    spread = max(float(payload.get("residual_std", 0)), 1.0)
    out = frame.copy()
    out[f"predicted_{phase}_runs"] = np.round(point, 2)
    out[f"{phase}_lower_80"] = np.round(point - 1.282 * spread, 2)
    out[f"{phase}_upper_80"] = np.round(point + 1.282 * spread, 2)
    out["market_status"] = "research_only"
    return out
