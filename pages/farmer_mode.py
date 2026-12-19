"""
Farmer Mode — Low-Literacy, Voice-Guided, One-Question-at-a-Time Experience for SesameAI.
Default experience for ordinary farmers in Gujarati (ગુજરાતી), Hindi (हिंदी), or English.
Preserves all underlying ML models, APIs, and database logic.
"""
from __future__ import annotations

import streamlit as st
from streamlit_folium import st_folium

from components.maps import build_farm_map
from components.metric_cards import render_kpi_card
from components.voice import render_optional_voice_input, render_speaker_button
from config import DATA_STATUS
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
    hectares_to_acres,
    infer_sesame_season,
)
from translations import LANG_OPTIONS, get_language, set_language, t
from utils.validators import validate_coordinates, validate_polygon_geojson

_FRIENDLY_VARIETIES = [
    ("GT-2 (ગુજરાત તલ-૨)", "GT-2 (Gujarat Til-2)"),
    ("GT-3 (ગુજરાત તલ-૩)", "GT-3 (Gujarat Til-3)"),
    ("GT-4 (ગુજરાત તલ-૪)", "GT-4 (Gujarat Til-4)"),
    ("GT-5 (ગુજરાત તલ-૫)", "GT-5 (Gujarat Til-5)"),
    ("RT-127", "RT-127"),
    ("RT-346", "RT-346"),
    ("TKG-22", "TKG-22"),
    ("Phule Til-1", "Phule Til-1"),
]

_MONTH_CHOICES = [
    (6, "જૂન (ચોમાસું / Kharif) — June"),
    (7, "જુલાઈ (ચોમાસું / Kharif) — July"),
    (8, "ઓગસ્ટ (મોડું ચોમાસું) — August"),
    (10, "ઓક્ટોબર (શિયાળુ / Rabi) — October"),
    (2, "ફેબ્રુઆરી (ઉનાળુ / Summer) — February"),
    (3, "માર્ચ (ઉનાળુ / Summer) — March"),
]

_FERTILIZER_COMPOSITIONS = {
    "Urea (યુરિયા - 46% N)": (0.46, 0.0, 0.0),
    "DAP (ડીએપી - 18% N, 46% P)": (0.18, 0.46, 0.0),
    "SSP (સિંગલ સુપર ફોસ્ફેટ - 16% P)": (0.0, 0.16, 0.0),
    "MOP (પોટાશ - 60% K)": (0.0, 0.0, 0.60),
    "NPK 19-19-19": (0.19, 0.19, 0.19),
    "Organic / Desi Khatar (દેશી ખાતર)": None,
    "Other / Not Sure (અન્ય / ખબર નથી)": None,
}


def _auto_collect_environment(lat: float, lon: float, season: str = "Kharif") -> list[str]:
    """Silently fetch SoilGrids, Open-Meteo, and NASA POWER; return list of any unavailable APIs."""
    key = f"{lat:.4f},{lon:.4f},{season}"
    if st.session_state.get("farmer_env_synced") == key:
        return st.session_state.get("farmer_api_warnings", [])

    warnings: list[str] = []
    with st.spinner(t("fetching_env")):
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
        else:
            warnings.append("Open-Meteo weather")

        s_res = fetch_soilgrids_profile(lat, lon)
        if s_res.get("ok"):
            st.session_state["soil_data"] = {
                **s_res["properties"],
                "status": DATA_STATUS["MODELLED"],
                "source": s_res["source"],
                "retrieved_at": s_res["retrieved_at"],
            }
        else:
            warnings.append("SoilGrids soil estimate")

        c_res = fetch_nasa_power_climate(lat, lon, season=season)
        if c_res.get("ok"):
            st.session_state["climate_data"] = {
                **c_res["summary"],
                "status": c_res["status"],
                "source": c_res["source"],
                "retrieved_at": c_res["retrieved_at"],
            }
            st.session_state["climate_monthly"] = c_res["monthly_normals"]
        else:
            warnings.append("NASA POWER historical climate")

    st.session_state["farmer_env_synced"] = key
    st.session_state["farmer_api_warnings"] = warnings
    return warnings


