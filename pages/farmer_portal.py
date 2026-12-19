"""
Farmer / User Portal for SesameAI.
Simple, Gujarati-first, voice-assisted portal strictly scoped to the authenticated farmer's own records.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from components.voice import render_speaker_button
from config import DATA_STATUS
from pages import farmer_mode, reports
from services.database_service import get_recent_predictions, get_saved_farms
from translations import LANG_OPTIONS, get_language, set_language, t
from utils.calculations import hectares_to_acres


def _render_farmer_home(user: dict) -> None:
    lang = get_language()
    st.markdown(
        f"""
        <div class="sesame-hero" style="padding:1.8rem 2rem;">
            <h1 style="font-size:1.9rem;">{t('farmer_welcome_user', name=user['full_name'])}</h1>
            <p style="font-size:1.05rem;">{t('welcome_subtitle')}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_speaker_button(t("guide_audio_text"), lang=lang, label=f"🔊 {t('listen_guide')}")

    if st.button(f"🌱 {t('start_btn')}", type="primary", use_container_width=True):
        st.session_state["farmer_view"] = "wizard"
        st.session_state["farmer_step"] = 1
        st.session_state["farmer_prediction"] = None
        st.rerun()

    st.markdown("<div style='height:0.75rem'></div>", unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button(t("my_farms_btn"), use_container_width=True):
            st.session_state["farmer_view"] = "farms"
            st.rerun()
    with c2:
        if st.button(t("my_predictions_btn"), use_container_width=True):
            st.session_state["farmer_view"] = "predictions"
            st.rerun()
    with c3:
        if st.button(t("my_reports_btn"), use_container_width=True):
            st.session_state["farmer_view"] = "reports"
            st.rerun()

    c4, c5 = st.columns(2)
    with c4:
        if st.button(t("my_profile_btn"), use_container_width=True):
            st.session_state["farmer_view"] = "profile"
            st.rerun()
    with c5:
        if st.button(t("help_btn"), use_container_width=True):
            st.session_state["farmer_view"] = "help"
            st.rerun()


def _render_my_farms(user: dict) -> None:
    st.subheader(t("my_farms_btn"))
    farms = get_saved_farms(limit=50, user_id=user["id"], role="farmer")
    if not farms:
        st.info(t("no_farms_saved"))
        return

    for f in farms:
        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            with c1:
                st.markdown(f"**{f['farm_name']}**")
                st.caption(
                    f"📍 {f.get('taluka') or ''}, {f.get('district') or ''}, {f.get('state') or ''} · "
                    f"{f.get('area_ha') or 0:.2f} {t('unit_hectares')} ({f.get('area_acres') or 0:.2f} {t('unit_acres')})"
                )
            with c2:
                if st.button(t("continue_btn"), key=f"cont_farm_{f['id']}", use_container_width=True):
                    st.session_state["use_demo_mode"] = False
                    st.session_state["farm_profile"].update(
                        {
                            "farm_id": f["id"],
                            "farm_name": f["farm_name"],
                            "latitude": f["latitude"],
                            "longitude": f["longitude"],
                            "gps_accuracy_m": f.get("gps_accuracy_m"),
                            "location_source": f.get("location_source", "Saved"),
                            "location_status": DATA_STATUS["FARMER_ENTERED"],
                            "state": f.get("state", ""),
                            "district": f.get("district", ""),
                            "taluka": f.get("taluka", ""),
                            "area_ha": f.get("area_ha") or 1.0,
                            "area_acres": f.get("area_acres") or hectares_to_acres(f.get("area_ha") or 1.0),
                            "area_sqm": f.get("area_sqm") or 10000.0,
                        }
                    )
                    st.session_state["farmer_view"] = "wizard"
                    st.session_state["farmer_step"] = 2
                    st.rerun()


def _render_my_predictions(user: dict) -> None:
    st.subheader(t("my_predictions_btn"))
    preds = get_recent_predictions(limit=50, user_id=user["id"], role="farmer")
    if not preds:
        st.info(t("no_predictions_yet"))
        return
    df = pd.DataFrame(preds)[
        ["created_at", "farm_name", "district", "suitability_class", "predicted_yield_kg_ha", "predicted_production_kg", "weather_risk_level"]
    ]
    df["suitability_class"] = df["suitability_class"].apply(lambda s: t(f"suit_{s}") if s else s)
    df["weather_risk_level"] = df["weather_risk_level"].apply(lambda r: t(f"risk_{r}") if r else r)
    df.columns = [
        t("col_date"),
        t("col_farm"),
        t("col_district"),
        t("col_suitability"),
        t("col_yield"),
        t("col_prod"),
        t("col_risk"),
    ]
    st.dataframe(df, use_container_width=True, hide_index=True)


def _render_my_profile(user: dict) -> None:
    st.subheader(t("profile_title"))
    st.write(f"**{t('full_name_label')}:** {user['full_name']}")
    st.write(f"**{t('choose_username')}:** {user['username']}")
    st.write(f"**{t('phone_label')}:** {user.get('phone') or '—'}")
    cur_lang = get_language()
    new_lang = st.selectbox(
        t("preferred_lang_label"),
        options=list(LANG_OPTIONS.keys()),
        format_func=lambda k: LANG_OPTIONS[k],
        index=list(LANG_OPTIONS.keys()).index(cur_lang),
        key="profile_lang_select",
    )
    if new_lang != cur_lang:
        set_language(new_lang, persist_db=True)
        st.rerun()


def _render_help() -> None:
    lang = get_language()
    st.subheader(t("help_title"))
    render_speaker_button(t("guide_audio_text"), lang=lang, label=f"🔊 {t('listen_guide')}")
    st.info(t("help_steps_text"))


def render() -> None:
    user = st.session_state.get("auth_user")
    if not user or user.get("role") != "farmer":
        st.error(t("admin_denied"))
        return

    with st.sidebar:
        st.markdown(f"### 🌾 {user['full_name']}")
        st.caption(f"{t('farmer_account_tag')} · @{user['username']}")
        cur_lang = get_language()
        lang_sel = st.selectbox(
            t("lang_label"),
            options=list(LANG_OPTIONS.keys()),
            format_func=lambda k: LANG_OPTIONS[k],
            index=list(LANG_OPTIONS.keys()).index(cur_lang),
            key="fp_sidebar_lang",
        )
        if lang_sel != cur_lang:
            set_language(lang_sel, persist_db=True)
            st.rerun()

        if st.button(t("back_home_btn"), use_container_width=True):
            st.session_state["farmer_view"] = "home"
            st.rerun()
        if st.button(f"🌱 {t('start_btn')}", use_container_width=True):
            st.session_state["farmer_view"] = "wizard"
            st.session_state["farmer_step"] = 1
            st.rerun()
        if st.button(t("my_farms_btn"), use_container_width=True):
            st.session_state["farmer_view"] = "farms"
            st.rerun()
        if st.button(t("my_predictions_btn"), use_container_width=True):
            st.session_state["farmer_view"] = "predictions"
            st.rerun()
        if st.button(t("my_reports_btn"), use_container_width=True):
            st.session_state["farmer_view"] = "reports"
            st.rerun()
        st.markdown("---")
        if st.button(t("logout_btn"), type="secondary", use_container_width=True):
            for k in ["auth_user", "login_epoch", "app_mode", "farmer_prediction", "last_prediction"]:
                st.session_state.pop(k, None)
            st.rerun()

    view = st.session_state.get("farmer_view", "home")
    if view == "wizard":
        farmer_mode.render()
    elif view == "farms":
        _render_my_farms(user)
    elif view == "predictions":
        _render_my_predictions(user)
    elif view == "reports":
        reports.render()
    elif view == "profile":
        _render_my_profile(user)
    elif view == "help":
        _render_help()
    else:
        _render_farmer_home(user)
