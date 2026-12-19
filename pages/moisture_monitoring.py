"""
Module E: Soil Moisture Monitoring Page.
Distinguishes modelled satellite/weather-derived moisture from farmer-entered
or future ESP32 capacitive sensor measurements.
"""
from __future__ import annotations

import streamlit as st

from components.charts import chart_moisture_depth
from components.metric_cards import render_demo_banner, render_kpi_card, render_page_header
from config import DATA_STATUS
from utils.calculations import classify_moisture_status
from utils.helpers import format_value, utc_now_iso


def render() -> None:
    render_page_header(
        "Soil Moisture Monitoring",
        "Root-zone volumetric water content (0–100 cm), soil temperature, and irrigation stress status.",
    )

    if st.session_state.get("use_demo_mode", True):
        render_demo_banner()

    moisture = st.session_state.get("moisture_data", {})
    status = moisture.get("status", DATA_STATUS["DEMO"])

    st.caption(
        f"Source: **{moisture.get('source', 'Demo Moisture Profile')}** | "
        f"Status: **{status}**"
    )

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("0–10 cm (Seed Zone)", format_value(moisture.get("soil_moisture_0_10cm_pct_vwc"), "% VWC", 1), "Germination layer", status)
    with k2:
        render_kpi_card("10–30 cm (Top Root)", format_value(moisture.get("soil_moisture_10_30cm_pct_vwc"), "% VWC", 1), "Primary feeder roots", status)
    with k3:
        render_kpi_card("30–60 cm (Mid Root)", format_value(moisture.get("soil_moisture_30_60cm_pct_vwc"), "% VWC", 1), "Taproot zone", status)
    with k4:
        render_kpi_card("60–100 cm (Subsoil)", format_value(moisture.get("soil_moisture_60_100cm_pct_vwc"), "% VWC", 1), "Deep moisture reserve", status)

    c1, c2 = st.columns([2, 1])
    with c1:
        st.plotly_chart(chart_moisture_depth(moisture), use_container_width=True)
    with c2:
        vals = [
            moisture.get("soil_moisture_0_10cm_pct_vwc"),
            moisture.get("soil_moisture_10_30cm_pct_vwc"),
            moisture.get("soil_moisture_30_60cm_pct_vwc"),
            moisture.get("soil_moisture_60_100cm_pct_vwc"),
        ]
        valid = [float(v) for v in vals if v is not None]
        mean_vwc = round(sum(valid) / len(valid), 1) if valid else None
        m_cls, m_msg = classify_moisture_status(mean_vwc)

        st.subheader("Root-Zone Stress & Soil Temp")
        st.metric("Mean Root-Zone Moisture", f"{mean_vwc:.1f}% VWC" if mean_vwc is not None else "Unavailable", delta=m_cls)
        st.info(m_msg)
        st.write(f"**Soil Temp (5 cm):** {format_value(moisture.get('soil_temperature_5cm_c'), '°C', 1)}")
        st.write(f"**Soil Temp (20 cm):** {format_value(moisture.get('soil_temperature_20cm_c'), '°C', 1)}")

    with st.expander("📡 Enter In-Field Sensor / Manual Moisture Reading (ESP32 / Tensiometer)"):
        with st.form("moisture_entry_form"):
            m1, m2 = st.columns(2)
            with m1:
                v_0_10 = st.number_input("0–10 cm (% VWC)", 0.0, 60.0, float(moisture.get("soil_moisture_0_10cm_pct_vwc") or 15.0))
                v_10_30 = st.number_input("10–30 cm (% VWC)", 0.0, 60.0, float(moisture.get("soil_moisture_10_30cm_pct_vwc") or 17.0))
            with m2:
                v_30_60 = st.number_input("30–60 cm (% VWC)", 0.0, 60.0, float(moisture.get("soil_moisture_30_60cm_pct_vwc") or 18.0))
                v_60_100 = st.number_input("60–100 cm (% VWC)", 0.0, 60.0, float(moisture.get("soil_moisture_60_100cm_pct_vwc") or 19.0))
            if st.form_submit_button("Save Farmer / Sensor Moisture Reading", type="primary"):
                st.session_state["moisture_data"].update(
                    {
                        "soil_moisture_0_10cm_pct_vwc": v_0_10,
                        "soil_moisture_10_30cm_pct_vwc": v_10_30,
                        "soil_moisture_30_60cm_pct_vwc": v_30_60,
                        "soil_moisture_60_100cm_pct_vwc": v_60_100,
                        "status": DATA_STATUS["FARMER_ENTERED"],
                        "source": f"Farmer / Field Sensor Entry ({utc_now_iso()})",
                    }
                )
                st.success("Field moisture reading updated.")
                st.rerun()
