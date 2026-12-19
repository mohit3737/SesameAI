"""
Module B: GPS Location, Geocoding Search & Farm Boundary Mapping.
Requests browser GPS permission ONLY on button click; never invents coordinates.
Calculates geodesic area in m², hectares, and acres from drawn polygons.
"""
from __future__ import annotations

import streamlit as st
from streamlit_folium import st_folium

from components.maps import build_farm_map
from components.metric_cards import render_page_header
from config import DATA_STATUS
from services.climate_service import fetch_nasa_power_climate
from services.database_service import save_farm
from services.geocoding_service import reverse_geocode, search_location
from services.gps_service import consume_gps_query_params, render_browser_gps_button
from services.soil_service import fetch_soilgrids_profile
from services.weather_service import fetch_open_meteo_weather
from utils.calculations import calculate_polygon_area, hectares_to_acres
from utils.validators import validate_coordinates, validate_polygon_geojson


def _sync_live_apis(lat: float, lon: float, season: str = "Kharif") -> None:
    """Fetch live Open-Meteo weather, SoilGrids estimates, and NASA POWER climate."""
    with st.spinner("Fetching Open-Meteo weather, SoilGrids soil profile, and NASA POWER climate..."):
        w_res = fetch_open_meteo_weather(lat, lon)
        if w_res.get("ok"):
            st.session_state["weather_data"] = {**w_res["current"], "status": w_res["status"], "source": w_res["source"], "retrieved_at": w_res["retrieved_at"]}
            st.session_state["weather_daily_series"] = w_res["daily_series"]
            st.session_state["moisture_data"] = w_res["modelled_moisture"]

        s_res = fetch_soilgrids_profile(lat, lon)
        if s_res.get("ok"):
            st.session_state["soil_data"] = {
                **s_res["properties"],
                "status": s_res["status"],
                "source": s_res["source"],
                "retrieved_at": s_res["retrieved_at"],
            }

        c_res = fetch_nasa_power_climate(lat, lon, season=season)
        if c_res.get("ok"):
            st.session_state["climate_data"] = {
                **c_res["summary"],
                "status": c_res["status"],
                "source": c_res["source"],
                "retrieved_at": c_res["retrieved_at"],
            }
            st.session_state["climate_monthly"] = c_res["monthly_normals"]


