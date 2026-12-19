"""
Module A: Professional Dashboard Overview for SesameAI.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from components.charts import (
    chart_moisture_depth,
    chart_soil_nutrients,
    chart_weather_trends,
)
from components.metric_cards import render_demo_banner, render_kpi_card, render_page_header
from config import DATA_STATUS
from services.database_service import get_recent_predictions
from utils.calculations import classify_moisture_status
from utils.helpers import format_value


def render() -> None:
    render_page_header(
        "SesameAI Precision Dashboard",
        "Location-based sesame (Sesamum indicum) suitability, yield, and total production intelligence.",
        badge_text="Sesamum indicum",
    )

    use_demo = st.session_state.get("use_demo_mode", True)
    if use_demo:
        render_demo_banner()

    farm = st.session_state.get("farm_profile", {})
    soil = st.session_state.get("soil_data", {})
    weather = st.session_state.get("weather_data", {})
    moisture = st.session_state.get("moisture_data", {})
    last_pred = st.session_state.get("last_prediction")

    data_status = DATA_STATUS["DEMO"] if use_demo else DATA_STATUS["LIVE_API"]
    soil_status = soil.get("status", DATA_STATUS["DEMO"] if use_demo else DATA_STATUS["UNAVAILABLE"])
    moisture_status = moisture.get("status", DATA_STATUS["DEMO"] if use_demo else DATA_STATUS["UNAVAILABLE"])

    # Row 1: Farm, Soil, Weather, Moisture KPIs
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        loc_str = f"{farm.get('district', '—')}, {farm.get('state', '—')}"
        area_val = farm.get("area_ha")
        render_kpi_card(
            "Selected Farm Area",
            format_value(area_val, "ha", 2),
            subtext=f"{loc_str} ({farm.get('area_acres', 0):.2f} ac)" if area_val else loc_str,
            status=farm.get("location_status", data_status),
        )
    with c2:
        ph_val = soil.get("soil_ph")
        tex = str(soil.get("soil_texture_class", "Unavailable")).replace("_", " ")
        render_kpi_card(
            "Soil Health Summary",
            f"pH {ph_val:.2f}" if ph_val is not None else "Unavailable",
            subtext=f"Texture: {tex}",
            status=soil_status,
        )
    with c3:
        temp_val = weather.get("current_temperature_c")
        rain_7d = weather.get("forecast_next_7d_rainfall_mm")
        render_kpi_card(
            "Current Weather",
            f"{temp_val:.1f} °C" if temp_val is not None else "Unavailable",
            subtext=f"7-day fcst rain: {format_value(rain_7d, 'mm', 1)}",
            status=weather.get("status", data_status),
        )
    with c4:
        m_vals = [
            moisture.get("soil_moisture_0_10cm_pct_vwc"),
            moisture.get("soil_moisture_10_30cm_pct_vwc"),
            moisture.get("soil_moisture_30_60cm_pct_vwc"),
            moisture.get("soil_moisture_60_100cm_pct_vwc"),
        ]
        valid_m = [float(v) for v in m_vals if v is not None]
        mean_m = round(sum(valid_m) / len(valid_m), 1) if valid_m else None
        m_cls, _ = classify_moisture_status(mean_m)
        render_kpi_card(
            "Root-Zone Moisture",
            f"{mean_m:.1f}% VWC" if mean_m is not None else "Unavailable",
            subtext=f"Status: {m_cls}",
            status=moisture_status,
        )

    st.markdown("<div style='height:0.75rem'></div>", unsafe_allow_html=True)

    # Row 2: Suitability, Predicted Yield, Expected Production, Weather Risk
    p1, p2, p3, p4 = st.columns(4)
    if last_pred and last_pred.get("ok"):
        pred_badge = DATA_STATUS["DEMO"] if last_pred.get("is_demonstration_model") else DATA_STATUS["MODELLED"]
        with p1:
            render_kpi_card(
                "Cultivation Suitability",
                last_pred["suitability_class"],
                subtext=f"Stage: {last_pred['prediction_stage']}",
                status=pred_badge,
            )
        with p2:
            render_kpi_card(
                "Predicted Sesame Yield",
                f"{last_pred['predicted_yield_kg_ha']:,.0f} kg/ha",
                subtext=f"Range: {last_pred['yield_lower_kg_ha']:,.0f}–{last_pred['yield_upper_kg_ha']:,.0f} kg/ha",
                status=pred_badge,
            )
        with p3:
            render_kpi_card(
                "Estimated Production",
                f"{last_pred['production_kg']:,.0f} kg",
                subtext=f"{last_pred['production_quintals']:,.1f} qtl · {last_pred['production_tonnes']:,.2f} t",
                status=pred_badge,
            )
        with p4:
            wr = last_pred["weather_risk"]
            render_kpi_card(
                "Weather Risk Indicator",
                wr["level"],
                subtext=wr["reasons"][0][:58] + "..." if wr["reasons"] else "",
                status=pred_badge,
            )
    else:
        with p1:
            render_kpi_card("Cultivation Suitability", "Not Run Yet", "Go to Suitability or Yield page", DATA_STATUS["UNAVAILABLE"])
        with p2:
            render_kpi_card("Predicted Sesame Yield", "Not Run Yet", "Run prediction to estimate kg/ha", DATA_STATUS["UNAVAILABLE"])
        with p3:
            render_kpi_card("Estimated Production", "Not Run Yet", "Calculated as Yield × Farm Area", DATA_STATUS["UNAVAILABLE"])
        with p4:
            render_kpi_card("Weather Risk Indicator", "Not Run Yet", "Evaluates heat, drought & flood risk", DATA_STATUS["UNAVAILABLE"])

    st.markdown("<div style='height:1rem'></div>", unsafe_allow_html=True)

    # Charts Row
    ch1, ch2 = st.columns([3, 2])
    with ch1:
        daily_series = st.session_state.get("weather_daily_series", [])
        if daily_series:
            st.plotly_chart(chart_weather_trends(daily_series), use_container_width=True)
        else:
            st.info("Weather time-series will appear once Live Weather is fetched on the Farm Location or Weather Intelligence page.")
    with ch2:
        st.plotly_chart(chart_moisture_depth(moisture), use_container_width=True)

    # Soil Nutrient chart + Recent Predictions
    col_a, col_b = st.columns([1, 1])
    with col_a:
        st.plotly_chart(chart_soil_nutrients(soil), use_container_width=True)
    with col_b:
        st.subheader("Recent Prediction History")
        history = get_recent_predictions(limit=8)
        if history:
            hist_df = pd.DataFrame(history)[
                ["created_at", "farm_name", "district", "suitability_class", "predicted_yield_kg_ha", "predicted_production_kg", "weather_risk_level"]
            ]
            hist_df.columns = ["Timestamp", "Farm", "District", "Suitability", "Yield (kg/ha)", "Prod (kg)", "Risk"]
            st.dataframe(hist_df, use_container_width=True, hide_index=True)
        else:
            st.info("No saved predictions yet. Run a prediction on the Yield & Production page to log it here.")
