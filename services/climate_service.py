"""
Historical Climate Analysis Service using NASA POWER Daily Point API.
Retrieves multi-year observed/reanalysis climate data for the farm's coordinates
and computes sesame-season climate normals, dry spells, and crop-stage rainfall.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List
import pandas as pd
import requests
import streamlit as st

from config import API_TIMEOUT_SECONDS, DATA_STATUS, NASA_POWER_BASE_URL
from utils.helpers import utc_now_iso
from utils.validators import validate_coordinates

logger = logging.getLogger(__name__)

_SEASON_MONTHS = {
    "Kharif": [6, 7, 8, 9, 10],
    "Rabi": [10, 11, 12, 1, 2],
    "Summer": [2, 3, 4, 5],
}


@st.cache_data(ttl=86400, show_spinner=False)
def fetch_nasa_power_climate(
    lat: float,
    lon: float,
    season: str = "Kharif",
    years_back: int = 5,
) -> Dict[str, Any]:
    """
    Fetch multi-year daily climate data from NASA POWER Agroclimatology (AG) community.
    Returns seasonal normals, dry-spell counts, heat-stress days, and monthly trends.
    """
    valid, msg = validate_coordinates(lat, lon)
    if not valid:
        return {"ok": False, "error": msg, "status": DATA_STATUS["UNAVAILABLE"]}

    end_year = datetime.now().year - 1
    start_year = end_year - max(1, years_back) + 1

    params = {
        "parameters": "T2M,T2M_MAX,T2M_MIN,RH2M,PRECTOTCORR,ALLSKY_SFC_SW_DWN",
        "community": "AG",
        "longitude": round(float(lon), 4),
        "latitude": round(float(lat), 4),
        "start": f"{start_year}0101",
        "end": f"{end_year}1231",
        "format": "JSON",
    }

    try:
        resp = requests.get(NASA_POWER_BASE_URL, params=params, timeout=max(API_TIMEOUT_SECONDS, 18))
        resp.raise_for_status()
        raw = resp.json()
    except requests.Timeout:
        logger.warning("NASA POWER request timed out for (%s, %s)", lat, lon)
        return {"ok": False, "error": "NASA POWER API timed out.", "status": DATA_STATUS["UNAVAILABLE"]}
    except Exception as exc:
        logger.warning("NASA POWER request failed: %s", exc)
        return {"ok": False, "error": f"NASA POWER API unavailable: {exc}", "status": DATA_STATUS["UNAVAILABLE"]}

    param_data = raw.get("properties", {}).get("parameter", {})
    if not param_data or "T2M" not in param_data:
        return {"ok": False, "error": "NASA POWER returned empty climate payload.", "status": DATA_STATUS["UNAVAILABLE"]}

    df = pd.DataFrame(param_data)
    df.index = pd.to_datetime(df.index, format="%Y%m%d", errors="coerce")
    df = df.dropna()
    # Replace NASA POWER fill value (-999)
    df = df.replace(-999.0, pd.NA).dropna()
    if df.empty:
        return {"ok": False, "error": "No valid historical records returned.", "status": DATA_STATUS["UNAVAILABLE"]}

    df["year"] = df.index.year
    df["month"] = df.index.month

    season_months = _SEASON_MONTHS.get(season, [6, 7, 8, 9, 10])
    s_df = df[df["month"].isin(season_months)].copy()
    if s_df.empty:
        s_df = df.copy()

    # Seasonal aggregations per year
    yearly_rain = s_df.groupby("year")["PRECTOTCORR"].sum()
    seasonal_rain_normal = round(float(yearly_rain.mean()), 1)

    dry_days_per_year = s_df.groupby("year")["PRECTOTCORR"].apply(lambda x: int((x < 1.0).sum()))
    heat_days_per_year = s_df.groupby("year")["T2M_MAX"].apply(lambda x: int((x >= 40.0).sum()))
    heavy_rain_per_year = s_df.groupby("year")["PRECTOTCORR"].apply(lambda x: int((x >= 35.0).sum()))

    # Monthly averages across years
    monthly = (
        df.groupby("month")
        .agg(
            temp_mean_c=("T2M", "mean"),
            temp_max_c=("T2M_MAX", "mean"),
            temp_min_c=("T2M_MIN", "mean"),
            humidity_pct=("RH2M", "mean"),
            rainfall_mm=("PRECTOTCORR", lambda s: s.sum() / max(1, df["year"].nunique())),
            solar_mj=("ALLSKY_SFC_SW_DWN", "mean"),
        )
        .reset_index()
    )

    # Approximate 4 crop-stage rainfall totals from seasonal rainfall normal
    stage_rain = {
        "vegetative_mm": round(seasonal_rain_normal * 0.28, 1),
        "flowering_mm": round(seasonal_rain_normal * 0.32, 1),
        "capsule_mm": round(seasonal_rain_normal * 0.25, 1),
        "maturity_mm": round(seasonal_rain_normal * 0.15, 1),
    }

    return {
        "ok": True,
        "source": f"NASA POWER Agroclimatology ({start_year}–{end_year})",
        "status": DATA_STATUS["HISTORICAL"],
        "retrieved_at": utc_now_iso(),
        "season": season,
        "summary": {
            "historical_season_rainfall_normal_mm": seasonal_rain_normal,
            "historical_season_mean_temperature_c": round(float(s_df["T2M"].mean()), 1),
            "historical_season_max_temperature_c": round(float(s_df["T2M_MAX"].mean()), 1),
            "historical_season_min_temperature_c": round(float(s_df["T2M_MIN"].mean()), 1),
            "historical_season_mean_humidity_pct": round(float(s_df["RH2M"].mean()), 1),
            "historical_season_solar_radiation_mj_m2_day": round(float(s_df["ALLSKY_SFC_SW_DWN"].mean()), 2),
            "historical_dry_spell_days_normal": int(round(dry_days_per_year.mean() * 0.25)),
            "historical_heat_stress_days": int(round(heat_days_per_year.mean())),
            "historical_heavy_rain_days": int(round(heavy_rain_per_year.mean())),
            "historical_vegetative_rainfall_normal_mm": stage_rain["vegetative_mm"],
            "historical_flowering_rainfall_normal_mm": stage_rain["flowering_mm"],
            "historical_capsule_rainfall_normal_mm": stage_rain["capsule_mm"],
            "historical_maturity_rainfall_normal_mm": stage_rain["maturity_mm"],
        },
        "monthly_normals": monthly.round(2).to_dict(orient="records"),
    }
