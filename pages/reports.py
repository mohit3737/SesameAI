"""
Module L: Reports & Export Page (PDF and CSV).
"""
from __future__ import annotations

import io
import pandas as pd
import streamlit as st
from fpdf import FPDF

from components.metric_cards import render_demo_banner, render_page_header
from translations import t
from utils.helpers import utc_now_iso


def _pdf_text(val: object) -> str:
    """Normalize text for built-in FPDF Helvetica (latin-1 safe)."""
    s = str(val or "").replace("–", "-").replace("—", "-").replace("±", "+/-")
    return s.encode("latin-1", errors="replace").decode("latin-1")


def _generate_pdf_bytes(
    farm: dict,
    soil: dict,
    weather: dict,
    moisture: dict,
    prediction: dict | None,
    is_demo: bool,
) -> bytes:
    """Build a clean, structured PDF report using fpdf2."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(20, 83, 45)
    pdf.cell(0, 10, "SesameAI - Precision Sesame Farm Report", ln=True)

    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(0, 6, _pdf_text(f"Generated: {utc_now_iso()} | Mode: {'Synthetic Demo Data' if is_demo else 'Live Farm Session'}"), ln=True)
    pdf.ln(4)

    def section(title: str):
        pdf.set_font("Helvetica", "B", 13)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(0, 8, _pdf_text(title), ln=True)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(51, 65, 85)

    section("1. Farm & Location Summary")
    pdf.cell(0, 6, _pdf_text(f"Farm Name: {farm.get('farm_name', 'Unnamed')} | State/District: {farm.get('state', '-')}, {farm.get('district', '-')}"), ln=True)
    pdf.cell(0, 6, _pdf_text(f"Coordinates: {farm.get('latitude', '-'):.5f}, {farm.get('longitude', '-'):.5f} | Source: {farm.get('location_source', '-')}"), ln=True)
    pdf.cell(0, 6, _pdf_text(f"Farm Area: {farm.get('area_ha', 0):.3f} ha ({farm.get('area_acres', 0):.3f} acres)"), ln=True)
    pdf.ln(3)

    section("2. Soil & Moisture Summary")
    pdf.cell(0, 6, _pdf_text(f"Soil Source: {soil.get('source', 'N/A')} ({soil.get('status', 'N/A')})"), ln=True)
    pdf.cell(0, 6, _pdf_text(f"pH: {soil.get('soil_ph', 'Unavailable')} | OC (%): {soil.get('soil_organic_carbon_pct', 'Unavailable')} | Texture: {soil.get('soil_texture_class', 'Unavailable')}"), ln=True)
    pdf.cell(0, 6, _pdf_text(f"Moisture 0-10cm: {moisture.get('soil_moisture_0_10cm_pct_vwc', 'Unavailable')}% | 10-30cm: {moisture.get('soil_moisture_10_30cm_pct_vwc', 'Unavailable')}% ({moisture.get('status', 'N/A')})"), ln=True)
    pdf.ln(3)

    section("3. Weather Summary")
    pdf.cell(0, 6, _pdf_text(f"Weather Source: {weather.get('source', 'N/A')} ({weather.get('status', 'N/A')})"), ln=True)
    pdf.cell(0, 6, _pdf_text(f"Temp: {weather.get('current_temperature_c', 'Unavailable')} C | Humidity: {weather.get('current_relative_humidity_pct', 'Unavailable')}% | 7d Fcst Rain: {weather.get('forecast_next_7d_rainfall_mm', 'Unavailable')} mm"), ln=True)
    pdf.ln(3)

    section("4. SesameAI Prediction Results")
    if prediction and prediction.get("ok"):
        pdf.cell(0, 6, _pdf_text(f"Stage: {prediction['prediction_stage']} | Model: {prediction['selected_yield_model']} ({prediction['model_version']})"), ln=True)
        pdf.cell(0, 6, _pdf_text(f"Cultivation Suitability: {prediction['suitability_class']}"), ln=True)
        pdf.cell(0, 6, _pdf_text(f"Predicted Yield: {prediction['predicted_yield_kg_ha']:,.1f} kg/ha (Interval: {prediction['yield_lower_kg_ha']:,.0f}-{prediction['yield_upper_kg_ha']:,.0f} kg/ha)"), ln=True)
        pdf.cell(0, 6, _pdf_text(f"Estimated Production: {prediction['production_kg']:,.1f} kg ({prediction['production_quintals']:,.2f} qtl / {prediction['production_tonnes']:,.3f} tonnes)"), ln=True)
        pdf.cell(0, 6, _pdf_text(f"Weather Risk: {prediction['weather_risk']['level']}"), ln=True)
    else:
        pdf.cell(0, 6, "No prediction has been run in this session yet.", ln=True)

    pdf.ln(4)
    pdf.set_font("Helvetica", "I", 9)
    pdf.multi_cell(
        0,
        5,
        "Limitations & Transparency Notice: Demonstration ML models were trained on the synthetic SesameAI 400K scenario dataset. "
        "SoilGrids and Open-Meteo moisture values are modelled estimates, not laboratory or physical sensor measurements. "
        "Verify critical agronomic decisions with local agricultural extension officers and Soil Health Card lab tests.",
    )
    return bytes(pdf.output())


def render() -> None:
    render_page_header(
        "Farm Analysis Reports & Export",
        "Download comprehensive PDF and CSV reports including data sources, timestamps, predictions, and limitations.",
    )

    is_demo = st.session_state.get("use_demo_mode", True)
    if is_demo:
        render_demo_banner()

    farm = st.session_state.get("farm_profile", {})
    soil = st.session_state.get("soil_data", {})
    weather = st.session_state.get("weather_data", {})
    moisture = st.session_state.get("moisture_data", {})
    pred = st.session_state.get("last_prediction")

    st.subheader(t("report_preview"))
    report_rows = [
        (t("col_farm"), farm.get("farm_name", "—")),
        (t("col_district"), f"{farm.get('taluka', '')}, {farm.get('district', '')}, {farm.get('state', '')}"),
        ("GPS", f"{farm.get('latitude', 0):.5f}, {farm.get('longitude', 0):.5f}"),
        (t("q2_area_input"), f"{farm.get('area_ha', 0):.3f} {t('unit_hectares')} / {farm.get('area_acres', 0):.3f} {t('unit_acres')}"),
        (t("col_suitability"), t(f"suit_{pred['suitability_class']}") if pred else t("status_unavailable")),
        (t("col_yield"), f"{pred['predicted_yield_kg_ha']:,.1f} kg/ha" if pred else t("status_unavailable")),
        (t("col_prod"), f"{pred['production_kg']:,.1f} kg ({pred['production_quintals']:,.2f} qtl)" if pred else t("status_unavailable")),
        (t("col_risk"), t(f"risk_{pred['weather_risk']['level']}") if pred else t("status_unavailable")),
    ]
    df_preview = pd.DataFrame(report_rows, columns=[t("report_preview"), t("res_suitability")])
    st.dataframe(df_preview, use_container_width=True, hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        pdf_bytes = _generate_pdf_bytes(farm, soil, weather, moisture, pred, is_demo)
        st.download_button(
            label=t("res_download_pdf"),
            data=pdf_bytes,
            file_name="SesameAI_Farm_Report.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )
    with c2:
        csv_buf = io.StringIO()
        df_preview.to_csv(csv_buf, index=False)
        st.download_button(
            label=t("report_download_csv"),
            data=csv_buf.getvalue(),
            file_name="SesameAI_Farm_Report.csv",
            mime="text/csv",
            use_container_width=True,
        )
