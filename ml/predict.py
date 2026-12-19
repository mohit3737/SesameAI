"""
Inference & Agronomic Risk Analysis Module for SesameAI.
Loads trained joblib pipelines, handles missing features gracefully,
separates Pre-sowing vs During-season prediction stages, and provides
transparent Weather Risk & Suitability explanations.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np

from config import MODELS_DIR, SESAME_AGRONOMY
from ml.preprocessing import prepare_inference_dataframe
from utils.calculations import calculate_total_production

logger = logging.getLogger(__name__)


def load_model_artifacts(models_dir: Path = MODELS_DIR) -> Dict[str, Any]:
    """Load trained yield model, suitability model, label encoder, and metadata."""
    yield_path = models_dir / "yield_model.joblib"
    suit_path = models_dir / "suitability_model.joblib"
    le_path = models_dir / "suitability_label_encoder.joblib"
    meta_path = models_dir / "model_metadata.json"

    if not (yield_path.exists() and suit_path.exists() and le_path.exists()):
        return {
            "ok": False,
            "error": (
                "Trained model artifacts not found in models/. "
                "Run `python -m ml.train_models` to train and save the models."
            ),
        }

    try:
        metadata = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        return {
            "ok": True,
            "yield_model": joblib.load(yield_path),
            "suitability_model": joblib.load(suit_path),
            "label_encoder": joblib.load(le_path),
            "metadata": metadata,
        }
    except Exception as exc:
        logger.error("Failed loading model artifacts: %s", exc)
        return {"ok": False, "error": f"Model loading error: {exc}"}


def analyze_weather_risk(features: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transparent, rule-based agricultural weather risk analysis for sesame.
    Returns Low, Moderate, or High with specific agronomic reasons and i18n keys.
    """
    risk_points = 0
    reasons: List[str] = []
    reason_keys: List[tuple[str, dict]] = []

    tmax = features.get("forecast_next_7d_max_temperature_c") or features.get("current_max_temperature_c")
    tmin = features.get("current_min_temperature_c")
    fc_rain_7d = features.get("forecast_next_7d_rainfall_mm")
    hist_rain = features.get("historical_season_rainfall_normal_mm")
    rh = features.get("forecast_next_7d_mean_humidity_pct") or features.get("current_relative_humidity_pct")
    moisture = features.get("soil_moisture_0_10cm_pct_vwc")

    if tmax is not None and float(tmax) >= SESAME_AGRONOMY["critical_heat_temp_c"]:
        risk_points += 2
        reasons.append(f"High temperature stress ({tmax:.1f} °C >= 40 °C) can reduce flowering and capsule set.")
        reason_keys.append(("reason_heat_high", {"val": f"{tmax:.1f}"}))
    elif tmax is not None and float(tmax) >= 37.0:
        risk_points += 1
        reasons.append(f"Elevated daytime heat ({tmax:.1f} °C) increases evaporative demand.")
        reason_keys.append(("reason_heat_mod", {"val": f"{tmax:.1f}"}))

    if tmin is not None and float(tmin) <= SESAME_AGRONOMY["critical_cold_temp_c"]:
        risk_points += 2
        reasons.append(f"Low temperature ({tmin:.1f} °C <= 15 °C) slows sesame germination and vegetative growth.")
        reason_keys.append(("reason_cold", {"val": f"{tmin:.1f}"}))

    if fc_rain_7d is not None and float(fc_rain_7d) >= 90.0:
        risk_points += 2
        reasons.append(f"Heavy 7-day rainfall forecast ({fc_rain_7d:.1f} mm) poses waterlogging and root-rot risk.")
        reason_keys.append(("reason_rain_heavy", {"val": f"{fc_rain_7d:.1f}"}))
    elif fc_rain_7d is not None and float(fc_rain_7d) <= 5.0 and (moisture is not None and float(moisture) < 11.0):
        risk_points += 2
        reasons.append("Low 7-day rainfall combined with dry topsoil (<11% VWC) indicates moisture stress risk.")
        reason_keys.append(("reason_dry_stress", {}))

    if hist_rain is not None and float(hist_rain) < 250.0:
        risk_points += 1
        reasons.append(f"Low seasonal rainfall normal ({hist_rain:.0f} mm) requires supplemental irrigation planning.")
        reason_keys.append(("reason_rain_low", {"val": f"{hist_rain:.0f}"}))

    if rh is not None and float(rh) >= 85.0:
        risk_points += 1
        reasons.append(f"High relative humidity ({rh:.0f}%) increases sensitivity to dampness-related stress.")
        reason_keys.append(("reason_humid", {"val": f"{rh:.0f}"}))

    if risk_points >= 3:
        level = "High"
    elif risk_points >= 1:
        level = "Moderate"
    else:
        level = "Low"
        reasons.append("Temperature, rainfall, and moisture indicators are within favourable bounds for sesame.")
        reason_keys.append(("reason_weather_ok", {}))

    return {"level": level, "score_points": risk_points, "reasons": reasons, "reason_keys": reason_keys}


