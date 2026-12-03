"""Operational model-health and coverage dashboard."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from utils.cache import load_cache_data_only


def render() -> None:
    st.title("Model Health & Coverage")
    health = load_cache_data_only("model_health") or {}
    coverage = load_cache_data_only("data_coverage") or {}
    status = health.get("status", "NOT RUN")
    st.metric("Health", status)
    if health.get("flags"):
        st.warning(" · ".join(health["flags"]))
    a, b, c, d = st.columns(4)
    a.metric("Forecast ledger", health.get("ledger_rows", 0))
    b.metric("Settled winners", health.get("settled_winners", 0))
    brier = health.get("probability_metrics", {}).get("brier")
    c.metric("Brier", f"{brier:.3f}" if brier is not None else "N/A")
    clv = health.get("mean_clv")
    d.metric("Mean CLV", f"{clv:.2%}" if clv is not None else "N/A")
    st.subheader("Competition coverage")
    competitions = coverage.get("competitions", {})
    rows = []
    for slug, item in competitions.items():
        rows.append({"Competition": slug, **item})
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    else:
        st.info("No competition coverage artifact is cached.")
    st.subheader("Feed accountability")
    st.json({key: coverage.get(key) for key in ("fixtures", "odds_events", "predictions_logged", "abstention_supported")})
