"""
Modules G, I, J, K: Farmer Inputs, Yield Prediction, Total Production Calculator,
and Model Comparison / Evaluation Metrics.
"""
from __future__ import annotations

import json
import pandas as pd
import streamlit as st

from components.charts import chart_feature_importance
from components.metric_cards import render_demo_banner, render_kpi_card, render_page_header
from config import (
    DATA_STATUS,
    IRRIGATION_TYPES,
    MODELS_DIR,
    PREVIOUS_CROPS,
    SESAME_SEASONS,
    SESAME_VARIETIES,
)
from ml.predict import run_sesame_prediction
from services.database_service import save_prediction_record
from utils.calculations import infer_sesame_season
from utils.validators import validate_farming_inputs


def render() -> None:
    render_page_header(
        "Sesame Yield & Production Prediction",
        "Enter farming practices, choose prediction stage (Pre-sowing vs During-season), and estimate yield (kg/ha) & total farm production.",
    )

    if st.session_state.get("use_demo_mode", True):
        render_demo_banner()

    farm = st.session_state.get("farm_profile", {})
    soil = st.session_state.get("soil_data", {})
    weather = st.session_state.get("weather_data", {})
    moisture = st.session_state.get("moisture_data", {})
    climate = st.session_state.get("climate_data", {})
    farming = st.session_state.get("farming_inputs", {})

    with st.form("yield_prediction_form"):
        st.subheader("Step 1–4: Farming Practices & Prediction Stage")
        c1, c2, c3 = st.columns(3)
        with c1:
            prediction_stage = st.radio(
                "Prediction Stage",
                ["Pre-sowing", "During-season"],
                horizontal=True,
                help="Pre-sowing uses soil, historical climate & short-range forecast. During-season incorporates live field moisture & updated weather.",
            )
            area_ha = st.number_input(
                "Farm Area (hectares)",
                min_value=0.05,
                max_value=5000.0,
                value=float(farm.get("area_ha", 2.0)),
                step=0.1,
            )
            variety = st.selectbox("Sesame Variety", SESAME_VARIETIES, index=0)
        with c2:
            sowing_month = st.slider("Planned Sowing Month", 1, 12, int(farming.get("planned_sowing_month", 7)))
            inferred_season = infer_sesame_season(sowing_month)
            season = st.selectbox("Season", SESAME_SEASONS, index=SESAME_SEASONS.index(inferred_season))
            irrigation_type = st.selectbox("Irrigation Method", IRRIGATION_TYPES, index=IRRIGATION_TYPES.index(farming.get("irrigation_type", "Supplemental")))
            irrigation_events = st.number_input("Planned Irrigation Events", 0, 15, int(farming.get("irrigation_events_planned", 2)))
        with c3:
            seed_rate = st.number_input("Seed Rate (kg/ha)", 1.0, 20.0, float(farming.get("seed_rate_kg_ha", 4.5)), step=0.5)
            n_app = st.number_input("Nitrogen Applied (kg/ha)", 0.0, 250.0, float(farming.get("nitrogen_applied_kg_ha", 50.0)), step=5.0)
            p_app = st.number_input("Phosphorus Applied (kg/ha)", 0.0, 150.0, float(farming.get("phosphorus_applied_kg_ha", 25.0)), step=5.0)
            k_app = st.number_input("Potassium Applied (kg/ha)", 0.0, 150.0, float(farming.get("potassium_applied_kg_ha", 20.0)), step=5.0)
            prev_crop = st.selectbox("Previous Crop", PREVIOUS_CROPS, index=0)

        submitted = st.form_submit_button("🌾 Generate Sesame Yield & Production Prediction", type="primary", use_container_width=True)

    if submitted:
        ok_inputs, errors = validate_farming_inputs(area_ha, seed_rate, n_app, p_app, k_app)
        if not ok_inputs:
            for err in errors:
                st.error(err)
            return

        st.session_state["farm_profile"]["area_ha"] = area_ha
        st.session_state["farming_inputs"].update(
            {
                "season": season,
                "planned_sowing_month": sowing_month,
                "sesame_variety": variety,
                "irrigation_type": irrigation_type,
                "irrigation_events_planned": irrigation_events,
                "seed_rate_kg_ha": seed_rate,
                "nitrogen_applied_kg_ha": n_app,
                "phosphorus_applied_kg_ha": p_app,
                "potassium_applied_kg_ha": k_app,
                "previous_crop": prev_crop,
            }
        )

        features = {
            "state": farm.get("state") or "Gujarat",
            "season": season,
            "planned_sowing_month": sowing_month,
            "irrigation_type": irrigation_type,
            "irrigation_events_planned": irrigation_events,
            "sesame_variety_group": farming.get("sesame_variety_group", "Improved_white_or_brown_seed"),
            "seed_rate_kg_ha": seed_rate,
            "nitrogen_applied_kg_ha": n_app,
            "phosphorus_applied_kg_ha": p_app,
            "potassium_applied_kg_ha": k_app,
            "previous_crop": prev_crop,
            "crop_duration_days": farming.get("crop_duration_days", 90),
            **{k: v for k, v in soil.items() if isinstance(v, (int, float, str))},
            **{k: v for k, v in weather.items() if isinstance(v, (int, float))},
            **{k: v for k, v in moisture.items() if isinstance(v, (int, float))},
            **{k: v for k, v in climate.items() if isinstance(v, (int, float))},
        }

        res = run_sesame_prediction(features=features, farm_area_ha=area_ha, prediction_stage=prediction_stage)
        if not res.get("ok"):
            st.error(res.get("error", "Prediction failed."))
            return

        st.session_state["last_prediction"] = res
        save_prediction_record(
            {
                "farm_id": farm.get("farm_id"),
                "farm_name": farm.get("farm_name", "Unnamed Farm"),
                "latitude": farm.get("latitude"),
                "longitude": farm.get("longitude"),
                "state": farm.get("state", ""),
                "district": farm.get("district", ""),
                "area_ha": area_ha,
                "prediction_stage": prediction_stage,
                "season": season,
                "sesame_variety": variety,
                "suitability_class": res["suitability_class"],
                "suitability_confidence": res.get("suitability_confidence_pct"),
                "predicted_yield_kg_ha": res["predicted_yield_kg_ha"],
                "yield_lower_kg_ha": res["yield_lower_kg_ha"],
                "yield_upper_kg_ha": res["yield_upper_kg_ha"],
                "predicted_production_kg": res["production_kg"],
                "weather_risk_level": res["weather_risk"]["level"],
                "model_version": res["model_version"],
                "is_demo_data": st.session_state.get("use_demo_mode", True),
            }
        )
        st.success("Prediction generated and saved to Prediction History.")

    res = st.session_state.get("last_prediction")
    if res and res.get("ok"):
        st.markdown("---")
        st.subheader("Prediction Results")
        badge = DATA_STATUS["DEMO"]
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            render_kpi_card("Predicted Yield", f"{res['predicted_yield_kg_ha']:,.1f} kg/ha",
                            f"Interval: {res['yield_lower_kg_ha']:,.0f}–{res['yield_upper_kg_ha']:,.0f} kg/ha", badge)
        with k2:
            render_kpi_card("Total Production (kg)", f"{res['production_kg']:,.1f} kg",
                            f"Area: {res['farm_area_ha']:.2f} ha", badge)
        with k3:
            render_kpi_card("Quintals / Tonnes", f"{res['production_quintals']:,.2f} qtl",
                            f"{res['production_tonnes']:,.3f} metric tonnes", badge)
        with k4:
            render_kpi_card("Suitability & Risk", res["suitability_class"],
                            f"Weather Risk: {res['weather_risk']['level']}", badge)

        st.info(f"**Model Transparency:** {res['transparency_notice']}")

        c_feat, c_eval = st.columns([3, 2])
        with c_feat:
            st.plotly_chart(chart_feature_importance(res.get("top_features", [])), use_container_width=True)
        with c_eval:
            st.subheader("Model Validation & Comparison")
            meta_path = MODELS_DIR / "model_metadata.json"
            if meta_path.exists():
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                comp_rows = [
                    {"Model": m, "Val MAE": v["mae"], "Val RMSE": v["rmse"], "Val R²": v["r2"]}
                    for m, v in meta.get("yield_validation_comparison", {}).items()
                ]
                st.dataframe(pd.DataFrame(comp_rows), use_container_width=True, hide_index=True)
                st.caption(
                    f"Selected: **{meta.get('selected_yield_model')}** | "
                    f"Held-out Test (2022–2025) RMSE: **{meta.get('yield_test_metrics', {}).get('rmse')} kg/ha**, "
                    f"R²: **{meta.get('yield_test_metrics', {}).get('r2')}**"
                )
