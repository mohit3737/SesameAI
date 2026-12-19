"""
Plotly Chart Components for SesameAI.
Clean, responsive, agri-tech styled visualizations.
"""
from __future__ import annotations

from typing import Any, Dict, List
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from config import COLORS


def _apply_layout(fig: go.Figure, title: str, height: int = 330) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=COLORS["text"])),
        height=height,
        margin=dict(l=20, r=20, t=45, b=25),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.6)",
        font=dict(color=COLORS["text"], size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(showgrid=False, linecolor=COLORS["border"])
    fig.update_yaxes(gridcolor="#E2E8F0", linecolor=COLORS["border"])
    return fig


def chart_weather_trends(daily_series: List[Dict[str, Any]]) -> go.Figure:
    """Dual-axis chart for temperature (min/max) and rainfall (bars)."""
    df = pd.DataFrame(daily_series)
    fig = go.Figure()
    if df.empty:
        return _apply_layout(fig, "Weather Trends (No Data)")

    fig.add_trace(
        go.Bar(
            x=df["date"],
            y=df["rainfall_mm"],
            name="Rainfall (mm)",
            marker_color="rgba(2, 132, 199, 0.55)",
            yaxis="y2",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["temp_max_c"],
            name="Max Temp (°C)",
            line=dict(color="#DC2626", width=2.2),
            mode="lines+markers",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["temp_min_c"],
            name="Min Temp (°C)",
            line=dict(color="#14532D", width=2.0, dash="dot"),
            mode="lines",
        )
    )
    fig.update_layout(
        yaxis=dict(title="Temperature (°C)"),
        yaxis2=dict(title="Rainfall (mm)", overlaying="y", side="right", showgrid=False),
    )
    return _apply_layout(fig, "Observed & 14-Day Forecast Temperature and Rainfall")


def chart_humidity_and_eto(daily_series: List[Dict[str, Any]]) -> go.Figure:
    """Humidity and Reference Evapotranspiration (ET0) chart."""
    df = pd.DataFrame(daily_series)
    fig = go.Figure()
    if df.empty:
        return _apply_layout(fig, "Humidity & ET0 (No Data)")

    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["humidity_pct"],
            name="Humidity (%)",
            line=dict(color="#0284C7", width=2.2),
            fill="tozeroy",
            fillcolor="rgba(2,132,199,0.10)",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["eto_mm_day"],
            name="ET₀ (mm/day)",
            line=dict(color="#A16207", width=2.2),
            yaxis="y2",
        )
    )
    fig.update_layout(
        yaxis=dict(title="Relative Humidity (%)"),
        yaxis2=dict(title="ET₀ (mm/day)", overlaying="y", side="right", showgrid=False),
    )
    return _apply_layout(fig, "Relative Humidity & Reference Evapotranspiration (ET₀)")


def chart_soil_texture(sand: float | None, silt: float | None, clay: float | None) -> go.Figure:
    """Donut chart of Sand / Silt / Clay soil texture fractions."""
    if sand is None or silt is None or clay is None:
        return _apply_layout(go.Figure(), "Soil Texture Composition (Unavailable)", height=290)

    fig = go.Figure(
        data=[
            go.Pie(
                labels=["Sand (%)", "Silt (%)", "Clay (%)"],
                values=[sand, silt, clay],
                hole=0.55,
                marker_colors=["#D97706", "#A16207", "#14532D"],
            )
        ]
    )
    return _apply_layout(fig, "Soil Texture Fractions", height=290)


def chart_soil_nutrients(soil_props: Dict[str, Any]) -> go.Figure:
    """Horizontal bar chart comparing NPK and Organic Carbon against sesame reference levels."""
    items = [
        ("Available N (kg/ha)", soil_props.get("soil_available_n_kg_ha"), 240.0),
        ("Available P (kg/ha)", soil_props.get("soil_available_p_kg_ha"), 22.0),
        ("Available K (kg/ha)", soil_props.get("soil_available_k_kg_ha"), 200.0),
        ("Organic Carbon (% × 100)", (soil_props.get("soil_organic_carbon_pct") or 0) * 100 if soil_props.get("soil_organic_carbon_pct") is not None else None, 60.0),
    ]
    labels, actuals, targets = [], [], []
    for lbl, val, tgt in items:
        if val is not None:
            labels.append(lbl)
            actuals.append(float(val))
            targets.append(tgt)

    fig = go.Figure()
    if not labels:
        return _apply_layout(fig, "Soil Nutrients (Unavailable — Enter Lab/SHC Data)", height=290)

    fig.add_trace(go.Bar(name="Farm Value", x=labels, y=actuals, marker_color=COLORS["primary"]))
    fig.add_trace(go.Bar(name="Sesame Reference", x=labels, y=targets, marker_color="#CBD5E1"))
    fig.update_layout(barmode="group")
    return _apply_layout(fig, "Soil Nutrient Profile vs Reference", height=290)


