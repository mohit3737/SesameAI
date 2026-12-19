"""
Input, coordinate, and farm boundary validation utilities for SesameAI.
"""
from __future__ import annotations

from typing import Any, Tuple
from shapely.geometry import shape


def validate_coordinates(lat: Any, lon: Any) -> Tuple[bool, str]:
    """Validate geographic latitude and longitude values."""
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return False, "Latitude and longitude must be valid numbers."

    if not (-90.0 <= lat_f <= 90.0):
        return False, f"Latitude {lat_f} is out of valid range [-90, 90]."
    if not (-180.0 <= lon_f <= 180.0):
        return False, f"Longitude {lon_f} is out of valid range [-180, 180]."
    if lat_f == 0.0 and lon_f == 0.0:
        return False, "Coordinates (0, 0) are not a valid farmland location."
    return True, "Valid coordinates."


def validate_polygon_geojson(geojson: dict | None) -> Tuple[bool, str]:
    """Validate a GeoJSON Polygon or Feature containing a Polygon."""
    if not geojson or not isinstance(geojson, dict):
        return False, "No boundary GeoJSON provided."

    geom_dict = geojson.get("geometry", geojson) if geojson.get("type") == "Feature" else geojson
    if not isinstance(geom_dict, dict) or geom_dict.get("type") not in {"Polygon", "MultiPolygon"}:
        return False, "Farm boundary must be a Polygon or MultiPolygon GeoJSON."

    try:
        geom = shape(geom_dict)
    except Exception as exc:
        return False, f"Invalid geometry structure: {exc}"

    if geom.is_empty:
        return False, "Farm boundary geometry is empty."
    if not geom.is_valid:
        return False, "Farm boundary polygon has self-intersections or invalid rings."
    if geom.area <= 0:
        return False, "Farm boundary area must be greater than zero."

    return True, "Valid farm boundary polygon."


def validate_farming_inputs(
    area_ha: float,
    seed_rate_kg_ha: float,
    nitrogen_kg_ha: float,
    phosphorus_kg_ha: float,
    potassium_kg_ha: float,
) -> Tuple[bool, list[str]]:
    """Validate farmer agronomic inputs before running prediction."""
    errors: list[str] = []
    if area_ha <= 0 or area_ha > 50000:
        errors.append("Farm area must be between 0.01 and 50,000 hectares.")
    if seed_rate_kg_ha < 0.5 or seed_rate_kg_ha > 30:
        errors.append("Seed rate must be between 0.5 and 30 kg/ha.")
    if nitrogen_kg_ha < 0 or nitrogen_kg_ha > 400:
        errors.append("Nitrogen applied must be between 0 and 400 kg/ha.")
    if phosphorus_kg_ha < 0 or phosphorus_kg_ha > 300:
        errors.append("Phosphorus applied must be between 0 and 300 kg/ha.")
    if potassium_kg_ha < 0 or potassium_kg_ha > 300:
        errors.append("Potassium applied must be between 0 and 300 kg/ha.")

    return len(errors) == 0, errors
