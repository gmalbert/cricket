"""Release-gated betting market status."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from pipeline.market_policy import policy_manifest
from utils.browser_time import format_eastern_timestamp
from utils.cache import get_cache_metadata, load_cache_data_only


def render() -> None:
    st.title("Market Release Gates")
    st.caption("Research forecasts are separated from betting recommendations.")
    st.error("Match-winner betting is disabled after two negative forward seasons. No Kelly staking is published.")
    st.info("Totals and in-play outputs are research-only with flat paper stakes; player props are unavailable until XI and price coverage are confirmed.")

    cached_policy = load_cache_data_only("market_policy") or policy_manifest()
    rows = [
        {
            "Market": name.replace("_", " ").title(),
            "Status": item.get("status", "unavailable").replace("_", " ").title(),
            "Staking": item.get("staking", "none").replace("_", " ").title(),
            "Reason": item.get("reason", ""),
        }
        for name, item in cached_policy.items()
    ]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    health = load_cache_data_only("model_health") or {}
    gates = health.get("release_gates", {})
    if gates:
        st.subheader("Validation evidence")
        gate_rows = []
        for market, gate in gates.items():
            gate_rows.append(
                {
                    "Market": market.replace("_", " ").title(),
                    "Passed": bool(gate.get("passed")),
                    "Settled": gate.get("n_settled", 0),
                    "Forward seasons": len(gate.get("forward_seasons", [])),
                    "Mean CLV": gate.get("mean_clv"),
                    "Blocking reasons": "; ".join(gate.get("reasons", [])),
                }
            )
        st.dataframe(pd.DataFrame(gate_rows), hide_index=True, width="stretch")
    metadata = get_cache_metadata("market_policy")
    if metadata:
        st.caption(f"Policy artifact updated {format_eastern_timestamp(metadata.get('generated_at'))}.")