def chart_moisture_depth(moisture_data: Dict[str, Any]) -> go.Figure:
    """Depth-wise soil moisture bar chart (0-10, 10-30, 30-60, 60-100 cm)."""
    depths = ["0–10 cm", "10–30 cm", "30–60 cm", "60–100 cm"]
    keys = [
        "soil_moisture_0_10cm_pct_vwc",
        "soil_moisture_10_30cm_pct_vwc",
        "soil_moisture_30_60cm_pct_vwc",
        "soil_moisture_60_100cm_pct_vwc",
    ]
    vals = [moisture_data.get(k) for k in keys]
    clean_depths = [d for d, v in zip(depths, vals) if v is not None]
    clean_vals = [float(v) for v in vals if v is not None]

    fig = go.Figure()
    if not clean_vals:
        return _apply_layout(fig, "Soil Moisture Depth Profile (Unavailable)", height=300)

    fig.add_trace(
        go.Bar(
            x=clean_depths,
            y=clean_vals,
            marker_color=["#22C55E" if 12 <= v <= 28 else "#D97706" for v in clean_vals],
            text=[f"{v:.1f}%" for v in clean_vals],
            textposition="outside",
        )
    )
    fig.add_hline(y=12, line_dash="dash", line_color="#DC2626", annotation_text="Dry threshold (12%)")
    fig.add_hline(y=28, line_dash="dash", line_color="#0284C7", annotation_text="Wet threshold (28%)")
    fig.update_yaxes(title="Volumetric Water Content (% VWC)", range=[0, max(clean_vals + [35]) + 5])
    return _apply_layout(fig, "Root-Zone Soil Moisture by Depth", height=300)


def chart_monthly_climate(monthly_normals: List[Dict[str, Any]]) -> go.Figure:
    """Monthly historical climate normals from NASA POWER."""
    df = pd.DataFrame(monthly_normals)
    fig = go.Figure()
    if df.empty:
        return _apply_layout(fig, "Historical Monthly Climate (No Data)")

    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    df["month_name"] = df["month"].apply(lambda m: month_names[int(m) - 1] if 1 <= int(m) <= 12 else str(m))

    fig.add_trace(
        go.Bar(
            x=df["month_name"],
            y=df["rainfall_mm"],
            name="Mean Rainfall (mm)",
            marker_color="rgba(20, 83, 45, 0.72)",
            yaxis="y2",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["month_name"],
            y=df["temp_mean_c"],
            name="Mean Temp (°C)",
            line=dict(color="#D97706", width=2.5),
            mode="lines+markers",
        )
    )
    fig.update_layout(
        yaxis=dict(title="Temperature (°C)"),
        yaxis2=dict(title="Rainfall (mm)", overlaying="y", side="right", showgrid=False),
    )
    return _apply_layout(fig, "Historical Monthly Temperature & Rainfall Normals")


def chart_feature_importance(top_features: List[Dict[str, Any]]) -> go.Figure:
    """Horizontal bar chart of top ML model feature importances."""
    if not top_features:
        return _apply_layout(go.Figure(), "Feature Importance (Unavailable)", height=300)
    df = pd.DataFrame(top_features).sort_values("importance_pct", ascending=True)
    fig = px.bar(
        df,
        x="importance_pct",
        y="feature",
        orientation="h",
        color_discrete_sequence=[COLORS["primary"]],
    )
    fig.update_xaxes(title="Relative Importance (%)")
    fig.update_yaxes(title="")
    return _apply_layout(fig, "Top Features Driving Yield Prediction", height=340)
