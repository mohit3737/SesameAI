"""
Module D: Weather Intelligence Page (Open-Meteo Live & 14-Day Forecast).
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from components.charts import chart_humidity_and_eto, chart_weather_trends
from components.metric_cards import render_demo_banner, render_kpi_card, render_page_header
from config import DATA_STATUS, SESAME_AGRONOMY
from services.weather_service import fetch_open_meteo_weather
from utils.helpers import format_value


def render() -> None:
    render_page_header(
        "Weather Intelligence",
        "Real-time Open-Meteo weather, 7-day & 14-day forecasts, evapotranspiration (ET₀), and VPD.",
    )

    if st.session_state.get("use_demo_mode", True):
        render_demo_banner()

    farm = st.session_state.get("farm_profile", {})
    weather = st.session_state.get("weather_data", {})
    daily = st.session_state.get("weather_daily_series", [])

    c_info, c_btn = st.columns([3, 1])
    with c_info:
        st.caption(
            f"Source: **{weather.get('source', 'Demo Weather')}** | "
            f"Status: **{weather.get('status', DATA_STATUS['DEMO'])}** | "
            f"Updated: **{weather.get('retrieved_at', '—')}**"
        )
    with c_btn:
        if st.button("🌦️ Fetch Live Open-Meteo", use_container_width=True):
            res = fetch_open_meteo_weather(farm.get("latitude", 22.05), farm.get("longitude", 70.80))
            if res.get("ok"):
                st.session_state["use_demo_mode"] = False
                st.session_state["weather_data"] = {
                    **res["current"],
                    "status": res["status"],
                    "source": res["source"],
                    "retrieved_at": res["retrieved_at"],
                }
                st.session_state["weather_daily_series"] = res["daily_series"]
                st.session_state["moisture_data"] = res["modelled_moisture"]
                st.success("Live weather & 14-day forecast updated.")
                st.rerun()
            else:
                st.error(res.get("error", "Weather API failed."))

    status = weather.get("status", DATA_STATUS["DEMO"])
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card("Temperature", format_value(weather.get("current_temperature_c"), "°C", 1),
                        f"Min {weather.get('current_min_temperature_c', '—')} / Max {weather.get('current_max_temperature_c', '—')} °C", status)
    with k2:
        render_kpi_card("Humidity", format_value(weather.get("current_relative_humidity_pct"), "%", 0),
                        f"VPD: {format_value(weather.get('current_vapour_pressure_deficit_kpa'), 'kPa', 2)}", status)
    with k3:
        render_kpi_card("7-Day Fcst Rain", format_value(weather.get("forecast_next_7d_rainfall_mm"), "mm", 1),
                        f"14-day: {format_value(weather.get('forecast_next_14d_rainfall_mm'), 'mm', 1)}", status)
    with k4:
        render_kpi_card("Wind & Solar", format_value(weather.get("current_wind_speed_m_s"), "m/s", 1),
                        f"Solar: {format_value(weather.get('current_solar_radiation_mj_m2_day'), 'MJ/m²/d', 1)}", status)
    with k5:
        render_kpi_card("Reference ET₀", format_value(weather.get("reference_evapotranspiration_mm_day"), "mm/d", 2),
                        "FAO Penman-Monteith", status)

    # Weather warnings
    tmax = weather.get("forecast_next_7d_max_temperature_c") or weather.get("current_max_temperature_c")
    rain7 = weather.get("forecast_next_7d_rainfall_mm")
    if tmax is not None and float(tmax) >= SESAME_AGRONOMY["critical_heat_temp_c"]:
        st.warning(f"🔥 Heat Alert: Forecast max temperature ({tmax:.1f} °C) exceeds sesame's 40 °C stress threshold.")
    if rain7 is not None and float(rain7) >= 85.0:
        st.warning(f"🌧️ Waterlogging Alert: High 7-day rainfall ({rain7:.1f} mm) expected. Ensure field drainage channels are clear.")

    if daily:
        st.plotly_chart(chart_weather_trends(daily), use_container_width=True)
        st.plotly_chart(chart_humidity_and_eto(daily), use_container_width=True)

        with st.expander("📅 14-Day Daily Weather Table (Observed vs Forecast)"):
            df = pd.DataFrame(daily)
            st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Click 'Fetch Live Open-Meteo' above to load the 7-day observed + 14-day forecast time series.")