def explain_suitability_factors(features: Dict[str, Any]) -> Tuple[List[str], List[str], List[tuple[str, dict]], List[tuple[str, dict]]]:
    """Return (positives, suggestions, positive_keys, suggestion_keys) for sesame cultivation."""
    positives: List[str] = []
    suggestions: List[str] = []
    pos_keys: List[tuple[str, dict]] = []
    sug_keys: List[tuple[str, dict]] = []

    ph = features.get("soil_ph")
    if ph is not None:
        ph_f = float(ph)
        if 5.5 <= ph_f <= 8.0:
            positives.append(f"Soil pH ({ph_f:.2f}) is within the preferred 5.5–8.0 range for sesame.")
            pos_keys.append(("pos_ph_ok", {"val": f"{ph_f:.2f}"}))
        else:
            suggestions.append(f"Soil pH ({ph_f:.2f}) is outside 5.5–8.0; consider lime (if acidic) or gypsum/organic matter (if alkaline).")
            sug_keys.append(("sug_ph_out", {"val": f"{ph_f:.2f}"}))

    drainage = str(features.get("soil_drainage_class", ""))
    if drainage == "well_or_moderate":
        positives.append("Well-to-moderately drained soil supports sesame's sensitivity to waterlogging.")
        pos_keys.append(("pos_drain_ok", {}))
    elif drainage == "poor_or_limited":
        suggestions.append("Poor/limited soil drainage detected; use raised beds or ridge-and-furrow planting.")
        sug_keys.append(("sug_drain_poor", {}))

    temp = features.get("current_temperature_c") or features.get("historical_season_mean_temperature_c")
    if temp is not None:
        t_f = float(temp)
        if 25.0 <= t_f <= 35.0:
            positives.append(f"Temperature ({t_f:.1f} °C) is optimal for sesame growth.")
            pos_keys.append(("pos_temp_ok", {"val": f"{t_f:.1f}"}))
        elif t_f < 22.0:
            suggestions.append(f"Cool temperature ({t_f:.1f} °C) may delay emergence; wait for warmer sowing window.")
            sug_keys.append(("sug_temp_cool", {"val": f"{t_f:.1f}"}))

    soc = features.get("soil_organic_carbon_pct")
    if soc is not None and float(soc) < 0.5:
        suggestions.append(f"Low organic carbon ({soc:.2f}%); incorporate farmyard manure (FYM) or compost before sowing.")
        sug_keys.append(("sug_soc_low", {"val": f"{soc:.2f}"}))

    n_app = features.get("nitrogen_applied_kg_ha")
    if n_app is not None and float(n_app) < 25.0:
        suggestions.append("Low planned nitrogen; split nitrogen application (basal + 30 DAS) improves capsule formation.")
        sug_keys.append(("sug_n_low", {}))

    return positives, suggestions, pos_keys, sug_keys


def run_sesame_prediction(
    features: Dict[str, Any],
    farm_area_ha: float,
    prediction_stage: str = "Pre-sowing",
    models_dir: Path = MODELS_DIR,
) -> Dict[str, Any]:
    """
    Run end-to-end suitability classification, yield regression,
    total production calculation, and weather risk analysis.
    """
    artifacts = load_model_artifacts(models_dir)
    if not artifacts["ok"]:
        return artifacts

    X_row = prepare_inference_dataframe(features)
    yield_model = artifacts["yield_model"]
    suit_model = artifacts["suitability_model"]
    le = artifacts["label_encoder"]
    meta = artifacts.get("metadata", {})

    pred_yield = round(max(50.0, float(yield_model.predict(X_row)[0])), 1)
    residual_std = float(meta.get("yield_residual_std_kg_ha", 75.0))
    lower_yield = max(0.0, round(pred_yield - 1.28 * residual_std, 1))
    upper_yield = round(pred_yield + 1.28 * residual_std, 1)

    suit_idx = int(np.asarray(suit_model.predict(X_row)).ravel()[0])
    suit_raw = str(le.inverse_transform([suit_idx])[0])
    suit_label = suit_raw.replace("_", " ").replace("Unsuitable", "Not Suitable")
    if suit_label == "Moderately suitable":
        suit_label = "Moderately Suitable"

    suit_conf = None
    if hasattr(suit_model, "predict_proba"):
        probs = suit_model.predict_proba(X_row)[0]
        suit_conf = round(float(np.max(probs)) * 100.0, 1)

    production = calculate_total_production(pred_yield, farm_area_ha)
    weather_risk = analyze_weather_risk(features)
    positives, suggestions, pos_keys, sug_keys = explain_suitability_factors(features)

    return {
        "ok": True,
        "prediction_stage": prediction_stage,
        "suitability_class": suit_label,
        "suitability_confidence_pct": suit_conf,
        "predicted_yield_kg_ha": round(pred_yield, 1),
        "yield_lower_kg_ha": lower_yield,
        "yield_upper_kg_ha": upper_yield,
        "farm_area_ha": round(float(farm_area_ha), 4),
        "production_kg": production["production_kg"],
        "production_quintals": production["production_quintals"],
        "production_tonnes": production["production_tonnes"],
        "weather_risk": weather_risk,
        "positive_factors": positives,
        "suggestions": suggestions,
        "positive_keys": pos_keys,
        "suggestion_keys": sug_keys,
        "top_features": meta.get("top_yield_features", []),
        "model_version": meta.get("model_version", "SesameAI_Demo_v1.0"),
        "selected_yield_model": meta.get("selected_yield_model", "Regressor"),
        "is_demonstration_model": True,
        "transparency_notice": meta.get("transparency_notice", "Demonstration model trained on synthetic data."),
    }