def _render_nav_buttons(step: int, can_skip: bool = False) -> None:
    """Consistent large Previous, Skip, Save & Exit, Continue buttons."""
    st.markdown("<div style='height:1rem'></div>", unsafe_allow_html=True)
    cols = st.columns(4 if can_skip else 3)
    idx = 0
    with cols[idx]:
        if st.button(t("prev_btn"), use_container_width=True, key=f"prev_{step}"):
            st.session_state["farmer_step"] = max(0, step - 1)
            st.rerun()
    idx += 1
    if can_skip:
        with cols[idx]:
            if st.button(t("skip_btn"), use_container_width=True, key=f"skip_{step}"):
                st.session_state["farmer_step"] = step + 1
                st.rerun()
        idx += 1
    with cols[idx]:
        if st.button(t("save_exit_btn"), use_container_width=True, key=f"save_exit_{step}"):
            fp = st.session_state["farm_profile"]
            uid = st.session_state.get("auth_user", {}).get("id")
            save_farm(
                farm_name=fp.get("farm_name", "મારું ખેતર"),
                latitude=float(fp.get("latitude", 22.05)),
                longitude=float(fp.get("longitude", 70.80)),
                gps_accuracy_m=fp.get("gps_accuracy_m"),
                location_source=fp.get("location_source", "Saved Draft"),
                state=fp.get("state", ""),
                district=fp.get("district", ""),
                taluka=fp.get("taluka", ""),
                area_sqm=fp.get("area_sqm"),
                area_ha=fp.get("area_ha"),
                area_acres=fp.get("area_acres"),
                boundary_geojson=fp.get("boundary_geojson"),
                user_id=uid,
            )
            st.session_state["farmer_step"] = 0
            st.session_state["farmer_view"] = "home"
            st.success(t("saved_draft_ok"))
            st.rerun()
    idx += 1
    with cols[idx]:
        if st.button(t("next_btn"), type="primary", use_container_width=True, key=f"next_{step}"):
            st.session_state["farmer_step"] = step + 1
            st.rerun()


