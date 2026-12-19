"""
SesameAI Central Configuration
Handles environment variables, paths, design tokens, and agronomic constants.
"""
from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _get_secret(key: str, default: str = "") -> str:
    """Safely read from environment variables or Streamlit secrets."""
    val = os.getenv(key)
    if val is not None and val != "":
        return val
    try:
        import streamlit as st
        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return default


# Paths (all relative to BASE_DIR for cloud deployment)
DATA_DIR = BASE_DIR / "data"
SYNTHETIC_DATASET_PATH = DATA_DIR / "syntethic" / "x" / "SesameAI_400K_Enhanced_Model_Dataset.csv"
DATA_DICTIONARY_PATH = DATA_DIR / "syntethic" / "x" / "SesameAI_400K_Enhanced_Data_Dictionary.csv"
TRAINING_CONFIG_PATH = DATA_DIR / "syntethic" / "x" / "SesameAI_Training_Config.json"
ORIGINAL_DATASET_PATH = DATA_DIR / "original" / "sesame_only_extracted.csv"
MODELS_DIR = BASE_DIR / "models"
DATABASE_DIR = BASE_DIR / "database"
SCHEMA_PATH = DATABASE_DIR / "schema.sql"

# Database configuration
DATABASE_URL = _get_secret("DATABASE_URL", "")
SQLITE_DB_PATH = str(BASE_DIR / _get_secret("SQLITE_DB_PATH", "sesameai.db"))

# External API endpoints
OPEN_METEO_BASE_URL = _get_secret("OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1")
NASA_POWER_BASE_URL = _get_secret(
    "NASA_POWER_BASE_URL",
    "https://power.larc.nasa.gov/api/temporal/daily/point",
)
SOILGRIDS_BASE_URL = _get_secret(
    "SOILGRIDS_BASE_URL",
    "https://rest.isric.org/soilgrids/v2.0/properties/query",
)
NOMINATIM_BASE_URL = _get_secret(
    "NOMINATIM_BASE_URL",
    "https://nominatim.openstreetmap.org",
)
API_TIMEOUT_SECONDS = int(_get_secret("API_TIMEOUT_SECONDS", "12"))
SESSION_TIMEOUT_MINUTES = int(_get_secret("SESSION_TIMEOUT_MINUTES", "60"))

# Initial Admin Bootstrap (configured via environment variables or Streamlit secrets; never hardcoded)
ADMIN_USERNAME = _get_secret("ADMIN_USERNAME", "")
ADMIN_PASSWORD = _get_secret("ADMIN_PASSWORD", "")

# Design System Color Tokens
COLORS = {
    "primary": "#14532D",
    "primary_light": "#166534",
    "secondary": "#22C55E",
    "background": "#F8FAFC",
    "surface": "#FFFFFF",
    "surface_alt": "#F1F5F9",
    "text": "#0F172A",
    "text_muted": "#475569",
    "border": "#E2E8F0",
    "accent": "#A16207",
    "warning": "#D97706",
    "danger": "#DC2626",
    "info": "#0284C7",
}

# Data Transparency / Provenance Statuses
DATA_STATUS = {
    "LIVE_API": "Live API Data",
    "HISTORICAL": "Historical Data",
    "MODELLED": "Modelled Estimate",
    "FARMER_ENTERED": "Farmer Entered",
    "DEMO": "Synthetic Demo Data",
    "UNAVAILABLE": "Unavailable",
}

# Sesame Agronomic Reference Constants (Sesamum indicum)
SESAME_AGRONOMY = {
    "crop_name": "Sesame (Sesamum indicum / તલ)",
    "optimal_ph_min": 5.5,
    "optimal_ph_max": 8.0,
    "optimal_temp_min_c": 25.0,
    "optimal_temp_max_c": 35.0,
    "critical_heat_temp_c": 40.0,
    "critical_cold_temp_c": 15.0,
    "optimal_seasonal_rain_min_mm": 350.0,
    "optimal_seasonal_rain_max_mm": 650.0,
    "optimal_moisture_vwc_min": 12.0,
    "optimal_moisture_vwc_max": 26.0,
    "recommended_seed_rate_kg_ha": (4.0, 6.0),
}

SESAME_VARIETIES = [
    "GT-2 (Gujarat Til-2)",
    "GT-3 (Gujarat Til-3)",
    "GT-4 (Gujarat Til-4)",
    "GT-5 (Gujarat Til-5)",
    "RT-127",
    "RT-346",
    "RT-351",
    "TKG-22",
    "TKG-55",
    "JTS-8",
    "Pragati (MT-75)",
    "Sekhar (T-78)",
    "VRI (Sv)-2",
    "TMV-7",
    "Phule Til-1",
    "Local_unverified_variety",
]

SESAME_SEASONS = ["Kharif", "Rabi", "Summer"]

IRRIGATION_TYPES = ["Rainfed", "Supplemental", "Irrigated"]

PREVIOUS_CROPS = [
    "Fallow",
    "Cotton",
    "Groundnut",
    "Wheat",
    "Pearl Millet (Bajra)",
    "Sorghum (Jowar)",
    "Soybean",
    "Green Gram (Moong)",
    "Chickpea (Gram)",
    "Maize",
]

SOIL_TEXTURE_CLASSES = [
    "Sandy_loam_or_loamy_sand",
    "Loam_or_sandy_clay_loam",
    "Clay_or_clay_loam",
    "Silty_loam",
    "Sandy",
]

DRAINAGE_CLASSES = [
    "well_or_moderate",
    "poor_or_limited",
    "excessive",
]
