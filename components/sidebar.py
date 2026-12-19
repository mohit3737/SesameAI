"""
Sidebar Navigation & Active Farm Summary Card for SesameAI.
"""
from __future__ import annotations

import streamlit as st
from config import DATA_STATUS


NAV_ITEMS = [
    ("Guided Wizard", "🌱 Guided Farm Wizard"),
    ("Dashboard", "📊 Dashboard"),
    ("Farm Location", "📍 Farm Location & Map"),
    ("Soil Intelligence", "🌱 Soil Intelligence"),
    ("Weather Intelligence", "🌦️ Weather Intelligence"),
    ("Moisture Monitoring", "💧 Moisture Monitoring"),
    ("Climate Analysis", "🌍 Historical Climate"),
    ("Suitability Prediction", "✅ Suitability Prediction"),
    ("Yield Prediction", "🌾 Yield & Production"),
    ("Reports", "📄 Reports & Export"),
    ("Settings", "⚙️ Settings"),
]


def render_sidebar() -> str:
    """Render branded SesameAI sidebar and return the selected page key."""
    with st.sidebar:
        st.markdown(
            """
            <div style="padding:0.4rem 0 0.8rem 0;border-bottom:1px solid #E2E8F0;margin-bottom:0.8rem;">
                <div style="display:flex;align-items:center;gap:10px;">
                    <div style="width:36px;height:36px;border-radius:10px;background:#14532D;
                                color:#FFFFFF;display:flex;align-items:center;justify-content:center;
                                font-size:1.2rem;font-weight:700;">🌿</div>
                    <div>
                        <div style="font-size:1.15rem;font-weight:800;color:#0F172A;line-height:1.1;">
                            SesameAI
                        </div>
                        <div style="font-size:0.74rem;color:#475569;">
                            Precision Sesame Platform
                        </div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        keys = [k for k, _ in NAV_ITEMS]
        labels = {k: lbl for k, lbl in NAV_ITEMS}
        current_key = st.session_state.get("active_page", "Dashboard")
        if current_key not in keys:
            current_key = "Dashboard"

        selected = st.radio(
            "Navigation",
            options=keys,
            format_func=lambda k: labels[k],
            index=keys.index(current_key),
            label_visibility="collapsed",
        )
        st.session_state["active_page"] = selected

        lang_choice = st.selectbox(
            "Language / ભાષા / भाषा",
            options=["gu", "hi", "en"],
            format_func=lambda x: {"gu": "ગુજરાતી", "hi": "हिंदी", "en": "English"}[x],
            index=["gu", "hi", "en"].index(st.session_state.get("lang", "gu")),
            key="sidebar_lang_select",
        )
        st.session_state["lang"] = lang_choice

        if st.button("🌱 Switch to Farmer Mode", use_container_width=True):
            st.session_state["app_mode"] = "farmer"
            st.rerun()

        st.markdown("---")

        # Active Farm Context Card
        farm = st.session_state.get("farm_profile", {})
        mode_badge = (
            DATA_STATUS["DEMO"]
            if st.session_state.get("use_demo_mode", True)
            else DATA_STATUS["LIVE_API"]
        )
        st.markdown(
            f"""
            <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;padding:0.8rem;">
                <div style="font-size:0.72rem;font-weight:700;color:#475569;text-transform:uppercase;">
                    Active Farm Context
                </div>
                <div style="font-size:0.92rem;font-weight:700;color:#0F172A;margin-top:4px;">
                    {farm.get('farm_name', 'Demo Farm')}
                </div>
                <div style="font-size:0.80rem;color:#475569;margin-top:2px;">
                    {farm.get('district', '—')}, {farm.get('state', '—')}
                </div>
                <div style="font-size:0.78rem;color:#14532D;font-weight:600;margin-top:6px;">
                    Area: {farm.get('area_ha', 0):.2f} ha · {mode_badge}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    return selected
