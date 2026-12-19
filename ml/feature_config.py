"""
ML Feature Configuration for SesameAI.
Strictly excludes targets, derived targets (production_kg), IDs, and proxy coordinates
to prevent data leakage.
"""
from __future__ import annotations

NUMERIC_FEATURES = [
    "planned_sowing_month",
    "soil_ph",
    "soil_ec_ds_m",
    "soil_organic_carbon_pct",
    "soil_available_n_kg_ha",
    "soil_available_p_kg_ha",
    "soil_available_k_kg_ha",
    "soil_sulphur_mg_kg",
    "soil_zinc_mg_kg",
    "soil_boron_mg_kg",
    "soil_clay_pct",
    "soil_sand_pct",
    "soil_silt_pct",
    "soil_bulk_density_g_cm3",
    "soil_cec_cmol_kg",
    "soil_available_water_capacity_mm_m",
    "soil_moisture_0_10cm_pct_vwc",
    "soil_moisture_10_30cm_pct_vwc",
    "soil_moisture_30_60cm_pct_vwc",
    "soil_moisture_60_100cm_pct_vwc",
    "soil_temperature_5cm_c",
    "soil_temperature_20cm_c",
    "current_temperature_c",
    "current_min_temperature_c",
    "current_max_temperature_c",
    "current_relative_humidity_pct",
    "current_rainfall_mm",
    "current_wind_speed_m_s",
    "current_solar_radiation_mj_m2_day",
    "current_vapour_pressure_deficit_kpa",
    "rainfall_previous_7d_mm",
    "rainfall_previous_30d_mm",
    "rainfall_previous_90d_mm",
    "forecast_next_7d_rainfall_mm",
    "forecast_next_14d_rainfall_mm",
    "forecast_next_7d_mean_temperature_c",
    "forecast_next_7d_max_temperature_c",
    "forecast_next_7d_mean_humidity_pct",
    "forecast_next_7d_rain_probability_pct",
    "historical_season_rainfall_normal_mm",
    "historical_season_mean_temperature_c",
    "historical_season_max_temperature_c",
    "historical_season_mean_humidity_pct",
    "historical_season_solar_radiation_mj_m2_day",
    "historical_dry_spell_days_normal",
    "reference_evapotranspiration_mm_day",
    "irrigation_events_planned",
    "seed_rate_kg_ha",
    "nitrogen_applied_kg_ha",
    "phosphorus_applied_kg_ha",
    "potassium_applied_kg_ha",
    "crop_duration_days",
    "historical_heat_stress_days",
    "historical_heavy_rain_days",
]

CATEGORICAL_FEATURES = [
    "state",
    "season",
    "soil_texture_class",
    "soil_drainage_class",
    "irrigation_type",
    "sesame_variety_group",
    "previous_crop",
]

ALL_MODEL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

YIELD_TARGET = "yield_kg_ha"
SUITABILITY_TARGET = "cultivation_suitability"
WEATHER_RISK_TARGET = "weather_risk"

EXCLUDED_LEAKAGE_COLUMNS = [
    "record_id",
    "scenario_id",
    "latitude",
    "longitude",
    "location_accuracy_placeholder_m",
    "coordinate_provenance",
    "land_area_ha",
    "yield_kg_ha",
    "production_kg",
    "yield_lower_bound_kg_ha",
    "yield_upper_bound_kg_ha",
    "cultivation_suitability_score",
    "cultivation_suitability",
    "weather_risk_score",
    "weather_risk",
    "yield_category",
    "is_synthetic",
    "target_provenance",
    "data_provenance",
    "recommended_split",
]
