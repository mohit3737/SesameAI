"""
Authentication & Role-Based Portal Entry for SesameAI.
Provides separate Farmer Login/Register and Admin Login tabs.
Role permissions are strictly verified server-side against the database.
"""
from __future__ import annotations

from datetime import datetime, timezone
import os
import streamlit as st

from config import _get_secret
from services.auth_service import (
    authenticate_user,
    bootstrap_admin_from_env,
    register_farmer,
)
from translations import LANG_OPTIONS, get_language, set_language, t


def _complete_login(user: dict) -> None:
    """Persist authenticated user in session state and redirect to role portal."""
    st.session_state["auth_user"] = user
    st.session_state["login_epoch"] = datetime.now(timezone.utc).timestamp()
    set_language(user.get("preferred_lang") or get_language(), persist_db=False)
    st.session_state["app_mode"] = "admin" if user["role"] == "admin" else "farmer"
    st.session_state["farmer_view"] = "home"
    st.session_state["farmer_step"] = 0
    st.rerun()


def render() -> None:
    bootstrap_admin_from_env()

    # Language switcher
    col_brand, col_lang = st.columns([3, 1.2])
    with col_lang:
        cur_lang = get_language()
        lang_sel = st.selectbox(
            t("choose_lang"),
            options=list(LANG_OPTIONS.keys()),
            format_func=lambda k: LANG_OPTIONS[k],
            index=list(LANG_OPTIONS.keys()).index(cur_lang),
            key="auth_lang_select",
        )
        if lang_sel != cur_lang:
            set_language(lang_sel, persist_db=False)
            st.rerun()

    st.markdown(
        f"""
        <div class="sesame-hero" style="padding:1.8rem 2rem;margin-bottom:1.2rem;">
            <h1 style="font-size:2rem;">🌿 {t('app_name')}</h1>
            <p style="font-size:1.05rem;">{t('app_tagline')}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_farmer, tab_admin = st.tabs([t("farmer_tab"), t("admin_tab")])

    with tab_farmer:
        sub_login, sub_reg = st.tabs([t("login_tab"), t("register_tab")])

        with sub_login:
            with st.form("farmer_login_form"):
                f_user = st.text_input(t("username_or_phone"), placeholder=t("username_or_phone_ph"))
                f_pass = st.text_input(t("password_label"), type="password")
                if st.form_submit_button(t("farmer_login_btn"), type="primary", use_container_width=True):
                    ok, msg, user = authenticate_user(f_user, f_pass, required_role="farmer")
                    if ok and user:
                        _complete_login(user)
                    else:
                        st.error(msg)

        with sub_reg:
            with st.form("farmer_register_form"):
                r_name = st.text_input(t("full_name_label"), placeholder=t("full_name_ph"))
                r_phone = st.text_input(t("phone_label"), placeholder=t("phone_ph"))
                r_user = st.text_input(t("choose_username"), placeholder=t("username_or_phone_ph"))
                r_pass = st.text_input(t("create_password"), type="password")
                r_lang = st.selectbox(
                    t("preferred_lang_label"),
                    options=list(LANG_OPTIONS.keys()),
                    format_func=lambda k: LANG_OPTIONS[k],
                    index=list(LANG_OPTIONS.keys()).index(get_language()),
                )
                if st.form_submit_button(t("register_btn"), type="primary", use_container_width=True):
                    ok, msg, user = register_farmer(r_user, r_name, r_phone, r_pass, preferred_lang=r_lang)
                    if ok and user:
                        st.success(msg)
                        _complete_login(user)
                    else:
                        st.error(msg)

    with tab_admin:
        admin_configured = bool((os.getenv("ADMIN_USERNAME") or _get_secret("ADMIN_USERNAME", "")) and (os.getenv("ADMIN_PASSWORD") or _get_secret("ADMIN_PASSWORD", "")))
        if not admin_configured:
            st.info(t("admin_setup_info"))
        with st.form("admin_login_form"):
            a_user = st.text_input(t("admin_username"))
            a_pass = st.text_input(t("admin_password"), type="password")
            if st.form_submit_button(t("admin_login_btn"), type="primary", use_container_width=True):
                ok, msg, user = authenticate_user(a_user, a_pass, required_role="admin")
                if ok and user:
                    _complete_login(user)
                else:
                    st.error(msg)
