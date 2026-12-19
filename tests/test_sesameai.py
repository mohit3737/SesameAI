"""
Automated Test Suite for SesameAI.
Covers area calculation, coordinate validation, preprocessing, ML prediction,
production arithmetic, missing feature handling, dataset loading, and API failures.
"""
from __future__ import annotations

from unittest.mock import patch
import requests

from ml.predict import run_sesame_prediction
from ml.preprocessing import prepare_inference_dataframe
from services.climate_service import fetch_nasa_power_climate
from services.soil_service import fetch_soilgrids_profile
from services.weather_service import fetch_open_meteo_weather
from utils.calculations import calculate_polygon_area, calculate_total_production
from utils.demo_data import get_demo_scenarios, load_synthetic_sample
from utils.validators import validate_coordinates, validate_polygon_geojson


def test_coordinate_validation():
    assert validate_coordinates(22.05, 70.80)[0] is True
    assert validate_coordinates(95.0, 70.80)[0] is False
    assert validate_coordinates(22.05, 185.0)[0] is False
    assert validate_coordinates(0.0, 0.0)[0] is False
    assert validate_coordinates("invalid", 70.80)[0] is False


def test_polygon_area_calculation():
    # ~111m x 111m square near equator/India
    geojson = {
        "type": "Feature",
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [
                    [70.8000, 22.0500],
                    [70.8010, 22.0500],
                    [70.8010, 22.0510],
                    [70.8000, 22.0510],
                    [70.8000, 22.0500],
                ]
            ],
        },
    }
    ok, _ = validate_polygon_geojson(geojson)
    assert ok is True
    areas = calculate_polygon_area(geojson)
    assert 1.0 < areas["area_ha"] < 1.3
    assert areas["area_acres"] > areas["area_ha"]
    assert areas["area_sqm"] > 10_000


def test_total_production_calculation():
    prod = calculate_total_production(yield_kg_ha=800.0, farm_area_ha=2.5)
    assert prod["production_kg"] == 2000.0
    assert prod["production_quintals"] == 20.0
    assert prod["production_tonnes"] == 2.0


def test_preprocessing_missing_features():
    df = prepare_inference_dataframe({"soil_ph": 7.2, "state": "Gujarat"})
    assert df.shape[0] == 1
    assert df["soil_ph"].iloc[0] == 7.2
    assert df["season"].iloc[0] == "Unknown"


def test_yield_and_suitability_prediction():
    sc = get_demo_scenarios()[0]
    features = {
        "state": sc["state"],
        "season": sc["season"],
        **sc["soil"],
        **sc["weather"],
        **sc["moisture"],
        **sc["climate"],
        **sc["farming"],
    }
    res = run_sesame_prediction(features=features, farm_area_ha=2.0, prediction_stage="Pre-sowing")
    assert res["ok"] is True
    assert res["predicted_yield_kg_ha"] > 100.0
    assert res["production_kg"] == round(res["predicted_yield_kg_ha"] * 2.0, 2)
    assert res["suitability_class"] in {"Suitable", "Moderately Suitable", "Not Suitable"}
    assert res["weather_risk"]["level"] in {"Low", "Moderate", "High"}


def test_prediction_with_sparse_features():
    res = run_sesame_prediction(
        features={"state": "Gujarat", "season": "Kharif", "soil_ph": 7.1},
        farm_area_ha=1.5,
    )
    assert res["ok"] is True
    assert res["predicted_yield_kg_ha"] > 0


def test_dataset_loading():
    scenarios = get_demo_scenarios()
    assert len(scenarios) >= 2
    sample = load_synthetic_sample(n_rows=10)
    if not sample.empty:
        assert "yield_kg_ha" in sample.columns


def test_api_failure_handling():
    fetch_open_meteo_weather.clear()
    fetch_soilgrids_profile.clear()
    fetch_nasa_power_climate.clear()

    with patch("requests.get", side_effect=requests.Timeout("Simulated timeout")):
        w = fetch_open_meteo_weather(22.05, 70.80)
        s = fetch_soilgrids_profile(22.05, 70.80)
        c = fetch_nasa_power_climate(22.05, 70.80)

    assert w["ok"] is False and "timed out" in w["error"].lower()
    assert s["ok"] is False and "timed out" in s["error"].lower()
    assert c["ok"] is False and "timed out" in c["error"].lower()
