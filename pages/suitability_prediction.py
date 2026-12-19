"""
Module H: Sesame Cultivation Suitability Prediction Page.
"""
from __future__ import annotations

import streamlit as st

from components.metric_cards import render_demo_banner, render_kpi_card, render_page_header
from config import DATA_STATUS, IRRIGATION_TYPES, SESAME_SEASONS, SESAME_VARIETIES
from ml.predict import run_sesame_prediction


def render() -> None:
    render_page_header(
        "Cultivation Suitability Analysis",
        "Evaluate whether your farmland's soil, climate, moisture, and drainage are Suitable, Moderately Suitable, or Not Suitable for sesame.",
    )

    if st.session_state.get("use_demo_mode", True):
        render_demo_banner()

    farm = st.session_state.get("farm_profile", {})
    soil = st.session_state.get("soil_data", {})
    weather = st.session_state.get("weather_data", {})
    moisture = st.session_state.get("moisture_data", {})
    climate = st.session_state.get("climate_data", {})
    farming = st.session_state.get("farming_inputs", {})

    with st.form("suitability_quick_form"):
        c1, c2, c3 = st.columns(3)
        with c1:
            season = st.selectbox("Target Season", SESAME_SEASONS, index=SESAME_SEASONS.index(farming.get("season", "Kharif")))
        with c2:
            irrigation = st.selectbox("Irrigation Regime", IRRIGATION_TYPES, index=IRRIGATION_TYPES.index(farming.get("irrigation_type", "Supplemental")))
        with c3:
            variety = st.selectbox("Sesame Variety", SESAME_VARIETIES, index=0)

        submitted = st.form_submit_button("Run Suitability Assessment", type="primary")

    if submitted or st.session_state.get("last_prediction") is None:
        features = {
            "state": farm.get("state") or "Gujarat",
            "season": season,
            "planned_sowing_month": farming.get("planned_sowing_month", 7),
            "irrigation_type": irrigation,
            "sesame_variety_group": farming.get("sesame_variety_group", "Improved_white_or_brown_seed"),
            "previous_crop": farming.get("previous_crop", "Fallow"),
            **{k: v for k, v in soil.items() if isinstance(v, (int, float, str))},
            **{k: v for k, v in weather.items() if isinstance(v, (int, float))},
            **{k: v for k, v in moisture.items() if isinstance(v, (int, float))},
            **{k: v for k, v in climate.items() if isinstance(v, (int, float))},
            **{k: v for k, v in farming.items() if isinstance(v, (int, float))},
        }
        res = run_sesame_prediction(
            features=features,
            farm_area_ha=float(farm.get("area_ha", 1.0)),
            prediction_stage="Pre-sowing",
        )
        if not res.get("ok"):
            st.error(res.get("error", "Prediction failed."))
            return
        st.session_state["last_prediction"] = res
    else:
        res = st.session_state["last_prediction"]

    badge = DATA_STATUS["DEMO"] if res.get("is_demonstration_model") else DATA_STATUS["MODELLED"]
    k1, k2, k3 = st.columns(3)
    with k1:
        render_kpi_card("Suitability Verdict", res["suitability_class"], "CatBoost Classification", badge)
    with k2:
        conf_txt = f"{res['suitability_confidence_pct']:.1f}%" if res.get("suitability_confidence_pct") is not None else "N/A"
        render_kpi_card("Model Score (Demo)", conf_txt, "Not a real-world guarantee", badge)
    with k3:
        wr = res["weather_risk"]
        render_kpi_card("Weather Risk", wr["level"], f"{len(wr['reasons'])} risk factor(s) evaluated", badge)

    st.warning(res["transparency_notice"])

    col_pos, col_neg = st.columns(2)
    with col_pos:
        st.subheader("Favourable Conditions")
        if res["positive_factors"]:
            for p in res["positive_factors"]:
                st.success(p)
        else:
            st.info("No strong favourable indicators detected from current inputs.")

    with col_neg:
        st.subheader("Limiting Factors & Recommendations")
        if res["suggestions"]:
            for s in res["suggestions"]:
                st.warning(s)
        else:
            st.success("No major soil or drainage limitations flagged.")

        st.subheader("Weather Risk Drivers")
        for r in res["weather_risk"]["reasons"]:
            st.write(f"• {r}")
