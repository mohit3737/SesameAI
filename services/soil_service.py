"""
Soil Intelligence Service for SesameAI.
Queries ISRIC SoilGrids REST API v2.0 for gridded soil estimates (250m)
and cleanly separates Modelled Estimates from Farmer-Entered Lab/Soil Health Card data.
Never fabricates missing soil values.
"""
from __future__ import annotations

import logging
from typing import Any, Dict
import requests
import streamlit as st

from config import API_TIMEOUT_SECONDS, DATA_STATUS, SOILGRIDS_BASE_URL
from utils.helpers import utc_now_iso
from utils.validators import validate_coordinates

logger = logging.getLogger(__name__)


def infer_texture_class(sand_pct: float | None, clay_pct: float | None, silt_pct: float | None) -> str:
    """Map sand/clay/silt percentages to SesameAI soil texture groups."""
    if sand_pct is None or clay_pct is None or silt_pct is None:
        return "Unavailable"
    if clay_pct >= 35:
        return "Clay_or_clay_loam"
    if sand_pct >= 70 and clay_pct < 15:
        return "Sandy"
    if sand_pct >= 55 and clay_pct < 22:
        return "Sandy_loam_or_loamy_sand"
    if silt_pct >= 50 and clay_pct < 27:
        return "Silty_loam"
    return "Loam_or_sandy_clay_loam"


def infer_drainage_class(texture_class: str, clay_pct: float | None) -> str:
    """Infer drainage class from soil texture."""
    if texture_class == "Unavailable":
        return "Unavailable"
    if texture_class == "Sandy":
        return "excessive"
    if texture_class == "Clay_or_clay_loam" or (clay_pct is not None and clay_pct >= 40):
        return "poor_or_limited"
    return "well_or_moderate"


@st.cache_data(ttl=86400, show_spinner=False)
def fetch_soilgrids_profile(lat: float, lon: float) -> Dict[str, Any]:
    """
    Fetch gridded soil properties (0-30 cm weighted/mean) from ISRIC SoilGrids v2.0.
    Returns explicit 'Modelled Estimate' status and marks unsupported nutrients as None.
    """
    valid, msg = validate_coordinates(lat, lon)
    if not valid:
        return {"ok": False, "error": msg, "status": DATA_STATUS["UNAVAILABLE"]}

    params = [
        ("lon", round(float(lon), 5)),
        ("lat", round(float(lat), 5)),
        ("property", "phh2o"),
        ("property", "soc"),
        ("property", "nitrogen"),
        ("property", "clay"),
        ("property", "sand"),
        ("property", "silt"),
        ("property", "bdod"),
        ("property", "cec"),
        ("depth", "0-5cm"),
        ("depth", "5-15cm"),
        ("depth", "15-30cm"),
        ("value", "mean"),
    ]

    try:
        resp = requests.get(
            SOILGRIDS_BASE_URL,
            params=params,
            timeout=API_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        payload = resp.json()
    except requests.Timeout:
        logger.warning("SoilGrids request timed out for (%s, %s)", lat, lon)
        return {"ok": False, "error": "SoilGrids API timed out.", "status": DATA_STATUS["UNAVAILABLE"]}
    except Exception as exc:
        logger.warning("SoilGrids request failed: %s", exc)
        return {"ok": False, "error": f"SoilGrids API unavailable: {exc}", "status": DATA_STATUS["UNAVAILABLE"]}

    layers = payload.get("properties", {}).get("layers", [])
    extracted: Dict[str, float | None] = {}

    for layer in layers:
        name = layer.get("name")
        d_factor = layer.get("unit_measure", {}).get("d_factor") or 1
        depths = layer.get("depths", [])
        vals = []
        for d in depths:
            mean_val = d.get("values", {}).get("mean")
            if mean_val is not None:
                vals.append(float(mean_val) / float(d_factor))
        extracted[name] = round(sum(vals) / len(vals), 2) if vals else None

    if not extracted or all(v is None for v in extracted.values()):
        return {
            "ok": False,
            "error": "SoilGrids returned no soil data at this coordinate (possibly water/urban mask).",
            "status": DATA_STATUS["UNAVAILABLE"],
        }

    # Unit conversions from SoilGrids standard units:
    # phh2o: pH*10 -> d_factor 10 gives pH
    # soc: dg/kg -> d_factor 10 gives g/kg; divide by 10 for %
    # nitrogen: cg/kg -> d_factor 100 gives g/kg (total N, not directly available N)
    # clay/sand/silt: g/kg -> d_factor 10 gives %
    # bdod: cg/cm3 -> d_factor 100 gives g/cm3
    # cec: mmol(c)/kg -> d_factor 10 gives cmol(+)/kg
    ph = extracted.get("phh2o")
    soc_pct = round(extracted["soc"] / 10.0, 2) if extracted.get("soc") is not None else None
    clay_pct = extracted.get("clay")
    sand_pct = extracted.get("sand")
    silt_pct = extracted.get("silt")
    bdod = extracted.get("bdod")
    cec = extracted.get("cec")

    texture_class = infer_texture_class(sand_pct, clay_pct, silt_pct)
    drainage_class = infer_drainage_class(texture_class, clay_pct)

    # Approximate available water capacity (mm/m) from texture if available
    awc = None
    if clay_pct is not None and sand_pct is not None:
        awc = round(max(60.0, min(200.0, 150.0 - 0.65 * sand_pct + 0.35 * clay_pct)), 1)

    return {
        "ok": True,
        "source": "ISRIC SoilGrids v2.0 (250m Gridded Estimate)",
        "status": DATA_STATUS["MODELLED"],
        "retrieved_at": utc_now_iso(),
        "properties": {
            "soil_ph": ph,
            "soil_ec_ds_m": None,  # Not provided by SoilGrids v2
            "soil_organic_carbon_pct": soc_pct,
            "soil_available_n_kg_ha": None,  # SoilGrids reports total N, not available N
            "soil_available_p_kg_ha": None,  # Requires Soil Health Card / lab test
            "soil_available_k_kg_ha": None,  # Requires Soil Health Card / lab test
            "soil_sulphur_mg_kg": None,
            "soil_zinc_mg_kg": None,
            "soil_boron_mg_kg": None,
            "soil_clay_pct": clay_pct,
            "soil_sand_pct": sand_pct,
            "soil_silt_pct": silt_pct,
            "soil_texture_class": texture_class,
            "soil_drainage_class": drainage_class,
            "soil_bulk_density_g_cm3": bdod,
            "soil_cec_cmol_kg": cec,
            "soil_available_water_capacity_mm_m": awc,
        },
    }
