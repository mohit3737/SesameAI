"""
Guided 6-Step Farmer Wizard & Welcome Screen for SesameAI.
Designed so a first-time farmer with no technical background can complete
location, soil, weather, farming inputs, and sesame prediction effortlessly.
"""
from __future__ import annotations

from datetime import date
import streamlit as st
from streamlit_folium import st_folium

from components.maps import build_farm_map
from components.metric_cards import render_kpi_card
from config import (
    DATA_STATUS,
    IRRIGATION_TYPES,
    PREVIOUS_CROPS,
    SESAME_VARIETIES,
)
from ml.predict import run_sesame_prediction
from pages.reports import _generate_pdf_bytes
from services.climate_service import fetch_nasa_power_climate
from services.database_service import get_saved_farms, save_farm, save_prediction_record
from services.geocoding_service import reverse_geocode, search_location
from services.gps_service import consume_gps_query_params, render_browser_gps_button
from services.soil_service import fetch_soilgrids_profile
from services.weather_service import fetch_open_meteo_weather
from utils.calculations import (
    acres_to_hectares,
    calculate_polygon_area,
    classify_moisture_status,
    hectares_to_acres,
    infer_sesame_season,
)
from utils.helpers import format_value, utc_now_iso
from utils.i18n import t
from utils.validators import validate_coordinates, validate_polygon_geojson


