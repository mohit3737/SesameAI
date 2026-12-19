"""
Weather & Modelled Soil Moisture Service using Open-Meteo Forecast API.
Provides live current weather, 7/14-day forecasts, ET0, VPD, and modelled
soil moisture/temperature at multiple depths.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List
import requests
import streamlit as st

from config import API_TIMEOUT_SECONDS, DATA_STATUS, OPEN_METEO_BASE_URL
from utils.calculations import calculate_vpd_kpa
from utils.helpers import utc_now_iso
from utils.validators import validate_coordinates

logger = logging.getLogger(__name__)


@st.cache_data(ttl=900, show_spinner=False)
def fetch_open_meteo_weather(lat: float, lon: float) -> Dict[str, Any]:
    """
    Fetch current weather, 14-day daily forecast, and modelled hourly soil moisture
    from Open-Meteo for the given coordinates.
    """
    valid, msg = validate_coordinates(lat, lon)
    if not valid:
        return {"ok": False, "error": msg, "status": DATA_STATUS["UNAVAILABLE"]}

    params = {
        "latitude": round(float(lat), 5),
        "longitude": round(float(lon), 5),
        "current": ",".join([
            "temperature_2m",
            "relative_humidity_2m",
            "precipitation",
            "wind_speed_10m",
            "shortwave_radiation",
        ]),
        "daily": ",".join([
            "temperature_2m_max",
            "temperature_2m_min",
            "temperature_2m_mean",
            "precipitation_sum",
            "precipitation_probability_max",
            "relative_humidity_2m_mean",
            "et0_fao_evapotranspiration",
            "shortwave_radiation_sum",
            "wind_speed_10m_max",
        ]),
        "hourly": ",".join([
            "soil_temperature_0cm",
            "soil_temperature_6cm",
            "soil_temperature_18cm",
            "soil_moisture_0_to_1cm",
            "soil_moisture_1_to_3cm",
            "soil_moisture_3_to_9cm",
            "soil_moisture_9_to_27cm",
            "soil_moisture_27_to_81cm",
        ]),
        "past_days": 7,
        "forecast_days": 14,
        "timezone": "auto",
    }

    try:
        resp = requests.get(
            f"{OPEN_METEO_BASE_URL}/forecast",
            params=params,
            timeout=API_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        raw = resp.json()
    except requests.Timeout:
        logger.warning("Open-Meteo request timed out for (%s, %s)", lat, lon)
        return {"ok": False, "error": "Weather API request timed out.", "status": DATA_STATUS["UNAVAILABLE"]}
    except Exception as exc:
        logger.warning("Open-Meteo request failed: %s", exc)
        return {"ok": False, "error": f"Weather API unavailable: {exc}", "status": DATA_STATUS["UNAVAILABLE"]}

    current = raw.get("current", {})
    daily = raw.get("daily", {})
    hourly = raw.get("hourly", {})

    dates: List[str] = daily.get("time", [])
    # past_days=7 puts today at index 7 (if available)
    today_idx = min(7, max(0, len(dates) - 1)) if dates else 0

    def _d_val(key: str, idx: int, default=None):
        arr = daily.get(key, [])
        if 0 <= idx < len(arr):
            return arr[idx]
        return default

    temp_c = current.get("temperature_2m")
    rh_pct = current.get("relative_humidity_2m")
    vpd_kpa = calculate_vpd_kpa(temp_c, rh_pct) if (temp_c is not None and rh_pct is not None) else None
    wind_kmh = current.get("wind_speed_10m")
    wind_ms = round(wind_kmh / 3.6, 2) if wind_kmh is not None else None
    # Open-Meteo shortwave_radiation is W/m² instantaneous -> approx MJ/m²/day from daily sum
    solar_daily = _d_val("shortwave_radiation_sum", today_idx)

    # Past 7d rainfall sum
    past_7d_rain = sum(
        v for v in (daily.get("precipitation_sum", [])[:today_idx]) if v is not None
    )
    # Forecast 7d and 14d windows
    fc_7_rain = sum(
        v for v in (daily.get("precipitation_sum", [])[today_idx:today_idx + 7]) if v is not None
    )
    fc_14_rain = sum(
        v for v in (daily.get("precipitation_sum", [])[today_idx:today_idx + 14]) if v is not None
    )

    fc_7_tmean_vals = [
        v for v in (daily.get("temperature_2m_mean", [])[today_idx:today_idx + 7]) if v is not None
    ]
    fc_7_tmax_vals = [
        v for v in (daily.get("temperature_2m_max", [])[today_idx:today_idx + 7]) if v is not None
    ]
    fc_7_rh_vals = [
        v for v in (daily.get("relative_humidity_2m_mean", [])[today_idx:today_idx + 7]) if v is not None
    ]
    fc_7_prob_vals = [
        v for v in (daily.get("precipitation_probability_max", [])[today_idx:today_idx + 7]) if v is not None
    ]

    # Latest modelled soil moisture (m³/m³ -> % VWC by * 100)
    def _latest_hourly(key: str, scale: float = 1.0):
        arr = [v for v in hourly.get(key, []) if v is not None]
        if not arr:
            return None
        # Pick midpoint / current-day index (~7*24) if available
        idx = min(7 * 24, len(arr) - 1)
        return round(float(arr[idx]) * scale, 2)

    m_0_1 = _latest_hourly("soil_moisture_0_to_1cm", 100.0)
    m_1_3 = _latest_hourly("soil_moisture_1_to_3cm", 100.0)
    m_3_9 = _latest_hourly("soil_moisture_3_to_9cm", 100.0)
    m_9_27 = _latest_hourly("soil_moisture_9_to_27cm", 100.0)
    m_27_81 = _latest_hourly("soil_moisture_27_to_81cm", 100.0)

    # Map Open-Meteo depths to SesameAI standard depth bands
    vals_0_10 = [v for v in (m_0_1, m_1_3, m_3_9) if v is not None]
    m_0_10 = round(sum(vals_0_10) / len(vals_0_10), 1) if vals_0_10 else None
    m_10_30 = round(m_9_27, 1) if m_9_27 is not None else None
    m_30_60 = round(m_27_81, 1) if m_27_81 is not None else None
    m_60_100 = round(m_27_81, 1) if m_27_81 is not None else None

    daily_records = []
    for i, d_str in enumerate(dates):
        daily_records.append(
            {
                "date": d_str,
                "period": "Observed/Recent" if i < today_idx else "Forecast",
                "temp_min_c": _d_val("temperature_2m_min", i),
                "temp_mean_c": _d_val("temperature_2m_mean", i),
                "temp_max_c": _d_val("temperature_2m_max", i),
                "rainfall_mm": _d_val("precipitation_sum", i),
                "rain_prob_pct": _d_val("precipitation_probability_max", i),
                "humidity_pct": _d_val("relative_humidity_2m_mean", i),
                "eto_mm_day": _d_val("et0_fao_evapotranspiration", i),
                "solar_mj_m2_day": _d_val("shortwave_radiation_sum", i),
            }
        )

    return {
        "ok": True,
        "source": "Open-Meteo Forecast API",
        "status": DATA_STATUS["LIVE_API"],
        "retrieved_at": utc_now_iso(),
        "timezone": raw.get("timezone", "UTC"),
        "current": {
            "current_temperature_c": temp_c,
            "current_min_temperature_c": _d_val("temperature_2m_min", today_idx),
            "current_max_temperature_c": _d_val("temperature_2m_max", today_idx),
            "current_relative_humidity_pct": rh_pct,
            "current_rainfall_mm": current.get("precipitation"),
            "current_wind_speed_m_s": wind_ms,
            "current_solar_radiation_mj_m2_day": solar_daily,
            "current_vapour_pressure_deficit_kpa": vpd_kpa,
            "reference_evapotranspiration_mm_day": _d_val("et0_fao_evapotranspiration", today_idx),
            "rainfall_previous_7d_mm": round(past_7d_rain, 1),
            "forecast_next_7d_rainfall_mm": round(fc_7_rain, 1),
            "forecast_next_14d_rainfall_mm": round(fc_14_rain, 1),
            "forecast_next_7d_mean_temperature_c": round(sum(fc_7_tmean_vals) / len(fc_7_tmean_vals), 1) if fc_7_tmean_vals else None,
            "forecast_next_7d_max_temperature_c": round(max(fc_7_tmax_vals), 1) if fc_7_tmax_vals else None,
            "forecast_next_7d_mean_humidity_pct": round(sum(fc_7_rh_vals) / len(fc_7_rh_vals), 1) if fc_7_rh_vals else None,
            "forecast_next_7d_rain_probability_pct": round(max(fc_7_prob_vals), 1) if fc_7_prob_vals else None,
        },
        "modelled_moisture": {
            "source": "Open-Meteo Land Surface Model (ECMWF/GFS)",
            "status": DATA_STATUS["MODELLED"],
            "soil_moisture_0_10cm_pct_vwc": m_0_10,
            "soil_moisture_10_30cm_pct_vwc": m_10_30,
            "soil_moisture_30_60cm_pct_vwc": m_30_60,
            "soil_moisture_60_100cm_pct_vwc": m_60_100,
            "soil_temperature_5cm_c": _latest_hourly("soil_temperature_6cm", 1.0),
            "soil_temperature_20cm_c": _latest_hourly("soil_temperature_18cm", 1.0),
        },
        "daily_series": daily_records,
    }