def _render_welcome() -> None:
    """First screen: Language selector + friendly welcome + Start + Audio Guide."""
    st.markdown(f"### 🌐 {t('choose_lang')}")
    lcols = st.columns(3)
    cur_lang = get_language()
    for i, (code, label) in enumerate(LANG_OPTIONS.items()):
        with lcols[i]:
            btn_type = "primary" if cur_lang == code else "secondary"
            if st.button(label, type=btn_type, use_container_width=True, key=f"lang_btn_{code}"):
                set_language(code, persist_db=True)
                st.rerun()

    st.markdown(
        f"""
        <div class="sesame-hero" style="padding:2.2rem 1.8rem;margin-top:0.8rem;">
            <h1 style="font-size:2.05rem;line-height:1.25;">{t('welcome_title')}</h1>
            <p style="font-size:1.12rem;line-height:1.6;margin-top:0.5rem;">{t('welcome_subtitle')}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_speaker_button(t("guide_audio_text"), lang=cur_lang, label=f"🔊 {t('listen_guide')}")

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    if st.button(f"🌱 {t('start_btn')}", type="primary", use_container_width=True, key="farmer_start_btn"):
        st.session_state["farmer_step"] = 1
        st.session_state["farmer_prediction"] = None
        st.rerun()

    # Continue previously saved analysis
    saved = get_saved_farms(limit=5)
    if saved:
        st.markdown("---")
        st.markdown(f"#### 📂 {t('continue_saved')}")
        chosen_id = st.selectbox(
            "Saved Farms",
            options=[f["id"] for f in saved],
            format_func=lambda fid: next(
                f"{f['farm_name']} — {f['district'] or ''} ({f['area_ha'] or 0:.2f} ha)"
                for f in saved
                if f["id"] == fid
            ),
            label_visibility="collapsed",
        )
        if st.button(f"▶️ {t('continue_saved')}", use_container_width=True):
            chosen = next(f for f in saved if f["id"] == chosen_id)
            st.session_state["use_demo_mode"] = False
            st.session_state["farm_profile"].update(
                {
                    "farm_id": chosen["id"],
                    "farm_name": chosen["farm_name"],
                    "latitude": chosen["latitude"],
                    "longitude": chosen["longitude"],
                    "gps_accuracy_m": chosen.get("gps_accuracy_m"),
                    "location_source": chosen.get("location_source", "Saved"),
                    "location_status": DATA_STATUS["FARMER_ENTERED"],
                    "state": chosen.get("state", ""),
                    "district": chosen.get("district", ""),
                    "taluka": chosen.get("taluka", ""),
                    "area_ha": chosen.get("area_ha") or 1.0,
                    "area_acres": chosen.get("area_acres") or hectares_to_acres(chosen.get("area_ha") or 1.0),
                    "area_sqm": chosen.get("area_sqm") or 10000.0,
                }
            )
            st.session_state["farmer_step"] = 2
            st.rerun()

    st.markdown("---")
    if st.button(f"⚙️ {t('expert_mode_btn')}", use_container_width=False):
        st.session_state["app_mode"] = "expert"
        st.session_state["active_page"] = "Dashboard"
        st.rerun()


def _render_step_1() -> None:
    """Step 1: Identify the Farm (GPS / Map / Village Name)."""
    lang = st.session_state.get("lang", "gu")
    st.markdown(f"## {t('q1_title')}")
    render_speaker_button(t("q1_title") + " " + t("q1_help"), lang=lang, label=t("listen_q"))
    st.caption(t("q1_help"))

    # Handle browser GPS callback if returned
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
            st.session_state["farmer_loc_confirmed"] = False

    method = st.radio(
        "Location Method",
        options=["gps", "map", "name"],
        format_func=lambda m: t({"gps": "q1_opt_gps", "map": "q1_opt_map", "name": "q1_opt_name"}[m]),
        label_visibility="collapsed",
    )

    farm = st.session_state["farm_profile"]
    if method == "gps":
        render_browser_gps_button()
    elif method == "name":
        render_optional_voice_input(lang=lang)
        q = st.text_input(t("q1_place_input"), placeholder=t("q1_place_ph"))
        if st.button(t("q1_search_btn"), type="primary") and q.strip():
            hits = search_location(q)
            st.session_state["farmer_loc_hits"] = hits
            if not hits:
                st.warning(t("q1_not_found"))
        hits = st.session_state.get("farmer_loc_hits", [])
        if hits:
            idx = st.selectbox(t("q1_select_hit"), range(len(hits)), format_func=lambda i: hits[i]["display_name"][:70])
            if st.button(t("q1_use_hit"), type="primary"):
                sel = hits[idx]
                geo = reverse_geocode(sel["lat"], sel["lon"])
                st.session_state["use_demo_mode"] = False
                st.session_state["farm_profile"].update(
                    {
                        "latitude": sel["lat"],
                        "longitude": sel["lon"],
                        "gps_accuracy_m": None,
                        "location_source": "Village Search",
                        "location_status": DATA_STATUS["FARMER_ENTERED"],
                        "state": geo.get("state", ""),
                        "district": geo.get("district", ""),
                        "taluka": geo.get("taluka", ""),
                    }
                )
                st.rerun()
    else:
        m = build_farm_map(float(farm.get("latitude", 22.05)), float(farm.get("longitude", 70.80)), zoom=13, enable_draw=True)
        out = st_folium(m, height=340, width=None, key="farmer_step1_map")
        if out and out.get("last_active_drawing"):
            drw = out["last_active_drawing"]
            if drw.get("geometry", {}).get("type") == "Point":
                coords = drw["geometry"]["coordinates"]
                geo = reverse_geocode(coords[1], coords[0])
                st.session_state["use_demo_mode"] = False
                st.session_state["farm_profile"].update(
                    {
                        "latitude": coords[1],
                        "longitude": coords[0],
                        "location_source": "Map Pin",
                        "location_status": DATA_STATUS["FARMER_ENTERED"],
                        "state": geo.get("state", ""),
                        "district": geo.get("district", ""),
                        "taluka": geo.get("taluka", ""),
                    }
                )

    # Confirmation card
    if not st.session_state.get("use_demo_mode", True):
        st.info(
            f"**{t('q1_confirm')}**\n\n"
            f"📍 {farm.get('taluka', '—')}, {farm.get('district', '—')}, {farm.get('state', '—')}"
        )

    _render_nav_buttons(1, can_skip=False)


def _render_step_2() -> None:
    """Step 2: Identify Farm Area (Draw on Map or Enter in Acres/Hectares)."""
    lang = st.session_state.get("lang", "gu")
    st.markdown(f"## {t('q2_title')}")
    render_speaker_button(t("q2_title") + " " + t("q2_help"), lang=lang, label=t("listen_q"))
    st.caption(t("q2_help"))

    farm = st.session_state["farm_profile"]
    method = st.radio(
        "Area Method",
        options=["manual", "map"],
        format_func=lambda m: t("q2_method_manual") if m == "manual" else t("q2_method_map"),
        horizontal=True,
        label_visibility="collapsed",
    )

    if method == "manual":
        unit = st.radio(t("q2_unit_label"), ["acres", "hectares"], format_func=lambda u: t("unit_acres") if u == "acres" else t("unit_hectares"), horizontal=True)
        val = st.number_input(
            t("q2_area_input"),
            min_value=0.1,
            max_value=5000.0,
            value=float(farm.get("area_acres", 5.0)) if unit == "acres" else float(farm.get("area_ha", 2.0)),
            step=0.25,
        )
        if unit == "acres":
            ha = acres_to_hectares(val)
            ac = round(val, 4)
        else:
            ha = round(val, 4)
            ac = hectares_to_acres(val)
        st.session_state["farm_profile"].update({"area_ha": ha, "area_acres": ac, "area_sqm": round(ha * 10000.0, 2)})
        st.success(f"✔ {ac:.2f} {t('unit_acres')} = {ha:.2f} {t('unit_hectares')}")
    else:
        st.caption(t("q2_map_hint"))
        m = build_farm_map(float(farm.get("latitude", 22.05)), float(farm.get("longitude", 70.80)), zoom=15, existing_geojson=farm.get("boundary_geojson"), enable_draw=True)
        out = st_folium(m, height=380, width=None, key="farmer_step2_map")
        if out and out.get("last_active_drawing"):
            drw = out["last_active_drawing"]
            if drw.get("geometry", {}).get("type") in {"Polygon", "MultiPolygon"}:
                ok_p, msg = validate_polygon_geojson(drw)
                if ok_p:
                    areas = calculate_polygon_area(drw)
                    st.session_state["farm_profile"].update({"boundary_geojson": drw, **areas})
                    st.success(t("q2_measured_ok", acres=areas["area_acres"], ha=areas["area_ha"]))
                else:
                    st.error(msg)

    _render_nav_buttons(2, can_skip=False)


def _render_step_3() -> None:
    """Step 3: Soil Health Card (Optional upload; never forces Soil pH/NPK/CEC)."""
    lang = st.session_state.get("lang", "gu")
    st.markdown(f"## {t('q3_title')}")
    render_speaker_button(t("q3_title") + " " + t("q3_help"), lang=lang, label=t("listen_q"))
    st.caption(t("q3_help"))

    has_card = st.radio(
        "Soil Test Report",
        options=["no", "yes"],
        format_func=lambda x: t("q3_yes") if x == "yes" else t("q3_no"),
        horizontal=True,
        label_visibility="collapsed",
    )

    if has_card == "yes":
        uploaded = st.file_uploader(
            t("q3_upload_label"),
            type=["png", "jpg", "jpeg", "pdf"],
        )
        if uploaded is not None:
            st.session_state["uploaded_shc_name"] = uploaded.name
            st.info(t("q3_upload_saved", name=uploaded.name))
    else:
        st.success(t("q3_no_worry"))

    _render_nav_buttons(3, can_skip=True)


def _render_step_4() -> None:
    """Step 4: Water and Irrigation (Simple choices + visual method icons)."""
    lang = st.session_state.get("lang", "gu")
    st.markdown(f"## {t('q4_title')}")
    render_speaker_button(t("q4_title"), lang=lang, label=t("listen_q"))

    water_opt = st.radio(
        "Water Availability",
        options=["Irrigated", "Rainfed", "Supplemental", "Unknown"],
        format_func=lambda o: {
            "Irrigated": t("q4_opt_yes"),
            "Rainfed": t("q4_opt_rain"),
            "Supplemental": t("q4_opt_some"),
            "Unknown": t("q4_opt_idk"),
        }[o],
        label_visibility="collapsed",
    )

    water_method = "Not sure"
    if water_opt in ("Irrigated", "Supplemental"):
        st.markdown(f"#### {t('q4_method_title')}")
        irr_keys = ["irr_canal", "irr_borewell", "irr_drip", "irr_sprinkler", "irr_other", "irr_notsure"]
        water_method = st.radio(
            "Irrigation Method",
            options=irr_keys,
            format_func=t,
            horizontal=True,
            label_visibility="collapsed",
        )

    st.session_state["farming_inputs"]["irrigation_type"] = "Supplemental" if water_opt == "Unknown" else water_opt
    st.session_state["farming_inputs"]["irrigation_events_planned"] = 0 if water_opt == "Rainfed" else (None if water_opt == "Unknown" else 2)
    st.session_state["farming_inputs"]["irrigation_method_label"] = water_method

    _render_nav_buttons(4, can_skip=True)


def _render_step_5() -> None:
    """Step 5: Sesame Seed Variety & Sowing Time."""
    lang = st.session_state.get("lang", "gu")
    st.markdown(f"## {t('q5_variety_q')}")
    render_speaker_button(t("q5_variety_q") + " " + t("q5_sowing_q"), lang=lang, label=t("listen_q"))

    var_labels = [t("q5_idk")] + [lbl for lbl, _ in _FRIENDLY_VARIETIES]
    var_sel = st.selectbox(t("q5_variety_q"), options=var_labels)
    if var_sel == t("q5_idk"):
        internal_var = None
    else:
        internal_var = next(val for lbl, val in _FRIENDLY_VARIETIES if lbl == var_sel)

    st.markdown(f"### {t('q5_sowing_q')}")
    month_opts = [(None, t("q5_not_decided"))] + [(m, t(f"month_{m}")) for m, _ in _MONTH_CHOICES]
    m_sel = st.selectbox(
        t("q5_sowing_q"),
        options=month_opts,
        format_func=lambda x: x[1],
    )
    if m_sel[0] is None:
        sow_month = None
        season = "Kharif"
    else:
        sow_month = m_sel[0]
        season = infer_sesame_season(sow_month)

    st.session_state["farming_inputs"]["sesame_variety"] = internal_var or "Unknown"
    st.session_state["farming_inputs"]["planned_sowing_month"] = sow_month
    st.session_state["farming_inputs"]["season"] = season

    _render_nav_buttons(5, can_skip=True)


def _render_step_6() -> None:
    """Step 6: Seed Quantity & Previous Crop."""
    lang = st.session_state.get("lang", "gu")
    st.markdown(f"## {t('q6_seed_q')}")
    render_speaker_button(t("q6_seed_q") + " " + t("q6_prev_q"), lang=lang, label=t("listen_q"))

    seed_choice = st.radio(
        "Seed Rate",
        options=["idk", "know"],
        format_func=lambda x: t("q6_seed_idk") if x == "idk" else t("q6_seed_know"),
        horizontal=True,
        label_visibility="collapsed",
    )
    seed_rate = None
    if seed_choice == "know":
        seed_rate = st.number_input(t("q6_seed_input"), min_value=1.0, max_value=20.0, value=4.5, step=0.5)

    st.markdown(f"### {t('q6_prev_q')}")
    prev_options = [
        (t("crop_groundnut"), "Groundnut"),
        (t("crop_cotton"), "Cotton"),
        (t("crop_wheat"), "Wheat"),
        (t("crop_bajra"), "Pearl Millet (Bajra)"),
        (t("crop_jowar"), "Sorghum (Jowar)"),
        (t("crop_fallow"), "Fallow"),
        (t("crop_idk"), "Unknown"),
    ]
    prev_sel = st.selectbox(t("q6_prev_q"), options=prev_options, format_func=lambda x: x[0])
    prev_val = prev_sel[1]

    st.session_state["farming_inputs"]["seed_rate_kg_ha"] = seed_rate
    st.session_state["farming_inputs"]["previous_crop"] = prev_val

    _render_nav_buttons(6, can_skip=True)


def _render_step_7() -> None:
    """Step 7: Fertilizer (Never converts Unknown into 0)."""
    lang = st.session_state.get("lang", "gu")
    st.markdown(f"## {t('q7_fert_q')}")
    render_speaker_button(t("q7_fert_q"), lang=lang, label=t("listen_q"))

    fert_status = st.radio(
        "Fertilizer Applied",
        options=["idk", "no", "not_decided", "yes"],
        format_func=lambda x: {
            "yes": t("q7_fert_yes"),
            "no": t("q7_fert_no"),
            "not_decided": t("q7_fert_not_decided"),
            "idk": t("q7_fert_idk"),
        }[x],
        horizontal=True,
        label_visibility="collapsed",
    )

    n_val, p_val, k_val = None, None, None
    if fert_status == "no":
        n_val, p_val, k_val = 0.0, 0.0, 0.0
    elif fert_status == "yes":
        fert_name = st.selectbox(t("q7_fert_name_q"), options=list(_FERTILIZER_COMPOSITIONS.keys()))
        comp = _FERTILIZER_COMPOSITIONS[fert_name]
        st.file_uploader(t("q7_fert_photo"), type=["png", "jpg", "jpeg"])
        qty_known = st.checkbox(t("q7_fert_qty_check"), value=False)
        if qty_known and comp is not None:
            total_kg_ha = st.number_input(t("q7_fert_qty_input"), min_value=1.0, max_value=400.0, value=50.0, step=5.0)
            n_val = round(total_kg_ha * comp[0], 1)
            p_val = round(total_kg_ha * comp[1], 1)
            k_val = round(total_kg_ha * comp[2], 1)
        else:
            st.info(t("q7_fert_unknown_note"))

    st.session_state["farming_inputs"]["nitrogen_applied_kg_ha"] = n_val
    st.session_state["farming_inputs"]["phosphorus_applied_kg_ha"] = p_val
    st.session_state["farming_inputs"]["potassium_applied_kg_ha"] = k_val

    _render_nav_buttons(7, can_skip=True)


def _render_step_8() -> None:
    """Step 8: Auto-fetch APIs, Run Prediction, Show Simple Farmer Results."""
    lang = st.session_state.get("lang", "gu")
    farm = st.session_state["farm_profile"]
    farming = st.session_state["farming_inputs"]

    api_warnings = _auto_collect_environment(
        float(farm.get("latitude", 22.05)),
        float(farm.get("longitude", 70.80)),
        season=farming.get("season", "Kharif"),
    )

    if st.session_state.get("farmer_prediction") is None:
        soil = st.session_state.get("soil_data", {})
        weather = st.session_state.get("weather_data", {})
        moisture = st.session_state.get("moisture_data", {})
        climate = st.session_state.get("climate_data", {})

        features = {
            "state": farm.get("state") or "Gujarat",
            "season": farming.get("season", "Kharif"),
            "planned_sowing_month": farming.get("planned_sowing_month"),
            "irrigation_type": farming.get("irrigation_type", "Supplemental"),
            "irrigation_events_planned": farming.get("irrigation_events_planned"),
            "seed_rate_kg_ha": farming.get("seed_rate_kg_ha"),
            "nitrogen_applied_kg_ha": farming.get("nitrogen_applied_kg_ha"),
            "phosphorus_applied_kg_ha": farming.get("phosphorus_applied_kg_ha"),
            "potassium_applied_kg_ha": farming.get("potassium_applied_kg_ha"),
            "previous_crop": farming.get("previous_crop", "Unknown"),
            **{k: v for k, v in soil.items() if isinstance(v, (int, float, str))},
            **{k: v for k, v in weather.items() if isinstance(v, (int, float))},
            **{k: v for k, v in moisture.items() if isinstance(v, (int, float))},
            **{k: v for k, v in climate.items() if isinstance(v, (int, float))},
        }
        res = run_sesame_prediction(features=features, farm_area_ha=float(farm.get("area_ha", 1.0)), prediction_stage="Pre-sowing")
        st.session_state["farmer_prediction"] = res
        st.session_state["last_prediction"] = res
        if res.get("ok"):
            uid = st.session_state.get("auth_user", {}).get("id")
            fid = save_farm(
                farm_name=farm.get("farm_name", "મારું ખેતર"),
                latitude=float(farm.get("latitude", 22.05)),
                longitude=float(farm.get("longitude", 70.80)),
                gps_accuracy_m=farm.get("gps_accuracy_m"),
                location_source=farm.get("location_source", "Farmer Entry"),
                state=farm.get("state", ""),
                district=farm.get("district", ""),
                taluka=farm.get("taluka", ""),
                area_sqm=farm.get("area_sqm"),
                area_ha=farm.get("area_ha"),
                area_acres=farm.get("area_acres"),
                boundary_geojson=farm.get("boundary_geojson"),
                user_id=uid,
            )
            save_prediction_record(
                {
                    "user_id": uid,
                    "farm_id": fid or farm.get("farm_id"),
                    "farm_name": farm.get("farm_name", "મારું ખેતર"),
                    "latitude": farm.get("latitude"),
                    "longitude": farm.get("longitude"),
                    "state": farm.get("state", ""),
                    "district": farm.get("district", ""),
                    "area_ha": farm.get("area_ha", 1.0),
                    "prediction_stage": "Pre-sowing",
                    "season": farming.get("season", "Kharif"),
                    "sesame_variety": farming.get("sesame_variety", "Unknown"),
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

    res = st.session_state.get("farmer_prediction")
    st.markdown(
        f"""
        <div class="sesame-hero" style="padding:1.6rem 1.8rem;">
            <h1 style="font-size:1.85rem;">{t('res_title')}</h1>
            <p>📍 {farm.get('district', '—')}, {farm.get('state', '—')} · {farm.get('area_acres', 0):.2f} {t('unit_acres')} ({farm.get('area_ha', 0):.2f} {t('unit_hectares')})</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if api_warnings:
        st.warning(t("res_api_warn", apis=", ".join(api_warnings)))

    if not res or not res.get("ok"):
        st.error(res.get("error", t("status_unavailable")))
        return

    suit_text = t(f"suit_{res['suitability_class']}")
    risk_text = t(f"risk_{res['weather_risk']['level']}")
    yield_kg_ha = res["predicted_yield_kg_ha"]
    yield_kg_acre = round(yield_kg_ha / 2.47105, 1)
    yield_qtl_acre = round(yield_kg_acre / 100.0, 2)

    summary_speech = (
        f"{t('res_suitability')}: {suit_text}. "
        f"{t('res_yield')}: {yield_kg_acre} kg/acre. "
        f"{t('res_total_prod')}: {res['production_quintals']:.1f} quintals. "
        f"{t('res_weather_risk')}: {risk_text}."
    )
    render_speaker_button(summary_speech, lang=lang, label=t("listen_q"))

    c1, c2, c3, c4 = st.columns(4)
    badge = t("status_demo")
    with c1:
        render_kpi_card(t("res_suitability"), suit_text, "", badge)
    with c2:
        render_kpi_card(t("res_yield"), f"{yield_kg_acre:,.0f} kg/{t('unit_acres')}", f"{yield_qtl_acre:.2f} qtl/{t('unit_acres')} ({yield_kg_ha:,.0f} kg/ha)", badge)
    with c3:
        render_kpi_card(t("res_total_prod"), f"{res['production_quintals']:,.1f} qtl", f"{res['production_kg']:,.0f} kg · {res['production_tonnes']:,.2f} t", badge)
    with c4:
        render_kpi_card(t("res_weather_risk"), risk_text, "", badge)

    st.markdown(f"### {t('res_reasons')}")
    for p_key, p_args in res.get("positive_keys", []):
        st.success(f"✔ {t(p_key, **p_args)}")
    for s_key, s_args in res.get("suggestion_keys", []):
        st.warning(f"💡 {t(s_key, **s_args)}")
    for r_key, r_args in res["weather_risk"].get("reason_keys", []):
        st.info(f"🌦️ {t(r_key, **r_args)}")

    st.caption(f"⚠️ {t('res_disclaimer')}")

    b1, b2, b3 = st.columns(3)
    with b1:
        pdf_bytes = _generate_pdf_bytes(
            farm,
            st.session_state.get("soil_data", {}),
            st.session_state.get("weather_data", {}),
            st.session_state.get("moisture_data", {}),
            res,
            st.session_state.get("use_demo_mode", False),
        )
        st.download_button(t("res_download_pdf"), data=pdf_bytes, file_name="SesameAI_Farmer_Report.pdf", mime="application/pdf", type="primary", use_container_width=True)
    with b2:
        if st.button(t("res_new_farm"), use_container_width=True):
            st.session_state["farmer_step"] = 1
            st.session_state["farmer_prediction"] = None
            st.rerun()
    with b3:
        if st.button(t("prev_btn"), use_container_width=True):
            st.session_state["farmer_step"] = 7
            st.rerun()


def render() -> None:
    step = st.session_state.get("farmer_step", 0)
    if step == 0:
        _render_welcome()
        return

    st.progress(step / 8.0, text=t("question_progress", step=step))
    steps = {
        1: _render_step_1,
        2: _render_step_2,
        3: _render_step_3,
        4: _render_step_4,
        5: _render_step_5,
        6: _render_step_6,
        7: _render_step_7,
        8: _render_step_8,
    }
    steps.get(step, _render_welcome)()
