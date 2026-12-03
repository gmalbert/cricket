"""Evidence-only model performance dashboard.

This page deliberately has no simulated fallback: performance and ROI are
shown only when they come from the reconciled point-in-time ledger.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from pipeline.model_health import evaluate_health
from utils.cache import is_cache_stale, load_cache_data_only


def _metric(value, *, percent: bool = False) -> str:
    if value is None:
        return "N/A"
    return f"{float(value):.2%}" if percent else f"{float(value):.4f}"


def render() -> None:
    st.title("Model Performance & Backtesting")
    st.error(
        "Match-winner publishing is disabled. Totals and in-play remain "
        "research-only; props and futures are unavailable."
    )
    st.caption(
        "This dashboard uses only timestamped production forecasts and reconciled "
        "outcomes. Missing prices or settlements remain missing—no -110 proxy, "
        "synthetic ROI, or simulated confusion matrix is substituted."
    )

    ledger = load_cache_data_only("prediction_log") or []
    matches = load_cache_data_only("todays_matches") or []
    health = load_cache_data_only("model_health") or evaluate_health(
        matches,
        ledger,
        stale=is_cache_stale("todays_matches", max_age_hours=24),
    )
    metrics = health.get("probability_metrics", {})

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Ledger rows", health.get("ledger_rows", len(ledger)))
    c2.metric("Settled winners", health.get("settled_winners", 0))
    c3.metric("Brier score", _metric(metrics.get("brier")))
    c4.metric("Log loss", _metric(metrics.get("log_loss")))
    c5.metric("Mean CLV", _metric(health.get("mean_clv"), percent=True))

    if not ledger:
        st.info("No point-in-time forecasts have been logged yet. Run the nightly pipeline.")
    elif not health.get("settled_winners"):
        st.info("Forecasts are logged, but there are not yet reconciled winner outcomes.")

    st.subheader("Release gates")
    gate_rows = []
    for market, gate in health.get("release_gates", {}).items():
        gate_rows.append(
            {
                "Market": market.replace("_", " ").title(),
                "Passed": bool(gate.get("passed")),
                "Settled": gate.get("n_settled", 0),
                "Forward seasons": len(gate.get("forward_seasons", [])),
                "Mean CLV": gate.get("mean_clv"),
                "ROI / unit": gate.get("roi"),
                "Reasons": "; ".join(gate.get("reasons", [])),
            }
        )
    if gate_rows:
        st.dataframe(pd.DataFrame(gate_rows), hide_index=True, width="stretch")

    bins = metrics.get("calibration", {}).get("bins", [])
    st.subheader("Observed calibration")
    if bins:
        chart = pd.DataFrame(bins).rename(
            columns={"forecast": "Forecast probability", "observed": "Observed frequency", "n": "Samples"}
        )
        st.line_chart(chart, x="Forecast probability", y="Observed frequency")
        st.dataframe(chart, hide_index=True, width="stretch")
    else:
        st.info("Calibration appears only after real outcomes have been reconciled.")

    st.subheader("Point-in-time ledger")
    if ledger:
        fields = [
            "forecast_at",
            "match_id",
            "market",
            "market_status",
            "forecast_horizon",
            "probability",
            "captured_price",
            "odds_timestamp",
            "settled",
            "profit",
            "clv",
        ]
        frame = pd.DataFrame(ledger)
        visible = [field for field in fields if field in frame.columns]
        st.dataframe(frame[visible].tail(250), hide_index=True, width="stretch")