def render() -> None:
    render_page_header(
        "Farm Location & Boundary Mapping",
        "Locate your farmland via browser GPS or manual selection, draw your field polygon, and compute exact area.",
    )

    # Check if browser GPS callback returned coordinates
    gps_fix = consume_gps_query_params()
    if gps_fix:
        lat, lon, acc = gps_fix
        valid, _ = validate_coordinates(lat, lon)
        if valid:
            geo = reverse_geocode(lat, lon)
            st.session_state["use_demo_mode"] = False
            st.session_state["farm_profile"].update(
                {
                    "latitude": lat,
                    "longitude": lon,
                    "gps_accuracy_m": acc,
                    "location_source": "Browser GPS",
                    "location_status": DATA_STATUS["LIVE_API"],
                    "state": geo.get("state", "") if geo.get("ok") else "",
                    "district": geo.get("district", "") if geo.get("ok") else "",
                    "taluka": geo.get("taluka", "") if geo.get("ok") else "",
                }
            )
            st.success(f"Browser GPS captured: {lat:.5f}, {lon:.5f} (±{acc:.0f} m)")
            _sync_live_apis(lat, lon)

    farm = st.session_state.get("farm_profile", {})
    cur_lat = float(farm.get("latitude", 22.05))
    cur_lon = float(farm.get("longitude", 70.80))

    col_left, col_right = st.columns([1, 2])

    with col_left:
        st.subheader("1. Select Location")
        render_browser_gps_button()

        st.markdown("**Or Search Village / District**")
        search_q = st.text_input("Search location", placeholder="e.g., Gondal, Rajkot, Gujarat")
        if st.button("Search Place", use_container_width=True) and search_q.strip():
            hits = search_location(search_q)
            st.session_state["location_search_hits"] = hits
            if not hits:
                st.warning("No matching locations found. Try another name or click directly on the map.")

        hits = st.session_state.get("location_search_hits", [])
        if hits:
            chosen = st.selectbox(
                "Select search result",
                options=range(len(hits)),
                format_func=lambda i: hits[i]["display_name"][:70],
            )
            if st.button("Apply Selected Location", type="primary", use_container_width=True):
                sel = hits[chosen]
                geo = reverse_geocode(sel["lat"], sel["lon"])
                st.session_state["use_demo_mode"] = False
                st.session_state["farm_profile"].update(
                    {
                        "latitude": sel["lat"],
                        "longitude": sel["lon"],
                        "gps_accuracy_m": None,
                        "location_source": "Manual Search",
                        "location_status": DATA_STATUS["FARMER_ENTERED"],
                        "state": geo.get("state", ""),
                        "district": geo.get("district", ""),
                        "taluka": geo.get("taluka", ""),
                    }
                )
                _sync_live_apis(sel["lat"], sel["lon"])
                st.rerun()

        st.markdown("---")
        st.subheader("2. Farm Details & Area")
        farm_name = st.text_input("Farm Name", value=farm.get("farm_name", "My Sesame Farm"))
        manual_lat = st.number_input("Latitude", value=cur_lat, format="%.5f")
        manual_lon = st.number_input("Longitude", value=cur_lon, format="%.5f")

        if st.button("Use Entered Coordinates & Fetch Live Data", use_container_width=True):
            valid, msg = validate_coordinates(manual_lat, manual_lon)
            if not valid:
                st.error(msg)
            else:
                geo = reverse_geocode(manual_lat, manual_lon)
                st.session_state["use_demo_mode"] = False
                st.session_state["farm_profile"].update(
                    {
                        "farm_name": farm_name,
                        "latitude": manual_lat,
                        "longitude": manual_lon,
                        "gps_accuracy_m": None,
                        "location_source": "Manual Coordinates",
                        "location_status": DATA_STATUS["FARMER_ENTERED"],
                        "state": geo.get("state", ""),
                        "district": geo.get("district", ""),
                        "taluka": geo.get("taluka", ""),
                    }
                )
                _sync_live_apis(manual_lat, manual_lon)
                st.rerun()

        gps_acc = farm.get("gps_accuracy_m")
        gps_acc_str = f"±{gps_acc:.0f} m" if gps_acc else "Not applicable (manual/demo)"
        st.info(
            f"**Resolved Location:** {farm.get('taluka', '—')}, {farm.get('district', '—')}, {farm.get('state', '—')}\n\n"
            f"**GPS Accuracy:** {gps_acc_str}\n\n"
            f"**Boundary Area:** {farm.get('area_ha', 0):.4f} ha ({farm.get('area_acres', 0):.4f} acres · {farm.get('area_sqm', 0):,.1f} m²)"
        )

    with col_right:
        st.subheader("Interactive Farm Map & Polygon Boundary Tool")
        st.caption(
            "Use the polygon/rectangle tool on the left of the map to draw your exact farmland boundary, "
            "or click anywhere on the map to move the farm point."
        )
        m = build_farm_map(
            cur_lat,
            cur_lon,
            zoom=14,
            existing_geojson=farm.get("boundary_geojson"),
            enable_draw=True,
        )
        map_out = st_folium(m, height=520, width=None, key="farm_boundary_map")

        # Handle drawn polygon from Folium Draw plugin
        if map_out and map_out.get("last_active_drawing"):
            drawing = map_out["last_active_drawing"]
            geom_type = drawing.get("geometry", {}).get("type")
            if geom_type in {"Polygon", "MultiPolygon"}:
                is_valid, msg = validate_polygon_geojson(drawing)
                if is_valid:
                    areas = calculate_polygon_area(drawing)
                    st.session_state["farm_profile"].update(
                        {
                            "boundary_geojson": drawing,
                            "area_sqm": areas["area_sqm"],
                            "area_ha": areas["area_ha"],
                            "area_acres": areas["area_acres"],
                        }
                    )
                    st.success(
                        f"Polygon boundary captured: **{areas['area_ha']:.4f} ha** "
                        f"({areas['area_acres']:.4f} acres / {areas['area_sqm']:,.0f} m²)"
                    )
                else:
                    st.error(msg)
            elif geom_type == "Point":
                coords = drawing["geometry"]["coordinates"]
                st.info(f"Marker placed at Lat {coords[1]:.5f}, Lon {coords[0]:.5f}. Click 'Apply Marker' below if you want to move the farm here.")
                if st.button("Apply Marker as Farm Point"):
                    geo = reverse_geocode(coords[1], coords[0])
                    st.session_state["use_demo_mode"] = False
                    st.session_state["farm_profile"].update(
                        {
                            "latitude": coords[1],
                            "longitude": coords[0],
                            "location_source": "Map Marker",
                            "location_status": DATA_STATUS["FARMER_ENTERED"],
                            "state": geo.get("state", ""),
                            "district": geo.get("district", ""),
                            "taluka": geo.get("taluka", ""),
                        }
                    )
                    _sync_live_apis(coords[1], coords[0])
                    st.rerun()

        b1, b2 = st.columns(2)
        with b1:
            if st.button("💾 Save Farm & Boundary to Database", type="primary", use_container_width=True):
                fp = st.session_state["farm_profile"]
                fid = save_farm(
                    farm_name=farm_name,
                    latitude=fp["latitude"],
                    longitude=fp["longitude"],
                    gps_accuracy_m=fp.get("gps_accuracy_m"),
                    location_source=fp.get("location_source", "Manual"),
                    state=fp.get("state", ""),
                    district=fp.get("district", ""),
                    taluka=fp.get("taluka", ""),
                    area_sqm=fp.get("area_sqm"),
                    area_ha=fp.get("area_ha"),
                    area_acres=fp.get("area_acres"),
                    boundary_geojson=fp.get("boundary_geojson"),
                )
                if fid:
                    st.session_state["farm_profile"]["farm_id"] = fid
                    st.success(f"Farm '{farm_name}' saved (ID #{fid}).")
                else:
                    st.error("Could not save farm to database.")
        with b2:
            if st.button("🗑️ Clear Drawn Boundary", use_container_width=True):
                st.session_state["farm_profile"]["boundary_geojson"] = None
                st.rerun()
