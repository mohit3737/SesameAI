"""
Settings, Demo Scenario Loader, and System Diagnostics Page.
"""
from __future__ import annotations

import json
import streamlit as st

from components.metric_cards import render_page_header
from config import DATA_STATUS, MODELS_DIR
from utils.calculations import hectares_to_acres
from utils.demo_data import get_demo_scenarios


def render() -> None:
    render_page_header(
        "Settings & System Diagnostics",
        "Manage farmer preferences, load synthetic demonstration scenarios, and inspect ML model metadata.",
    )

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Application Mode & Language")
        mode_choice = st.radio(
            "Interface Mode",
            options=["farmer", "expert"],
            format_func=lambda m: "🌱 Farmer Mode (Simple, Voice-Guided)" if m == "farmer" else "🔬 Expert Mode (Full Technical Dashboard)",
            index=0 if st.session_state.get("app_mode", "farmer") == "farmer" else 1,
        )
        if mode_choice != st.session_state.get("app_mode", "farmer"):
            st.session_state["app_mode"] = mode_choice
            st.rerun()

        st.subheader("Application Preferences")
        pref_unit = st.selectbox(
            "Preferred Area Unit",
            ["hectares", "acres"],
            index=0 if st.session_state.get("preferred_unit", "hectares") == "hectares" else 1,
        )
        st.session_state["preferred_unit"] = pref_unit

        st.subheader("Load Synthetic Demo Scenario")
        scenarios = get_demo_scenarios()
        chosen_idx = st.selectbox(
            "Choose a Demo Scenario",
            options=range(len(scenarios)),
            format_func=lambda i: scenarios[i]["label"],
        )
        if st.button("Load Selected Demo Scenario", type="primary"):
            sc = scenarios[chosen_idx]
            st.session_state["use_demo_mode"] = True
            st.session_state["farm_profile"] = {
                "farm_name": sc["label"].split("—")[1].strip(),
                "latitude": sc["latitude"],
                "longitude": sc["longitude"],
                "gps_accuracy_m": None,
                "location_source": "Synthetic State-Region Proxy",
                "location_status": DATA_STATUS["DEMO"],
                "state": sc["state"],
                "district": sc["district"],
                "taluka": sc["taluka"],
                "area_ha": sc["land_area_ha"],
                "area_acres": hectares_to_acres(sc["land_area_ha"]),
                "area_sqm": sc["land_area_ha"] * 10_000.0,
                "boundary_geojson": None,
            }
            st.session_state["soil_data"] = {**sc["soil"], "status": DATA_STATUS["DEMO"], "source": sc["provenance_note"], "retrieved_at": "Synthetic Scenario"}
            st.session_state["weather_data"] = {**sc["weather"], "status": DATA_STATUS["DEMO"], "source": sc["provenance_note"], "retrieved_at": "Synthetic Scenario"}
            st.session_state["moisture_data"] = {**sc["moisture"], "status": DATA_STATUS["DEMO"], "source": sc["provenance_note"]}
            st.session_state["climate_data"] = {**sc["climate"], "status": DATA_STATUS["DEMO"], "source": sc["provenance_note"], "retrieved_at": "Synthetic Scenario"}
            st.session_state["farming_inputs"] = {**sc["farming"], "season": sc["season"]}
            st.session_state["last_prediction"] = None
            st.success("Synthetic demo scenario loaded.")
            st.rerun()

    with c2:
        st.subheader("ML Model Metadata")
        meta_path = MODELS_DIR / "model_metadata.json"
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            st.json(
                {
                    "model_version": meta.get("model_version"),
                    "trained_at": meta.get("trained_at"),
                    "dataset_name": meta.get("dataset_name"),
                    "rows_used": meta.get("rows_used"),
                    "selected_yield_model": meta.get("selected_yield_model"),
                    "yield_test_metrics": meta.get("yield_test_metrics"),
                    "suitability_model": meta.get("suitability_model"),
                    "suitability_test_metrics": meta.get("suitability_test_metrics"),
                    "is_synthetic_training": meta.get("is_synthetic_training"),
                }
            )
        else:
            st.warning("Model metadata not found. Run `python -m ml.train_models` to train models.")
