"""
SesameAI — Main Streamlit Application Entrypoint.
Run with: streamlit run app.py
"""
from __future__ import annotations

import logging
import streamlit as st

from components.sidebar import render_sidebar
from components.styles import inject_custom_css
from config import DATA_STATUS
from pages import (
    admin_portal,
    auth_page,
    climate_analysis,
    dashboard,
    farm_location,
    farmer_mode,
    farmer_portal,
    farmer_wizard,
    moisture_monitoring,
    reports,
    settings,
    soil_intelligence,
    suitability_prediction,
    weather_intelligence,
    yield_prediction,
)
from services.auth_service import is_session_valid
from services.database_service import ensure_db_initialized
from utils.calculations import hectares_to_acres
from utils.demo_data import get_demo_scenarios

logging.basicConfig(level=logging.INFO)

st.set_page_config(
    page_title="SesameAI — Smart Sesame Farming Platform",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _init_session_state() -> None:
    """Initialize session state with a clearly labelled demo scenario on first load."""
    if "initialized" in st.session_state:
        return

    ensure_db_initialized()
    sc = get_demo_scenarios()[0]

    st.session_state["initialized"] = True
    st.session_state["app_mode"] = "farmer"
    st.session_state["farmer_step"] = 0
    st.session_state["active_page"] = "Dashboard"
    st.session_state["wizard_step"] = 0
    st.session_state["lang"] = "gu"
    st.session_state["use_demo_mode"] = True
    st.session_state["preferred_unit"] = "hectares"
    st.session_state["farm_profile"] = {
        "farm_name": "Rajkot Demo Sesame Plot",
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
    st.session_state["soil_data"] = {
        **sc["soil"],
        "status": DATA_STATUS["DEMO"],
        "source": sc["provenance_note"],
        "retrieved_at": "Synthetic Scenario",
    }
    st.session_state["weather_data"] = {
        **sc["weather"],
        "status": DATA_STATUS["DEMO"],
        "source": sc["provenance_note"],
        "retrieved_at": "Synthetic Scenario",
    }
    st.session_state["weather_daily_series"] = []
    st.session_state["moisture_data"] = {
        **sc["moisture"],
        "status": DATA_STATUS["DEMO"],
        "source": sc["provenance_note"],
    }
    st.session_state["climate_data"] = {
        **sc["climate"],
        "status": DATA_STATUS["DEMO"],
        "source": sc["provenance_note"],
        "retrieved_at": "Synthetic Scenario",
    }
    st.session_state["climate_monthly"] = []
    st.session_state["farming_inputs"] = {**sc["farming"], "season": sc["season"]}
    st.session_state["last_prediction"] = None


PAGE_ROUTER = {
    "Guided Wizard": farmer_wizard.render,
    "Dashboard": dashboard.render,
    "Farm Location": farm_location.render,
    "Soil Intelligence": soil_intelligence.render,
    "Weather Intelligence": weather_intelligence.render,
    "Moisture Monitoring": moisture_monitoring.render,
    "Climate Analysis": climate_analysis.render,
    "Suitability Prediction": suitability_prediction.render,
    "Yield Prediction": yield_prediction.render,
    "Reports": reports.render,
    "Settings": settings.render,
}


def main() -> None:
    inject_custom_css()
    _init_session_state()

    auth_user = st.session_state.get("auth_user")
    login_epoch = st.session_state.get("login_epoch")
    valid_session, reason = is_session_valid(auth_user, login_epoch)

    if not valid_session:
        if auth_user is not None:
            for k in ["auth_user", "login_epoch", "app_mode", "farmer_prediction", "last_prediction"]:
                st.session_state.pop(k, None)
            st.warning(reason)
        auth_page.render()
        return

    # Strictly enforce portal by verified database role
    if auth_user["role"] == "admin":
        admin_portal.render()
    else:
        farmer_portal.render()


if __name__ == "__main__":
    main()
