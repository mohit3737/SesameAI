"""
Module C: Soil Intelligence Page.
Displays SoilGrids 250m modelled estimates alongside Farmer Soil Health Card
manual lab entries, with clear unit, source, date, and status transparency.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from components.charts import chart_soil_nutrients, chart_soil_texture
from components.metric_cards import render_demo_banner, render_kpi_card, render_page_header
from config import DATA_STATUS, DRAINAGE_CLASSES, SOIL_TEXTURE_CLASSES
from services.soil_service import fetch_soilgrids_profile
from utils.helpers import format_value, utc_now_iso


def render() -> None:
    render_page_header(
        "Soil Intelligence",
        "Analyze soil pH, organic carbon, NPK, micronutrients, texture, and drainage for sesame suitability.",
    )

    if st.session_state.get("use_demo_mode", True):
        render_demo_banner()

    farm = st.session_state.get("farm_profile", {})
    soil = st.session_state.get("soil_data", {})

    top_c1, top_c2 = st.columns([3, 1])
    with top_c1:
        st.caption(
            f"Source: **{soil.get('source', 'Not fetched')}** | "
            f"Status: **{soil.get('status', DATA_STATUS['UNAVAILABLE'])}** | "
            f"Retrieved: **{soil.get('retrieved_at', '—')}**"
        )
    with top_c2:
        if st.button("🔄 Refresh SoilGrids (250m)", use_container_width=True):
            res = fetch_soilgrids_profile(farm.get("latitude", 22.05), farm.get("longitude", 70.80))
            if res.get("ok"):
                st.session_state["use_demo_mode"] = False
                st.session_state["soil_data"] = {
                    **res["properties"],
                    "status": res["status"],
                    "source": res["source"],
                    "retrieved_at": res["retrieved_at"],
                }
                st.success("Updated soil estimates from ISRIC SoilGrids v2.0.")
                st.rerun()
            else:
                st.error(res.get("error", "SoilGrids unavailable."))

    # KPI Row
    k1, k2, k3, k4 = st.columns(4)
    status = soil.get("status", DATA_STATUS["UNAVAILABLE"])
    with k1:
        render_kpi_card("Soil pH", format_value(soil.get("soil_ph"), "", 2), "Preferred: 5.5 – 8.0", status)
    with k2:
        render_kpi_card("Organic Carbon", format_value(soil.get("soil_organic_carbon_pct"), "%", 2), "Soil organic matter", status)
    with k3:
        render_kpi_card("CEC", format_value(soil.get("soil_cec_cmol_kg"), "cmol(+)/kg", 1), "Nutrient retention", status)
    with k4:
        render_kpi_card("Available Water Cap.", format_value(soil.get("soil_available_water_capacity_mm_m"), "mm/m", 1), "Texture-derived AWC", status)

    # Charts
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(
            chart_soil_texture(soil.get("soil_sand_pct"), soil.get("soil_silt_pct"), soil.get("soil_clay_pct")),
            use_container_width=True,
        )
    with c2:
        st.plotly_chart(chart_soil_nutrients(soil), use_container_width=True)

    # Full Parameter Transparency Table
    st.subheader("Complete Soil Parameter Breakdown")
    param_specs = [
        ("Soil pH", "soil_ph", "pH"),
        ("Electrical Conductivity (EC)", "soil_ec_ds_m", "dS/m"),
        ("Organic Carbon", "soil_organic_carbon_pct", "%"),
        ("Available Nitrogen (N)", "soil_available_n_kg_ha", "kg/ha"),
        ("Available Phosphorus (P)", "soil_available_p_kg_ha", "kg/ha"),
        ("Available Potassium (K)", "soil_available_k_kg_ha", "kg/ha"),
        ("Sulphur (S)", "soil_sulphur_mg_kg", "mg/kg"),
        ("Zinc (Zn)", "soil_zinc_mg_kg", "mg/kg"),
        ("Boron (B)", "soil_boron_mg_kg", "mg/kg"),
        ("Clay Percentage", "soil_clay_pct", "%"),
        ("Sand Percentage", "soil_sand_pct", "%"),
        ("Silt Percentage", "soil_silt_pct", "%"),
        ("Bulk Density", "soil_bulk_density_g_cm3", "g/cm³"),
        ("Cation Exchange Capacity (CEC)", "soil_cec_cmol_kg", "cmol(+)/kg"),
        ("Soil Texture Class", "soil_texture_class", "class"),
        ("Soil Drainage Class", "soil_drainage_class", "class"),
    ]
    rows = []
    for label, key, unit in param_specs:
        val = soil.get(key)
        is_avail = val is not None and val != "Unavailable"
        rows.append(
            {
                "Parameter": label,
                "Value": format_value(val, "", 2) if isinstance(val, (int, float)) else (str(val) if is_avail else "Unavailable"),
                "Unit": unit,
                "Data Source": soil.get("source", "—") if is_avail else "Not available in current source",
                "Status": status if is_avail else DATA_STATUS["UNAVAILABLE"],
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    # Farmer Lab / Soil Health Card Override Form
    with st.expander("🧪 Enter Farmer Soil Health Card / Lab Test Results (Overrides Modelled Estimates)"):
        with st.form("soil_lab_form"):
            f1, f2, f3 = st.columns(3)
            with f1:
                ph_in = st.number_input("Lab Soil pH", 3.5, 10.0, float(soil.get("soil_ph") or 7.2), step=0.1)
                ec_in = st.number_input("EC (dS/m)", 0.0, 15.0, float(soil.get("soil_ec_ds_m") or 0.4), step=0.05)
                oc_in = st.number_input("Organic Carbon (%)", 0.05, 5.0, float(soil.get("soil_organic_carbon_pct") or 0.55), step=0.05)
            with f2:
                n_in = st.number_input("Available N (kg/ha)", 0.0, 800.0, float(soil.get("soil_available_n_kg_ha") or 240.0), step=5.0)
                p_in = st.number_input("Available P (kg/ha)", 0.0, 200.0, float(soil.get("soil_available_p_kg_ha") or 22.0), step=1.0)
                k_in = st.number_input("Available K (kg/ha)", 0.0, 800.0, float(soil.get("soil_available_k_kg_ha") or 210.0), step=5.0)
            with f3:
                s_in = st.number_input("Sulphur (mg/kg)", 0.0, 100.0, float(soil.get("soil_sulphur_mg_kg") or 10.0), step=0.5)
                tex_in = st.selectbox("Soil Texture Class", SOIL_TEXTURE_CLASSES)
                drn_in = st.selectbox("Drainage Class", DRAINAGE_CLASSES)

            if st.form_submit_button("Apply Lab / Soil Health Card Values", type="primary"):
                st.session_state["soil_data"].update(
                    {
                        "soil_ph": ph_in,
                        "soil_ec_ds_m": ec_in,
                        "soil_organic_carbon_pct": oc_in,
                        "soil_available_n_kg_ha": n_in,
                        "soil_available_p_kg_ha": p_in,
                        "soil_available_k_kg_ha": k_in,
                        "soil_sulphur_mg_kg": s_in,
                        "soil_texture_class": tex_in,
                        "soil_drainage_class": drn_in,
                        "status": DATA_STATUS["FARMER_ENTERED"],
                        "source": "Farmer Soil Health Card / Lab Report",
                        "retrieved_at": utc_now_iso(),
                    }
                )
                st.success("Lab soil values applied and marked as Farmer Entered.")
                st.rerun()
