"""
Module F: Historical Climate Analysis Page (NASA POWER).
Clearly separates historical observed/reanalysis climate normals from short-range forecasts.
"""
from __future__ import annotations

import plotly.express as px
import pandas as pd
import streamlit as st

from components.charts import chart_monthly_climate
from components.metric_cards import render_demo_banner, render_kpi_card, render_page_header
from config import COLORS, DATA_STATUS, SESAME_SEASONS
from services.climate_service import fetch_nasa_power_climate
from utils.helpers import format_value


def render() -> None:
    render_page_header(
        "Historical Climate Analysis",
        "Multi-year NASA POWER seasonal normals, dry-spell frequency, heat stress, and crop-stage rainfall.",
    )

    if st.session_state.get("use_demo_mode", True):
        render_demo_banner()

    farm = st.session_state.get("farm_profile", {})
    climate = st.session_state.get("climate_data", {})
    monthly = st.session_state.get("climate_monthly", [])
    status = climate.get("status", DATA_STATUS["DEMO"])

    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        st.caption(
            f"Source: **{climate.get('source', 'Demo Climate Normal')}** | "
            f"Status: **{status}** | Retrieved: **{climate.get('retrieved_at', '—')}**"
        )
    with c2:
        season = st.selectbox("Sesame Season", SESAME_SEASONS, index=0)
    with c3:
        if st.button("🌍 Fetch NASA POWER", use_container_width=True):
            with st.spinner("Querying NASA POWER historical archive..."):
                res = fetch_nasa_power_climate(
                    farm.get("latitude", 22.05),
                    farm.get("longitude", 70.80),
                    season=season,
                )
            if res.get("ok"):
                st.session_state["use_demo_mode"] = False
                st.session_state["climate_data"] = {
                    **res["summary"],
                    "status": res["status"],
                    "source": res["source"],
                    "retrieved_at": res["retrieved_at"],
                }
                st.session_state["climate_monthly"] = res["monthly_normals"]
                st.success(f"Historical climate loaded for {season} season.")
                st.rerun()
            else:
                st.error(res.get("error", "NASA POWER unavailable."))

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Seasonal Rain Normal", format_value(climate.get("historical_season_rainfall_normal_mm"), "mm", 1),
                        "Preferred: 350 – 650 mm", status)
    with k2:
        render_kpi_card("Seasonal Mean Temp", format_value(climate.get("historical_season_mean_temperature_c"), "°C", 1),
                        f"Max avg: {format_value(climate.get('historical_season_max_temperature_c'), '°C', 1)}", status)
    with k3:
        render_kpi_card("Dry Spell Days", format_value(climate.get("historical_dry_spell_days_normal"), "days", 0),
                        "Typical seasonal dry spells", status)
    with k4:
        render_kpi_card("Heat / Heavy Rain", f"{climate.get('historical_heat_stress_days', '—')} / {climate.get('historical_heavy_rain_days', '—')} d",
                        "Days >=40°C / >=35mm", status)

    st.markdown("<div style='height:0.75rem'></div>", unsafe_allow_html=True)

    col_a, col_b = st.columns([3, 2])
    with col_a:
        if monthly:
            st.plotly_chart(chart_monthly_climate(monthly), use_container_width=True)
        else:
            st.info("Click 'Fetch NASA POWER' above to view the 12-month historical climate normal curve.")
    with col_b:
        stage_df = pd.DataFrame(
            [
                {"Crop Stage": "Vegetative", "Rainfall Normal (mm)": climate.get("historical_vegetative_rainfall_normal_mm", 0)},
                {"Crop Stage": "Flowering", "Rainfall Normal (mm)": climate.get("historical_flowering_rainfall_normal_mm", 0)},
                {"Crop Stage": "Capsule Dev.", "Rainfall Normal (mm)": climate.get("historical_capsule_rainfall_normal_mm", 0)},
                {"Crop Stage": "Maturity", "Rainfall Normal (mm)": climate.get("historical_maturity_rainfall_normal_mm", 0)},
            ]
        )
        fig = px.bar(
            stage_df,
            x="Crop Stage",
            y="Rainfall Normal (mm)",
            color_discrete_sequence=[COLORS["primary"]],
            title="Expected Seasonal Rainfall by Sesame Growth Stage",
        )
        fig.update_layout(height=330, margin=dict(l=20, r=20, t=45, b=25), paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, use_container_width=True)
