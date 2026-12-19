"""
Interactive Folium Map Component for SesameAI.
Supports GPS/manual marker placement, satellite/OSM tile switching,
and polygon boundary drawing/editing via folium.plugins.Draw.
"""
from __future__ import annotations

import folium
from folium.plugins import Draw


def build_farm_map(
    lat: float,
    lon: float,
    zoom: int = 15,
    existing_geojson: dict | None = None,
    enable_draw: bool = True,
) -> folium.Map:
    """Create a Folium map centered at (lat, lon) with satellite layer and optional Draw tools."""
    m = folium.Map(location=[lat, lon], zoom_start=zoom, control_scale=True)

    # OpenStreetMap & Esri World Imagery (Satellite)
    folium.TileLayer("OpenStreetMap", name="Street Map (OSM)").add_to(m)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery",
        name="Satellite Imagery",
        overlay=False,
        control=True,
    ).add_to(m)

    folium.Marker(
        location=[lat, lon],
        tooltip="Selected Farm Location",
        popup=f"Lat: {lat:.5f}, Lon: {lon:.5f}",
        icon=folium.Icon(color="green", icon="leaf", prefix="fa"),
    ).add_to(m)

    if existing_geojson:
        folium.GeoJson(
            existing_geojson,
            name="Saved Farm Boundary",
            style_function=lambda _: {
                "fillColor": "#22C55E",
                "color": "#14532D",
                "weight": 3,
                "fillOpacity": 0.25,
            },
        ).add_to(m)

    if enable_draw:
        Draw(
            export=False,
            position="topleft",
            draw_options={
                "polyline": False,
                "circle": False,
                "circlemarker": False,
                "marker": True,
                "rectangle": True,
                "polygon": {
                    "allowIntersection": False,
                    "shapeOptions": {
                        "color": "#14532D",
                        "fillColor": "#22C55E",
                        "fillOpacity": 0.28,
                    },
                },
            },
            edit_options={"edit": True, "remove": True},
        ).add_to(m)

    folium.LayerControl(position="topright").add_to(m)
    return m
