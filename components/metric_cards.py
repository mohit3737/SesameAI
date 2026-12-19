"""
Reusable KPI cards, page headers, and data-transparency banners for SesameAI.
"""
from __future__ import annotations

import streamlit as st
from utils.helpers import status_badge_html


def render_page_header(title: str, subtitle: str, badge_text: str | None = None) -> None:
    """Render a clean Deep Forest Green header banner."""
    badge_html = (
        f'<span style="background:rgba(255,255,255,0.16);color:#FFFFFF;'
        f'padding:3px 10px;border-radius:9999px;font-size:0.75rem;font-weight:600;'
        f'margin-left:10px;vertical-align:middle;">{badge_text}</span>'
        if badge_text
        else ""
    )
    st.markdown(
        f"""
        <div class="sesame-hero">
            <h1>{title}{badge_html}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    subtext: str = "",
    status: str | None = None,
) -> None:
    """Render a single KPI card with optional data provenance status badge."""
    badge = status_badge_html(status) if status else ""
    sub_html = f'<div class="kpi-sub">{subtext}</div>' if subtext else ""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {sub_html}
            <div>{badge}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_demo_banner(message: str = "Demo Data – Not a Live Farm Measurement") -> None:
    """Render a prominent banner whenever synthetic demo data is active."""
    st.markdown(
        f'<div class="demo-banner">⚠️ <strong>{message}</strong> — '
        f'Switch to Live Farm Mode on the Farm Location page to use your real GPS/polygon, '
        f'Open-Meteo weather, SoilGrids estimates, and NASA POWER historical climate.</div>',
        unsafe_allow_html=True,
    )