def _auto_fetch_farm_environment(lat: float, lon: float, season: str = "Kharif") -> None:
    """Automatically fetch weather, soil, moisture, and historical climate once per coordinate."""
    coord_key = f"{lat:.4f},{lon:.4f},{season}"
    if st.session_state.get("wizard_synced_coord") == coord_key:
        return

    with st.spinner("Automatically retrieving weather, soil estimates, and historical climate for your farm..."):
        w_res = fetch_open_meteo_weather(lat, lon)
        if w_res.get("ok"):
            st.session_state["weather_data"] = {
                **w_res["current"],
                "status": w_res["status"],
                "source": w_res["source"],
                "retrieved_at": w_res["retrieved_at"],
            }
            st.session_state["weather_daily_series"] = w_res["daily_series"]
            st.session_state["moisture_data"] = {
                **w_res["modelled_moisture"],
                "status": DATA_STATUS["MODELLED"],
            }

        s_res = fetch_soilgrids_profile(lat, lon)
        if s_res.get("ok"):
            # Preserve any farmer-entered lab values if already entered
            if st.session_state.get("soil_data", {}).get("status") != DATA_STATUS["FARMER_ENTERED"]:
                st.session_state["soil_data"] = {
                    **s_res["properties"],
                    "status": DATA_STATUS["MODELLED"],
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

    st.session_state["wizard_synced_coord"] = coord_key


def _render_welcome() -> None:
    """Render the friendly first-time welcome screen."""
    lang_col1, lang_col2 = st.columns([4, 1])
    with lang_col2:
        lang_choice = st.selectbox(
            "Language / ભાષા",
            options=["en", "gu"],
            format_func=lambda x: "English" if x == "en" else "ગુજરાતી (Gujarati)",
            index=0 if st.session_state.get("lang", "en") == "en" else 1,
            key="welcome_lang_select",
        )
        if lang_choice != st.session_state.get("lang", "en"):
            st.session_state["lang"] = lang_choice
            st.rerun()

    st.markdown(
        f"""
        <div class="sesame-hero" style="padding:2.4rem 2.2rem;text-align:left;">
            <h1 style="font-size:2.1rem;margin-bottom:0.6rem;">{t('welcome_title')}</h1>
            <p style="font-size:1.08rem;max-width:720px;line-height:1.6;">{t('welcome_subtitle')}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns([2, 2, 1.5])
    with c1:
        if st.button(f"🚀 {t('start_btn')}", type="primary", use_container_width=True):
            st.session_state["wizard_step"] = 1
            st.session_state["wizard_prediction"] = None
            st.rerun()
    with c2:
        if st.button(f"📊 {t('explore_dash')}", use_container_width=True):
            st.session_state["active_page"] = "Dashboard"
            st.rerun()

    # Continue previously saved analysis if farms exist in DB
    saved_farms = get_saved_farms(limit=5)
    if saved_farms:
        st.markdown("---")
        st.subheader(f"📂 {t('continue_btn')}")
        selected_id = st.selectbox(
            "Select a previously saved farm",
            options=[f["id"] for f in saved_farms],
            format_func=lambda fid: next(
                f"{f['farm_name']} — {f['district'] or 'Unknown District'}, {f['state'] or ''} ({f['area_ha'] or 0:.2f} ha)"
                for f in saved_farms
                if f["id"] == fid
            ),
        )
        if st.button("Load Saved Farm & Continue", use_container_width=False):
            chosen = next(f for f in saved_farms if f["id"] == selected_id)
            st.session_state["use_demo_mode"] = False
            st.session_state["farm_profile"].update(
                {
                    "farm_id": chosen["id"],
                    "farm_name": chosen["farm_name"],
                    "latitude": chosen["latitude"],
                    "longitude": chosen["longitude"],
                    "gps_accuracy_m": chosen.get("gps_accuracy_m"),
                    "location_source": chosen.get("location_source", "Saved Farm"),
                    "location_status": DATA_STATUS["FARMER_ENTERED"],
                    "state": chosen.get("state", ""),
                    "district": chosen.get("district", ""),
                    "taluka": chosen.get("taluka", ""),
                    "area_ha": chosen.get("area_ha") or 1.0,
                    "area_acres": chosen.get("area_acres") or hectares_to_acres(chosen.get("area_ha") or 1.0),
                    "area_sqm": chosen.get("area_sqm") or 10000.0,
                }
            )
            st.session_state["wizard_step"] = 2
            st.rerun()


def _render_step_1() -> None:
    st.subheader(t("step1_title"))
    st.caption("Tell us a name for your plot so we can save your report and predictions.")

    farm = st.session_state["farm_profile"]
    farmer_name = st.text_input(
        "Farmer Name (Optional)",
        value=st.session_state.get("farmer_name", ""),
        placeholder="e.g., Rameshbhai Patel",
        help="Optional. Printed on your downloadable PDF farm report.",
    )
    farm_name = st.text_input(
        "Farm / Plot Name",
        value=farm.get("farm_name", "My Sesame Plot"),
        placeholder="e.g., North Well Plot / Vadi 1",
        help="Example: 'Gondal Road Plot'. Any name that helps you recognize this field.",
    )
    unit = st.radio(
        "Preferred Land Area Unit",
        options=["hectares", "acres"],
        horizontal=True,
        index=0 if st.session_state.get("preferred_unit", "hectares") == "hectares" else 1,
        help="1 Hectare = 2.47 Acres. You can draw your exact field on the map in Step 2.",
    )
    st.session_state["preferred_unit"] = unit

    approx_area = st.number_input(
        f"Approximate Farm Area ({unit}) — optional if you will draw on map in Step 2",
        min_value=0.05,
        max_value=5000.0,
        value=float(farm.get("area_ha", 2.0)) if unit == "hectares" else float(farm.get("area_acres", 4.94)),
        step=0.1,
        help="Example: 2.0 hectares (approx. 5 acres). Where to find: Land record (7/12 extract).",
    )

    col_b, col_c = st.columns([1, 1])
    with col_b:
        if st.button(t("back"), use_container_width=True):
            st.session_state["wizard_step"] = 0
            st.rerun()
    with col_c:
        if st.button(t("continue"), type="primary", use_container_width=True):
            st.session_state["farmer_name"] = farmer_name.strip()
            st.session_state["farm_profile"]["farm_name"] = farm_name.strip() or "My Sesame Plot"
            if unit == "hectares":
                st.session_state["farm_profile"]["area_ha"] = round(approx_area, 4)
                st.session_state["farm_profile"]["area_acres"] = hectares_to_acres(approx_area)
                st.session_state["farm_profile"]["area_sqm"] = round(approx_area * 10000.0, 2)
            else:
                ha = acres_to_hectares(approx_area)
                st.session_state["farm_profile"]["area_ha"] = ha
                st.session_state["farm_profile"]["area_acres"] = round(approx_area, 4)
                st.session_state["farm_profile"]["area_sqm"] = round(ha * 10000.0, 2)
            st.session_state["wizard_step"] = 2
            st.rerun()


def _render_step_2() -> None:
    st.subheader(t("step2_title"))
    st.caption(
        "Click 'Get My Current Location' to use your phone/device GPS, search your village name, "
        "or draw your farm boundary on the map to auto-calculate exact area."
    )

    # Consume browser GPS callback if triggered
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
            _auto_fetch_farm_environment(lat, lon)
            st.success(f"GPS location captured: {lat:.5f}, {lon:.5f} (±{acc:.0f} m)")

    farm = st.session_state["farm_profile"]
    cur_lat = float(farm.get("latitude", 22.05))
    cur_lon = float(farm.get("longitude", 70.80))

    c_left, c_right = st.columns([1, 1.8])
    with c_left:
        render_browser_gps_button()
        st.markdown("**Or Search Your Village / Taluka / District**")
        q = st.text_input("Place name", placeholder="e.g., Gondal, Rajkot, Gujarat", key="wiz_place_q")
        if st.button("🔍 Find Place", use_container_width=True) and q.strip():
            hits = search_location(q)
            st.session_state["wiz_search_hits"] = hits
            if not hits:
                st.warning("No matching place found. Try entering district + state.")

        hits = st.session_state.get("wiz_search_hits", [])
        if hits:
            idx = st.selectbox("Choose matching place", range(len(hits)), format_func=lambda i: hits[i]["display_name"][:65])
            if st.button("Use This Place", type="primary", use_container_width=True):
                sel = hits[idx]
                geo = reverse_geocode(sel["lat"], sel["lon"])
                st.session_state["use_demo_mode"] = False
                st.session_state["farm_profile"].update(
                    {
                        "latitude": sel["lat"],
                        "longitude": sel["lon"],
                        "gps_accuracy_m": None,
                        "location_source": "Village/Place Search",
                        "location_status": DATA_STATUS["FARMER_ENTERED"],
                        "state": geo.get("state", ""),
                        "district": geo.get("district", ""),
                        "taluka": geo.get("taluka", ""),
                    }
                )
                _auto_fetch_farm_environment(sel["lat"], sel["lon"])
                st.rerun()

        st.info(
            f"**Location:** {farm.get('taluka', '—')}, {farm.get('district', '—')}, {farm.get('state', '—')}\n\n"
            f"**Area:** {farm.get('area_ha', 0):.3f} ha ({farm.get('area_acres', 0):.3f} acres)"
        )

    with c_right:
        m = build_farm_map(cur_lat, cur_lon, zoom=14, existing_geojson=farm.get("boundary_geojson"), enable_draw=True)
        map_out = st_folium(m, height=420, width=None, key="wizard_farm_map")
        if map_out and map_out.get("last_active_drawing"):
            drawing = map_out["last_active_drawing"]
            gtype = drawing.get("geometry", {}).get("type")
            if gtype in {"Polygon", "MultiPolygon"}:
                ok_poly, msg = validate_polygon_geojson(drawing)
                if ok_poly:
                    areas = calculate_polygon_area(drawing)
                    st.session_state["farm_profile"].update(
                        {
                            "boundary_geojson": drawing,
                            "area_sqm": areas["area_sqm"],
                            "area_ha": areas["area_ha"],
                            "area_acres": areas["area_acres"],
                        }
                    )
                    st.success(f"Boundary area calculated: {areas['area_ha']:.3f} ha ({areas['area_acres']:.3f} acres)")
                else:
                    st.error(msg)

    col_b, col_c = st.columns([1, 1])
    with col_b:
        if st.button(t("back"), use_container_width=True):
            st.session_state["wizard_step"] = 1
            st.rerun()
    with col_c:
        if st.button(t("continue"), type="primary", use_container_width=True):
            st.session_state["use_demo_mode"] = False
            _auto_fetch_farm_environment(
                float(st.session_state["farm_profile"]["latitude"]),
                float(st.session_state["farm_profile"]["longitude"]),
            )
            st.session_state["wizard_step"] = 3
            st.rerun()


def _render_step_3() -> None:
    st.subheader(t("step3_title"))
    st.caption(
        "We automatically retrieved satellite/gridded soil estimates for your location. "
        "If you have a Soil Health Card (જમીન આરોગ્ય કાર્ડ), you can enter or upload it below; otherwise choose 'I don't know'."
    )

    soil = st.session_state.get("soil_data", {})
    status = soil.get("status", DATA_STATUS["UNAVAILABLE"])

    k1, k2, k3 = st.columns(3)
    with k1:
        render_kpi_card("Soil pH", format_value(soil.get("soil_ph"), "", 2), "Preferred: 5.5 – 8.0", status)
    with k2:
        render_kpi_card("Organic Carbon", format_value(soil.get("soil_organic_carbon_pct"), "%", 2), "Soil fertility indicator", status)
    with k3:
        tex = str(soil.get("soil_texture_class", "Unavailable")).replace("_", " ")
        render_kpi_card("Soil Texture", tex, "Affects drainage & water retention", status)

    st.file_uploader(
        "📄 Upload Soil Health Card Photo or PDF (Optional — for your reference)",
        type=["png", "jpg", "jpeg", "pdf"],
        help="Where to find: Issued by your state agriculture department / Krishi Vigyan Kendra.",
    )

    st.markdown("#### Optional Soil Test Details (Select 'I don't know' if unavailable)")
    c1, c2 = st.columns(2)
    with c1:
        ph_idk = st.checkbox("I don't know Soil pH (use satellite estimate if available)", value=False)
        if ph_idk:
            ph_val = soil.get("soil_ph")  # keeps modelled estimate or None
        else:
            ph_val = st.number_input(
                "Soil pH (Unit: pH, 0–14)",
                min_value=3.5,
                max_value=10.0,
                value=float(soil.get("soil_ph") or 7.2),
                step=0.1,
                help="Example: 7.2. Measures soil acidity/alkalinity. Found on your Soil Health Card.",
            )

    with c2:
        oc_idk = st.checkbox("I don't know Organic Carbon (%)", value=False)
        if oc_idk:
            oc_val = soil.get("soil_organic_carbon_pct")
        else:
            oc_val = st.number_input(
                "Organic Carbon (Unit: %)",
                min_value=0.05,
                max_value=5.0,
                value=float(soil.get("soil_organic_carbon_pct") or 0.55),
                step=0.05,
                help="Example: 0.55%. Shows organic matter in soil. Found on your Soil Health Card.",
            )

    col_b, col_c = st.columns([1, 1])
    with col_b:
        if st.button(t("back"), use_container_width=True):
            st.session_state["wizard_step"] = 2
            st.rerun()
    with col_c:
        if st.button(t("continue"), type="primary", use_container_width=True):
            if not ph_idk or not oc_idk:
                st.session_state["soil_data"]["soil_ph"] = ph_val
                st.session_state["soil_data"]["soil_organic_carbon_pct"] = oc_val
                if not ph_idk and not oc_idk:
                    st.session_state["soil_data"]["status"] = DATA_STATUS["FARMER_ENTERED"]
                    st.session_state["soil_data"]["source"] = "Farmer Soil Health Card / Manual Entry"
                    st.session_state["soil_data"]["retrieved_at"] = utc_now_iso()
            st.session_state["wizard_step"] = 4
            st.rerun()


def _render_step_4() -> None:
    st.subheader(t("step4_title"))
    st.caption("Weather, 14-day forecast, historical climate, and modelled soil moisture are retrieved automatically.")

    farm = st.session_state["farm_profile"]
    _auto_fetch_farm_environment(float(farm["latitude"]), float(farm["longitude"]))

    weather = st.session_state.get("weather_data", {})
    moisture = st.session_state.get("moisture_data", {})
    climate = st.session_state.get("climate_data", {})

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Current Temp", format_value(weather.get("current_temperature_c"), "°C", 1), "Live Open-Meteo", weather.get("status", DATA_STATUS["UNAVAILABLE"]))
    with k2:
        render_kpi_card("7-Day Fcst Rain", format_value(weather.get("forecast_next_7d_rainfall_mm"), "mm", 1), "Expected rain next 7 days", weather.get("status", DATA_STATUS["UNAVAILABLE"]))
    with k3:
        m_top = moisture.get("soil_moisture_0_10cm_pct_vwc")
        m_cls, _ = classify_moisture_status(m_top)
        render_kpi_card("Topsoil Moisture", format_value(m_top, "% VWC", 1), f"Status: {m_cls}", moisture.get("status", DATA_STATUS["MODELLED"]))
    with k4:
        render_kpi_card("Seasonal Rain Normal", format_value(climate.get("historical_season_rainfall_normal_mm"), "mm", 0), "NASA POWER History", climate.get("status", DATA_STATUS["UNAVAILABLE"]))

    st.markdown("#### Optional: Field Soil Moisture Observation")
    m_choice = st.radio(
        "Do you have a soil moisture sensor or manual feel observation?",
        [t("idk_option") + " (use modelled estimate)", "Soil feels Dry", "Soil feels Adequate / Moist", "Soil feels Wet"],
        horizontal=True,
    )
    if m_choice == "Soil feels Dry":
        st.session_state["moisture_data"]["soil_moisture_0_10cm_pct_vwc"] = 9.0
        st.session_state["moisture_data"]["status"] = DATA_STATUS["FARMER_ENTERED"]
    elif m_choice == "Soil feels Adequate / Moist":
        st.session_state["moisture_data"]["soil_moisture_0_10cm_pct_vwc"] = 17.5
        st.session_state["moisture_data"]["status"] = DATA_STATUS["FARMER_ENTERED"]
    elif m_choice == "Soil feels Wet":
        st.session_state["moisture_data"]["soil_moisture_0_10cm_pct_vwc"] = 30.0
        st.session_state["moisture_data"]["status"] = DATA_STATUS["FARMER_ENTERED"]

    col_b, col_c = st.columns([1, 1])
    with col_b:
        if st.button(t("back"), use_container_width=True):
            st.session_state["wizard_step"] = 3
            st.rerun()
    with col_c:
        if st.button(t("continue"), type="primary", use_container_width=True):
            st.session_state["wizard_step"] = 5
            st.rerun()


def _fertilizer_input_block(label: str, key_prefix: str, example_kg_ha: float) -> float | None:
    """Render a 3-way fertilizer input: I know quantity / I don't know / I did not apply it."""
    mode = st.radio(
        f"{label} (kg/ha)",
        options=[t("idk_option"), t("not_applied_option"), t("know_qty_option")],
        horizontal=True,
        key=f"{key_prefix}_mode",
        help=f"Example: {example_kg_ha} kg/ha. Check your urea/DAP/MOP bag weight ÷ farm area in hectares.",
    )
    if mode == t("idk_option"):
        return None
    if mode == t("not_applied_option"):
        return 0.0
    return st.number_input(
        f"Enter {label} quantity (kg/ha)",
        min_value=0.0,
        max_value=300.0,
        value=example_kg_ha,
        step=5.0,
        key=f"{key_prefix}_val",
    )


def _render_step_5() -> None:
    st.subheader(t("step5_title"))
    st.caption("Share your planned sesame variety, sowing date, irrigation, and fertilizer practices. Select 'I don't know' for anything you are unsure about.")

    c1, c2 = st.columns(2)
    with c1:
        variety = st.selectbox(
            "Sesame Variety",
            options=["I don't know / Local variety"] + SESAME_VARIETIES,
            help="Example: GT-2, GT-4, RT-127. Found on your seed packet.",
        )
        sowing_date = st.date_input(
            "Planned Sowing Date",
            value=date.today(),
            help="Example: Mid-July for Kharif, February for Summer sesame.",
        )
        irrigation_type = st.selectbox(
            "Irrigation Availability",
            options=IRRIGATION_TYPES,
            help="Rainfed = only rain; Supplemental = 1-2 backup waterings; Irrigated = regular borewell/canal.",
        )
        seed_idk = st.checkbox("I don't know my Seed Rate (kg/ha)", value=False)
        seed_rate = None if seed_idk else st.number_input(
            "Seed Rate (kg/ha)",
            min_value=1.0,
            max_value=20.0,
            value=4.5,
            step=0.5,
            help="Example: 4.5 kg/ha (recommended for sesame line sowing).",
        )

    with c2:
        prev_crop = st.selectbox(
            "Previous Crop Grown on This Plot",
            options=["I don't know"] + PREVIOUS_CROPS,
            help="Example: Groundnut, Cotton, Wheat, or Fallow.",
        )
        n_app = _fertilizer_input_block("Nitrogen (N / Urea)", "wiz_n", 45.0)
        p_app = _fertilizer_input_block("Phosphorus (P / DAP)", "wiz_p", 25.0)
        k_app = _fertilizer_input_block("Potassium (K / MOP)", "wiz_k", 20.0)

    col_b, col_c = st.columns([1, 1])
    with col_b:
        if st.button(t("back"), use_container_width=True):
            st.session_state["wizard_step"] = 4
            st.rerun()
    with col_c:
        if st.button(t("continue"), type="primary", use_container_width=True):
            season = infer_sesame_season(sowing_date.month)
            st.session_state["farming_inputs"].update(
                {
                    "sesame_variety": "Local_unverified_variety" if "don't know" in variety else variety,
                    "planned_sowing_month": sowing_date.month,
                    "planned_sowing_date": sowing_date.isoformat(),
                    "season": season,
                    "irrigation_type": irrigation_type,
                    "irrigation_events_planned": 0 if irrigation_type == "Rainfed" else 2,
                    "seed_rate_kg_ha": seed_rate,
                    "nitrogen_applied_kg_ha": n_app,
                    "phosphorus_applied_kg_ha": p_app,
                    "potassium_applied_kg_ha": k_app,
                    "previous_crop": "Fallow" if prev_crop == "I don't know" else prev_crop,
                }
            )
            st.session_state["wizard_step"] = 6
            st.rerun()


def _render_step_6() -> None:
    st.subheader(t("step6_title"))
    st.caption("Review your farm summary below. You can edit any step or click Generate Prediction.")

    farm = st.session_state["farm_profile"]
    soil = st.session_state["soil_data"]
    weather = st.session_state["weather_data"]
    moisture = st.session_state["moisture_data"]
    climate = st.session_state["climate_data"]
    farming = st.session_state["farming_inputs"]

    r1, r2, r3 = st.columns(3)
    with r1:
        st.markdown("**1–2. Farm & Location**")
        st.write(f"• Name: {farm.get('farm_name')}")
        st.write(f"• Place: {farm.get('district', '—')}, {farm.get('state', '—')}")
        st.write(f"• Area: {farm.get('area_ha', 0):.2f} ha ({farm.get('area_acres', 0):.2f} ac)")
        if st.button("Edit Location", key="edit_s2"):
            st.session_state["wizard_step"] = 2
            st.rerun()
    with r2:
        st.markdown("**3–4. Soil & Weather**")
        st.write(f"• Soil pH: {format_value(soil.get('soil_ph'), '', 2)} ({soil.get('status')})")
        st.write(f"• Temp: {format_value(weather.get('current_temperature_c'), '°C', 1)} ({weather.get('status')})")
        st.write(f"• Moisture: {format_value(moisture.get('soil_moisture_0_10cm_pct_vwc'), '% VWC', 1)}")
        if st.button("Edit Soil", key="edit_s3"):
            st.session_state["wizard_step"] = 3
            st.rerun()
    with r3:
        st.markdown("**5. Farming Practices**")
        st.write(f"• Variety: {farming.get('sesame_variety')}")
        st.write(f"• Season: {farming.get('season')} (Month {farming.get('planned_sowing_month')})")
        st.write(f"• Irrigation: {farming.get('irrigation_type')}")
        if st.button("Edit Practices", key="edit_s5"):
            st.session_state["wizard_step"] = 5
            st.rerun()

    st.markdown("---")
    if st.button(t("predict_btn"), type="primary", use_container_width=True):
        features = {
            "state": farm.get("state") or "Gujarat",
            "season": farming.get("season", "Kharif"),
            "planned_sowing_month": farming.get("planned_sowing_month", 7),
            "irrigation_type": farming.get("irrigation_type", "Supplemental"),
            "irrigation_events_planned": farming.get("irrigation_events_planned", 1),
            "sesame_variety_group": farming.get("sesame_variety_group", "Improved_white_or_brown_seed"),
            "seed_rate_kg_ha": farming.get("seed_rate_kg_ha"),
            "nitrogen_applied_kg_ha": farming.get("nitrogen_applied_kg_ha"),
            "phosphorus_applied_kg_ha": farming.get("phosphorus_applied_kg_ha"),
            "potassium_applied_kg_ha": farming.get("potassium_applied_kg_ha"),
            "previous_crop": farming.get("previous_crop", "Fallow"),
            **{k: v for k, v in soil.items() if isinstance(v, (int, float, str))},
            **{k: v for k, v in weather.items() if isinstance(v, (int, float))},
            **{k: v for k, v in moisture.items() if isinstance(v, (int, float))},
            **{k: v for k, v in climate.items() if isinstance(v, (int, float))},
        }
        res = run_sesame_prediction(features=features, farm_area_ha=float(farm.get("area_ha", 1.0)), prediction_stage="Pre-sowing")
        if res.get("ok"):
            st.session_state["last_prediction"] = res
            st.session_state["wizard_prediction"] = res
            fid = save_farm(
                farm_name=farm.get("farm_name", "My Sesame Plot"),
                latitude=float(farm["latitude"]),
                longitude=float(farm["longitude"]),
                gps_accuracy_m=farm.get("gps_accuracy_m"),
                location_source=farm.get("location_source", "Manual"),
                state=farm.get("state", ""),
                district=farm.get("district", ""),
                taluka=farm.get("taluka", ""),
                area_sqm=farm.get("area_sqm"),
                area_ha=farm.get("area_ha"),
                area_acres=farm.get("area_acres"),
                boundary_geojson=farm.get("boundary_geojson"),
            )
            save_prediction_record(
                {
                    "farm_id": fid,
                    "farm_name": farm.get("farm_name", "My Sesame Plot"),
                    "latitude": farm.get("latitude"),
                    "longitude": farm.get("longitude"),
                    "state": farm.get("state", ""),
                    "district": farm.get("district", ""),
                    "area_ha": farm.get("area_ha", 1.0),
                    "prediction_stage": "Pre-sowing",
                    "season": farming.get("season", "Kharif"),
                    "sesame_variety": farming.get("sesame_variety", ""),
                    "suitability_class": res["suitability_class"],
                    "suitability_confidence": res.get("suitability_confidence_pct"),
                    "predicted_yield_kg_ha": res["predicted_yield_kg_ha"],
                    "yield_lower_kg_ha": res["yield_lower_kg_ha"],
                    "yield_upper_kg_ha": res["yield_upper_kg_ha"],
                    "predicted_production_kg": res["production_kg"],
                    "weather_risk_level": res["weather_risk"]["level"],
                    "model_version": res["model_version"],
                    "is_demo_data": st.session_state.get("use_demo_mode", False),
                }
            )
        else:
            st.error(res.get("error", "Prediction failed."))

    res = st.session_state.get("wizard_prediction")
    if res and res.get("ok"):
        st.success("Your SesameAI farm prediction is ready!")
        badge = DATA_STATUS["DEMO"]
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            render_kpi_card(t("suitability_label"), res["suitability_class"], "Based on soil & climate", badge)
        with k2:
            render_kpi_card(t("yield_label"), f"{res['predicted_yield_kg_ha']:,.1f} kg/ha", f"Range: {res['yield_lower_kg_ha']:,.0f}–{res['yield_upper_kg_ha']:,.0f}", badge)
        with k3:
            render_kpi_card(t("production_label"), f"{res['production_kg']:,.0f} kg", f"{res['production_quintals']:,.1f} quintals", badge)
        with k4:
            render_kpi_card(t("risk_label"), res["weather_risk"]["level"], "Weather & moisture check", badge)

        st.markdown("#### What This Means in Simple Terms")
        for p in res.get("positive_factors", []):
            st.success(f"✔ {p}")
        for s in res.get("suggestions", []):
            st.warning(f"💡 Tip: {s}")
        for r in res["weather_risk"]["reasons"]:
            st.info(f"🌦️ {r}")

        a1, a2, a3 = st.columns(3)
        with a1:
            pdf_bytes = _generate_pdf_bytes(farm, soil, weather, moisture, res, st.session_state.get("use_demo_mode", False))
            st.download_button("📄 Download PDF Report", data=pdf_bytes, file_name="SesameAI_Farm_Report.pdf", mime="application/pdf", use_container_width=True)
        with a2:
            if st.button("📊 Open Full Dashboard", use_container_width=True):
                st.session_state["active_page"] = "Dashboard"
                st.rerun()
        with a3:
            if st.button("🔄 Start Another Farm", use_container_width=True):
                st.session_state["wizard_step"] = 1
                st.session_state["wizard_prediction"] = None
                st.rerun()


def render() -> None:
    step = st.session_state.get("wizard_step", 0)
    if step == 0:
        _render_welcome()
        return

    st.progress(step / 6.0, text=t("step_of", step=step))
    dispatch = {
        1: _render_step_1,
        2: _render_step_2,
        3: _render_step_3,
        4: _render_step_4,
        5: _render_step_5,
        6: _render_step_6,
    }
    dispatch.get(step, _render_step_1)()
