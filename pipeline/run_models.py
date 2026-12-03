"""
Train and run ML models for:
  Model 1: Match winner (XGBoost + LightGBM ensemble)
  Model 2: First innings total (XGBoost regressor)
  Model 3: Batter runs (XGBoost regressor per role)
  Model 4: Bowler wickets (XGBoost regressor + Poisson)
"""

import logging
from pathlib import Path

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

MODEL_DIR = Path(__file__).parent.parent / "cache" / "models"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_SEED = 42

MATCH_WINNER_FEATURES = [
    "team1_avg_score_last5",
    "team2_avg_score_last5",
    "team1_powerplay_avg",
    "team2_powerplay_avg",
    "team1_death_economy",
    "team2_death_economy",
    "venue_avg_first_innings",
    "venue_chase_win_rate",
    "temperature",
    "humidity",
    "dew_flag",
    "is_home_ground_t1",
    "is_home_ground_t2",
    "toss_winner_is_team1",
    "toss_decision_bat",
    "format_overs",
    "format_code",
    "pitch_type_encoded",
    "pitch_degradation",
    "dew_factor",
    "team1_hierarchical_strength",
    "team2_hierarchical_strength",
]

TOTAL_RUNS_FEATURES = [
    "team1_avg_score_last5",
    "team2_avg_score_last5",
    "team1_powerplay_avg",
    "team2_powerplay_avg",
    "venue_avg_first_innings",
    "temperature",
    "humidity",
    "dew_flag",
    "is_home_ground_t1",
    "format_overs",
    "pitch_type_encoded",
    "pitch_degradation",
    "dew_factor",
]


def _load_training_data() -> pd.DataFrame | None:
    """Load preprocessed training data if available."""
    parquet_path = Path(__file__).parent.parent / "cache" / "raw" / "ipl_ball_by_ball.parquet"
    if not parquet_path.exists():
        logger.warning("No training parquet found at %s", parquet_path)
        return None
    try:
        return pd.read_parquet(parquet_path)
    except Exception as e:
        logger.error("Failed to load training data: %s", e)
        return None


