"""
Geocoding Service using OpenStreetMap Nominatim.
Resolves state, district, taluka from coordinates and supports location search.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List
import requests
import streamlit as st

from config import API_TIMEOUT_SECONDS, DATA_STATUS, NOMINATIM_BASE_URL
from utils.validators import validate_coordinates

logger = logging.getLogger(__name__)
_HEADERS = {"User-Agent": "SesameAI-AgriPlatform/1.0 (precision-sesame-analytics)"}


@st.cache_data(ttl=3600, show_spinner=False)
def reverse_geocode(lat: float, lon: float) -> Dict[str, Any]:
    """Resolve state, district, and taluka from latitude/longitude via Nominatim."""
    valid, msg = validate_coordinates(lat, lon)
    if not valid:
        return {"ok": False, "error": msg, "status": DATA_STATUS["UNAVAILABLE"]}

    try:
        resp = requests.get(
            f"{NOMINATIM_BASE_URL}/reverse",
            params={"lat": lat, "lon": lon, "format": "jsonv2", "addressdetails": 1, "zoom": 14},
            headers=_HEADERS,
            timeout=API_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        data = resp.json()
        addr = data.get("address", {})

        state = addr.get("state") or addr.get("region") or ""
        district = addr.get("state_district") or addr.get("county") or ""
        taluka = (
            addr.get("subdistrict")
            or addr.get("town")
            or addr.get("village")
            or addr.get("city")
            or ""
        )
        return {
            "ok": True,
            "state": state,
            "district": district,
            "taluka": taluka,
            "display_name": data.get("display_name", ""),
            "source": "OpenStreetMap Nominatim",
            "status": DATA_STATUS["LIVE_API"],
        }
    except requests.Timeout:
        logger.warning("Nominatim reverse geocode timed out for (%s, %s)", lat, lon)
        return {"ok": False, "error": "Geocoding request timed out.", "status": DATA_STATUS["UNAVAILABLE"]}
    except Exception as exc:
        logger.warning("Nominatim reverse geocode failed: %s", exc)
        return {"ok": False, "error": f"Geocoding unavailable: {exc}", "status": DATA_STATUS["UNAVAILABLE"]}


@st.cache_data(ttl=3600, show_spinner=False)
def search_location(query: str, limit: int = 5) -> List[Dict[str, Any]]:
    """Search for a village, taluka, district, or city via Nominatim."""
    if not query or len(query.strip()) < 2:
        return []
    try:
        resp = requests.get(
            f"{NOMINATIM_BASE_URL}/search",
            params={"q": query.strip(), "format": "jsonv2", "limit": limit, "addressdetails": 1},
            headers=_HEADERS,
            timeout=API_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        results = []
        for item in resp.json():
            results.append(
                {
                    "display_name": item.get("display_name", ""),
                    "lat": float(item["lat"]),
                    "lon": float(item["lon"]),
                    "address": item.get("address", {}),
                }
            )
        return results
    except Exception as exc:
        logger.warning("Location search failed for '%s': %s", query, exc)
        return []
