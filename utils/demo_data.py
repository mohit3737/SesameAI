"""
Centralized Demo-Data Service for SesameAI.

Loads representative scenarios from SesameAI_400K_Enhanced_Model_Dataset.csv when
present, with a built-in fallback scenario for cloud deployments where the 400K CSV
is not bundled. Every value returned by this module is explicitly tagged as
'Synthetic Demo Data'.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List
import pandas as pd

from config import DATA_STATUS, SYNTHETIC_DATASET_PATH

logger = logging.getLogger(__name__)

# Built-in fallback scenarios derived from SesameAI_400K_Enhanced_Model_Dataset.csv schema
_FALLBACK_SCENARIOS: List[Dict[str, Any]] = [
    {
        "scenario_id": "SCN_DEMO_GUJ_01",
        "label": "Demo Scenario 1 — Rajkot, Gujarat (Kharif, Loam)",
        "state": "Gujarat",
        "district": "Rajkot",
        "taluka": "Gondal (Demo Proxy)",
        "season": "Kharif",
        "latitude": 22.05,
        "longitude": 70.80,
        "land_area_ha": 2.40,
        "soil": {
            "soil_ph": 7.35,
            "soil_ec_ds_m": 0.42,
            "soil_organic_carbon_pct": 0.58,
            "soil_available_n_kg_ha": 248.0,
            "soil_available_p_kg_ha": 24.5,
            "soil_available_k_kg_ha": 235.0,
            "soil_sulphur_mg_kg": 11.2,
            "soil_zinc_mg_kg": 1.45,
            "soil_boron_mg_kg": 0.52,
            "soil_clay_pct": 28.5,
            "soil_sand_pct": 52.0,
            "soil_silt_pct": 19.5,
            "soil_texture_class": "Loam_or_sandy_clay_loam",
            "soil_drainage_class": "well_or_moderate",
            "soil_bulk_density_g_cm3": 1.42,
            "soil_cec_cmol_kg": 19.4,
            "soil_available_water_capacity_mm_m": 124.0,
        },
        "moisture": {
            "soil_moisture_0_10cm_pct_vwc": 16.2,
            "soil_moisture_10_30cm_pct_vwc": 18.4,
            "soil_moisture_30_60cm_pct_vwc": 19.8,
            "soil_moisture_60_100cm_pct_vwc": 21.1,
            "soil_temperature_5cm_c": 30.2,
            "soil_temperature_20cm_c": 29.1,
        },
        "weather": {
            "current_temperature_c": 29.8,
            "current_min_temperature_c": 24.1,
            "current_max_temperature_c": 34.2,
            "current_relative_humidity_pct": 68.0,
            "current_rainfall_mm": 3.4,
            "current_wind_speed_m_s": 3.8,
            "current_solar_radiation_mj_m2_day": 19.6,
            "reference_evapotranspiration_mm_day": 4.2,
            "rainfall_previous_7d_mm": 42.0,
            "rainfall_previous_30d_mm": 185.0,
            "rainfall_previous_90d_mm": 440.0,
            "forecast_next_7d_rainfall_mm": 28.5,
            "forecast_next_14d_rainfall_mm": 54.0,
            "forecast_next_7d_mean_temperature_c": 29.4,
            "forecast_next_7d_max_temperature_c": 33.8,
            "forecast_next_7d_mean_humidity_pct": 70.5,
            "forecast_next_7d_rain_probability_pct": 48.0,
        },
        "climate": {
            "historical_season_rainfall_normal_mm": 520.0,
            "historical_season_mean_temperature_c": 28.9,
            "historical_season_max_temperature_c": 34.8,
            "historical_season_mean_humidity_pct": 72.0,
            "historical_season_solar_radiation_mj_m2_day": 18.4,
            "historical_dry_spell_days_normal": 11,
            "historical_heat_stress_days": 3,
            "historical_heavy_rain_days": 4,
            "historical_vegetative_rainfall_normal_mm": 145.0,
            "historical_flowering_rainfall_normal_mm": 165.0,
            "historical_capsule_rainfall_normal_mm": 135.0,
            "historical_maturity_rainfall_normal_mm": 75.0,
        },
        "farming": {
            "sesame_variety": "GT-4 (Gujarat Til-4)",
            "sesame_variety_group": "Improved_white_or_brown_seed",
            "planned_sowing_month": 7,
            "irrigation_type": "Supplemental",
            "irrigation_events_planned": 2,
            "seed_rate_kg_ha": 4.5,
            "nitrogen_applied_kg_ha": 50.0,
            "phosphorus_applied_kg_ha": 25.0,
            "potassium_applied_kg_ha": 20.0,
            "previous_crop": "Groundnut",
            "crop_duration_days": 90,
            "row_spacing_cm": 45,
            "plant_spacing_cm": 15,
        },
        "data_status": DATA_STATUS["DEMO"],
        "provenance_note": "Demo Data – Not a Live Farm Measurement (Synthetic Scenario)",
    },
    {
        "scenario_id": "SCN_DEMO_RAJ_02",
        "label": "Demo Scenario 2 — Jalore, Rajasthan (Kharif, Sandy Loam)",
        "state": "Rajasthan",
        "district": "Jalore",
        "taluka": "Ahore (Demo Proxy)",
        "season": "Kharif",
        "latitude": 25.35,
        "longitude": 72.62,
        "land_area_ha": 1.96,
        "soil": {
            "soil_ph": 7.72,
            "soil_ec_ds_m": 0.38,
            "soil_organic_carbon_pct": 0.41,
            "soil_available_n_kg_ha": 212.0,
            "soil_available_p_kg_ha": 21.0,
            "soil_available_k_kg_ha": 210.0,
            "soil_sulphur_mg_kg": 9.4,
            "soil_zinc_mg_kg": 1.15,
            "soil_boron_mg_kg": 0.43,
            "soil_clay_pct": 18.2,
            "soil_sand_pct": 66.8,
            "soil_silt_pct": 15.0,
            "soil_texture_class": "Sandy_loam_or_loamy_sand",
            "soil_drainage_class": "well_or_moderate",
            "soil_bulk_density_g_cm3": 1.48,
            "soil_cec_cmol_kg": 14.8,
            "soil_available_water_capacity_mm_m": 102.0,
        },
        "moisture": {
            "soil_moisture_0_10cm_pct_vwc": 11.4,
            "soil_moisture_10_30cm_pct_vwc": 13.8,
            "soil_moisture_30_60cm_pct_vwc": 15.1,
            "soil_moisture_60_100cm_pct_vwc": 16.4,
            "soil_temperature_5cm_c": 32.8,
            "soil_temperature_20cm_c": 31.6,
        },
        "weather": {
            "current_temperature_c": 33.4,
            "current_min_temperature_c": 26.2,
            "current_max_temperature_c": 38.6,
            "current_relative_humidity_pct": 51.0,
            "current_rainfall_mm": 0.8,
            "current_wind_speed_m_s": 4.6,
            "current_solar_radiation_mj_m2_day": 22.1,
            "reference_evapotranspiration_mm_day": 5.3,
            "rainfall_previous_7d_mm": 18.0,
            "rainfall_previous_30d_mm": 112.0,
            "rainfall_previous_90d_mm": 285.0,
            "forecast_next_7d_rainfall_mm": 9.5,
            "forecast_next_14d_rainfall_mm": 24.0,
            "forecast_next_7d_mean_temperature_c": 33.1,
            "forecast_next_7d_max_temperature_c": 38.9,
            "forecast_next_7d_mean_humidity_pct": 52.0,
            "forecast_next_7d_rain_probability_pct": 22.0,
        },
        "climate": {
            "historical_season_rainfall_normal_mm": 385.0,
            "historical_season_mean_temperature_c": 31.2,
            "historical_season_max_temperature_c": 37.9,
            "historical_season_mean_humidity_pct": 58.0,
            "historical_season_solar_radiation_mj_m2_day": 20.5,
            "historical_dry_spell_days_normal": 16,
            "historical_heat_stress_days": 8,
            "historical_heavy_rain_days": 2,
            "historical_vegetative_rainfall_normal_mm": 110.0,
            "historical_flowering_rainfall_normal_mm": 135.0,
            "historical_capsule_rainfall_normal_mm": 95.0,
            "historical_maturity_rainfall_normal_mm": 45.0,
        },
        "farming": {
            "sesame_variety": "RT-127",
            "sesame_variety_group": "Improved_black_or_brown_seed",
            "planned_sowing_month": 7,
            "irrigation_type": "Rainfed",
            "irrigation_events_planned": 0,
            "seed_rate_kg_ha": 5.0,
            "nitrogen_applied_kg_ha": 40.0,
            "phosphorus_applied_kg_ha": 20.0,
            "potassium_applied_kg_ha": 15.0,
            "previous_crop": "Pearl Millet (Bajra)",
            "crop_duration_days": 88,
            "row_spacing_cm": 30,
            "plant_spacing_cm": 15,
        },
        "data_status": DATA_STATUS["DEMO"],
        "provenance_note": "Demo Data – Not a Live Farm Measurement (Synthetic Scenario)",
    },
]


def get_demo_scenarios() -> List[Dict[str, Any]]:
    """Return available synthetic demonstration scenarios."""
    return _FALLBACK_SCENARIOS


def load_synthetic_sample(n_rows: int = 100) -> pd.DataFrame:
    """Load a small sample from SesameAI_400K_Enhanced_Model_Dataset.csv for demo inspection."""
    if SYNTHETIC_DATASET_PATH.exists():
        try:
            return pd.read_csv(SYNTHETIC_DATASET_PATH, nrows=n_rows)
        except Exception as exc:
            logger.warning("Failed reading synthetic dataset sample: %s", exc)
    return pd.DataFrame()