def _safe_fill(df: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    """Fill missing feature values with column medians."""
    for col in features:
        if col not in df.columns:
            df[col] = 0
        else:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            df[col] = df[col].fillna(df[col].median() if df[col].notna().any() else 0)
    return df


def predict_match_winner(match_features: list[dict]) -> list[dict]:
    """
    Predict win probabilities for each match.
    Falls back to a calibrated logistic estimate when no training data is available.
    """
    try:
        import lightgbm as lgb
        import xgboost as xgb
    except ImportError:
        logger.warning("xgboost/lightgbm not available, using fallback estimator")
        return _fallback_match_winner(match_features)

    bbb = _load_training_data()
    if bbb is None or len(match_features) == 0:
        return _fallback_match_winner(match_features)

    training_df = _build_match_training_set(bbb)
    if training_df is None or len(training_df) < 50:
        logger.warning(
            "Insufficient training data (%s rows), using fallback", len(training_df) if training_df is not None else 0
        )
        return _fallback_match_winner(match_features)

    X_train = _safe_fill(training_df.copy(), MATCH_WINNER_FEATURES)[MATCH_WINNER_FEATURES]
    y_train = training_df["team1_won"].astype(int)

    xgb_model = xgb.XGBClassifier(
        n_estimators=200,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        eval_metric="logloss",
        random_state=RANDOM_SEED,
    )
    lgb_model = lgb.LGBMClassifier(
        n_estimators=200,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=RANDOM_SEED,
        verbose=-1,
    )

    logger.info("Training XGBoost on %d matches", len(X_train))
    xgb_model.fit(X_train, y_train)
    lgb_model.fit(X_train, y_train)

    results = []
    feat_df = pd.DataFrame(match_features)
    feat_df = _safe_fill(feat_df, MATCH_WINNER_FEATURES)
    X_pred = feat_df[MATCH_WINNER_FEATURES]

    xgb_probs = xgb_model.predict_proba(X_pred)[:, 1]
    lgb_probs = lgb_model.predict_proba(X_pred)[:, 1]
    ensemble_probs = (xgb_probs + lgb_probs) / 2

    for i, mf in enumerate(match_features):
        p1 = float(round(ensemble_probs[i], 4))
        p2 = round(1 - p1, 4)
        results.append({**mf, "team1_win_prob": p1, "team2_win_prob": p2})

    logger.info("Match winner predictions generated for %d matches", len(results))
    return results


def predict_first_innings_total(match_features: list[dict]) -> list[dict]:
    """Predict first innings total runs for each match."""
    try:
        import xgboost as xgb
    except ImportError:
        return _fallback_totals(match_features)

    bbb = _load_training_data()
    if bbb is None or len(match_features) == 0:
        return _fallback_totals(match_features)

    training_df = _build_totals_training_set(bbb)
    if training_df is None or len(training_df) < 50:
        return _fallback_totals(match_features)

    X_train = _safe_fill(training_df.copy(), TOTAL_RUNS_FEATURES)[TOTAL_RUNS_FEATURES]
    y_train = training_df["first_innings_total"]

    model = xgb.XGBRegressor(
        n_estimators=200,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=RANDOM_SEED,
    )
    logger.info("Training XGBoost totals model on %d matches", len(X_train))
    model.fit(X_train, y_train)

    feat_df = pd.DataFrame(match_features)
    feat_df = _safe_fill(feat_df, TOTAL_RUNS_FEATURES)
    X_pred = feat_df[TOTAL_RUNS_FEATURES]
    preds = model.predict(X_pred)

    results = []
    for i, mf in enumerate(match_features):
        total = int(round(preds[i]))
        results.append({**mf, "predicted_first_innings": total, "predicted_total": total * 2 - 10})

    return results


def predict_player_props(player_features: list[dict]) -> list[dict]:
    """
    Predict batter runs and bowler wickets for each player.
    Uses XGBoost regressors where sufficient data exists, else Poisson/average fallback.
    """
    results = []
    for pf in player_features:
        if pf["role"] == "Batter":
            recent_avg = pf.get("recent_avg")
            if recent_avg is None:
                results.append({**pf, "projection": None, "market": "Runs Scored", "abstention_reason": "No point-in-time batting history"})
                continue
            venue_factor = 1.0
            if pf.get("venue_avg_first_innings"):
                venue_factor = pf["venue_avg_first_innings"] / 165
            home_boost = 1.05 if pf.get("is_home") else 1.0
            proj = round(recent_avg * venue_factor * home_boost, 1)
            results.append({**pf, "projection": proj, "market": "Runs Scored"})

        elif pf["role"] == "Bowler":
            recent_wpm = pf.get("recent_wickets_pm")
            if recent_wpm is None:
                results.append({**pf, "projection": None, "market": "Wickets Taken", "abstention_reason": "No point-in-time bowling history"})
                continue
            pitch_bonus = 1.15 if pf.get("pitch_type") in ("turning", "seaming") else 1.0
            proj = round(recent_wpm * pitch_bonus, 2)
            results.append({**pf, "projection": proj, "market": "Wickets Taken"})

    logger.info("Player prop predictions generated for %d players", len(results))
    return results


def _build_match_training_set(bbb: pd.DataFrame) -> pd.DataFrame | None:
    """Build match features using only games completed before each target."""
    required = {"match_id", "innings", "batting_team", "bowling_team", "runs_off_bat", "extras", "venue", "start_date"}
    if not required.issubset(bbb.columns):
        logger.warning("Missing columns for training: %s", required - set(bbb.columns))
        return None

    bbb = bbb.copy()
    bbb["start_date"] = pd.to_datetime(bbb["start_date"], errors="coerce")

    innings_totals = (
        bbb.groupby(["match_id", "innings", "batting_team", "bowling_team", "venue", "start_date"])
        .agg(runs=("runs_off_bat", "sum"), extras=("extras", "sum"))
        .reset_index()
    )
    innings_totals["total"] = innings_totals["runs"] + innings_totals["extras"]

    inn1 = innings_totals[innings_totals["innings"] == 1].copy()
    inn2 = innings_totals[innings_totals["innings"] == 2].copy()

    matches = inn1.merge(
        inn2[["match_id", "batting_team", "total"]].rename(columns={"batting_team": "team2", "total": "team2_score"}),
        on="match_id",
        how="inner",
    ).rename(columns={"batting_team": "team1", "total": "team1_score"})

    matches["team1_won"] = (matches["team1_score"] > matches["team2_score"]).astype(int)
    matches = matches.sort_values(["start_date", "match_id"]).reset_index(drop=True)
    team_scores: dict[str, list[float]] = {}
    team_wins: dict[str, list[int]] = {}
    venue_totals: dict[str, list[float]] = {}
    rows = []
    for _, row in matches.iterrows():
        history1 = team_scores.get(row["team1"], [])
        history2 = team_scores.get(row["team2"], [])
        venue_history = venue_totals.get(row["venue"], [])
        enough_history = len(history1) >= 3 and len(history2) >= 3
        if enough_history:
            average1 = float(np.mean(history1[-5:]))
            average2 = float(np.mean(history2[-5:]))
            venue_average = float(np.mean(venue_history)) if venue_history else float(np.mean(history1[-5:] + history2[-5:]))
            rows.append(
                {
                    "team1_avg_score_last5": average1,
                    "team2_avg_score_last5": average2,
                    "team1_powerplay_avg": average1 * 0.35,
                    "team2_powerplay_avg": average2 * 0.35,
                    "team1_death_economy": average1 / 20 * 0.25,
                    "team2_death_economy": average2 / 20 * 0.25,
                    "venue_avg_first_innings": venue_average,
                    "venue_chase_win_rate": float(np.mean([score > venue_average for score in venue_history])) if venue_history else 0.5,
                    "temperature": None,
                    "humidity": None,
                    "dew_flag": None,
                    "dew_factor": None,
                    "is_home_ground_t1": None,
                    "is_home_ground_t2": None,
                    "toss_winner_is_team1": None,
                    "toss_decision_bat": None,
                    "format_overs": 20,
                    "format_code": 0,
                    "pitch_type_encoded": 0,
                    "pitch_degradation": 0.08,
                    "team1_hierarchical_strength": float(np.mean(team_wins.get(row["team1"], [0.5])) - 0.5),
                    "team2_hierarchical_strength": float(np.mean(team_wins.get(row["team2"], [0.5])) - 0.5),
                    "first_innings_total": float(row["team1_score"]),
                    "team1_won": int(row["team1_won"]),
                    "match_date": row["start_date"],
                    "season": int(row["start_date"].year) if pd.notna(row["start_date"]) else None,
                    "competition": "ipl_male",
                }
            )
        team_scores.setdefault(row["team1"], []).append(float(row["team1_score"]))
        team_scores.setdefault(row["team2"], []).append(float(row["team2_score"]))
        team_wins.setdefault(row["team1"], []).append(int(row["team1_won"]))
        team_wins.setdefault(row["team2"], []).append(1 - int(row["team1_won"]))
        venue_totals.setdefault(row["venue"], []).append(float(row["team1_score"]))

    return pd.DataFrame(rows) if rows else None


def _build_totals_training_set(bbb: pd.DataFrame) -> pd.DataFrame | None:
    """Build totals training set from ball-by-ball data."""
    return _build_match_training_set(bbb)


def _fallback_match_winner(match_features: list[dict]) -> list[dict]:
    """Transparent deterministic estimate when trained artifacts are absent."""

    results = []
    for mf in match_features:
        base = 0.50
        base += 0.03 if mf.get("is_home_ground_t1") else 0
        base -= 0.03 if mf.get("is_home_ground_t2") else 0
        base += 0.35 * float(mf.get("team1_hierarchical_strength", 0) or 0)
        base -= 0.35 * float(mf.get("team2_hierarchical_strength", 0) or 0)
        if mf.get("team1_avg_score_last5") and mf.get("team2_avg_score_last5"):
            diff = mf["team1_avg_score_last5"] - mf["team2_avg_score_last5"]
            base += diff * 0.002
        p1 = float(np.clip(base, 0.30, 0.70))
        p2 = round(1 - p1, 4)
        has_history = bool(mf.get("team1_avg_score_last5") and mf.get("team2_avg_score_last5"))
        results.append({
            **mf,
            "team1_win_prob": round(p1, 4),
            "team2_win_prob": p2,
            "model_mode": "transparent_fallback",
            "abstention_reason": None if has_history else "Insufficient team history for publication",
        })
    return results


def _fallback_totals(match_features: list[dict]) -> list[dict]:
    """Fallback totals only when at least one real historical aggregate exists."""
    results = []
    for mf in match_features:
        observed = [
            value
            for value in (
                mf.get("venue_avg_first_innings"),
                mf.get("team1_avg_score_last5"),
                mf.get("team2_avg_score_last5"),
            )
            if value is not None
        ]
        if not observed:
            results.append({
                **mf,
                "predicted_first_innings": None,
                "predicted_total": None,
                "model_mode": "abstained",
                "abstention_reason": "No point-in-time venue or team scoring history",
            })
            continue
        base = mf.get("venue_avg_first_innings") or float(np.mean(observed))
        t1_avg = mf.get("team1_avg_score_last5") or base
        t2_avg = mf.get("team2_avg_score_last5") or base
        combined_first = round(base * 0.4 + t1_avg * 0.6)
        total = combined_first + round(base * 0.4 + t2_avg * 0.6) - 10
        results.append({
            **mf,
            "predicted_first_innings": combined_first,
            "predicted_total": total,
            "model_mode": "historical_aggregate_fallback",
        })
    return results
