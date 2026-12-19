"""
Geospatial, agronomic, and production calculation utilities for SesameAI.
"""
from __future__ import annotations

import math
from typing import Dict, Tuple
from pyproj import Geod
from shapely.geometry import shape

from utils.validators import validate_polygon_geojson

_WGS84_GEOD = Geod(ellps="WGS84")

SQM_PER_HECTARE = 10_000.0
SQM_PER_ACRE = 4_046.8564224
KG_PER_QUINTAL = 100.0
KG_PER_TONNE = 1_000.0


def calculate_polygon_area(geojson: dict) -> Dict[str, float]:
    """
    Calculate geodesic area of a GeoJSON Polygon/MultiPolygon on WGS84 ellipsoid.
    Returns dict with area_sqm, area_ha, area_acres.
    """
    is_valid, msg = validate_polygon_geojson(geojson)
    if not is_valid:
        raise ValueError(msg)

    geom_dict = geojson.get("geometry", geojson) if geojson.get("type") == "Feature" else geojson
    geom = shape(geom_dict)

    area_sqm, _ = _WGS84_GEOD.geometry_area_perimeter(geom)
    area_sqm = abs(float(area_sqm))
    area_ha = area_sqm / SQM_PER_HECTARE
    area_acres = area_sqm / SQM_PER_ACRE

    return {
        "area_sqm": round(area_sqm, 2),
        "area_ha": round(area_ha, 4),
        "area_acres": round(area_acres, 4),
    }


def calculate_total_production(yield_kg_ha: float, farm_area_ha: float) -> Dict[str, float]:
    """
    Calculate total expected sesame production from predicted yield (kg/ha) and farm area (ha).
    Returns kg, quintals, and metric tonnes.
    """
    if yield_kg_ha < 0:
        raise ValueError("Predicted yield cannot be negative.")
    if farm_area_ha <= 0:
        raise ValueError("Farm area must be greater than zero.")

    production_kg = float(yield_kg_ha) * float(farm_area_ha)
    return {
        "production_kg": round(production_kg, 2),
        "production_quintals": round(production_kg / KG_PER_QUINTAL, 2),
        "production_tonnes": round(production_kg / KG_PER_TONNE, 3),
    }


def hectares_to_acres(ha: float) -> float:
    return round(float(ha) * (SQM_PER_HECTARE / SQM_PER_ACRE), 4)


def acres_to_hectares(acres: float) -> float:
    return round(float(acres) * (SQM_PER_ACRE / SQM_PER_HECTARE), 4)


def calculate_vpd_kpa(temp_c: float, relative_humidity_pct: float) -> float:
    """Calculate Vapour Pressure Deficit (kPa) from temperature (°C) and RH (%)."""
    es = 0.6108 * math.exp((17.27 * temp_c) / (temp_c + 237.3))
    ea = es * max(0.0, min(100.0, relative_humidity_pct)) / 100.0
    return round(max(0.0, es - ea), 3)


def infer_sesame_season(month: int) -> str:
    """Infer Indian sesame growing season from sowing month (1-12)."""
    if month in (6, 7, 8, 9):
        return "Kharif"
    if month in (10, 11, 12, 1):
        return "Rabi"
    return "Summer"


def classify_moisture_status(rootzone_vwc_pct: float | None) -> Tuple[str, str]:
    """Classify root-zone soil moisture (% VWC) for sesame."""
    if rootzone_vwc_pct is None:
        return "Unavailable", "No moisture reading available."
    if rootzone_vwc_pct < 10.0:
        return "Dry", "Moisture stress risk; supplemental irrigation recommended if available."
    if rootzone_vwc_pct <= 28.0:
        return "Adequate", "Optimal root-zone moisture range for sesame establishment and growth."
    return "Wet", "Excess moisture; ensure proper drainage to prevent sesame root rot."
