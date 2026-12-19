"""
Reproducible ML Training Pipeline for SesameAI.
Uses strict temporal split (train: 2000-2018, val: 2019-2021, test: 2022-2025)
on SesameAI_400K_Enhanced_Model_Dataset.csv (synthetic demonstration dataset).
Compares CatBoost, XGBoost, LightGBM, and RandomForest, selects by validation RMSE,
and saves fitted pipelines + metadata to models/.
"""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any, Dict

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder

from config import MODELS_DIR, SYNTHETIC_DATASET_PATH
from ml.evaluate import evaluate_classification, evaluate_regression
from ml.feature_config import (
    ALL_MODEL_FEATURES,
    SUITABILITY_TARGET,
    YIELD_TARGET,
)
from ml.preprocessing import build_preprocessor
from utils.helpers import utc_now_iso

logger = logging.getLogger(__name__)


def _build_regressors(random_state: int = 42) -> Dict[str, Any]:
    models: Dict[str, Any] = {
        "RandomForestRegressor": RandomForestRegressor(
            n_estimators=80,
            max_depth=14,
            n_jobs=-1,
            random_state=random_state,
        )
    }
    try:
        from catboost import CatBoostRegressor
        models["CatBoostRegressor"] = CatBoostRegressor(
            iterations=350,
            depth=6,
            learning_rate=0.07,
            loss_function="RMSE",
            random_seed=random_state,
            verbose=0,
        )
    except ImportError:
        logger.warning("CatBoost not installed; skipping CatBoostRegressor.")

    try:
        from xgboost import XGBRegressor
        models["XGBRegressor"] = XGBRegressor(
            n_estimators=250,
            max_depth=6,
            learning_rate=0.07,
            subsample=0.85,
            colsample_bytree=0.85,
            n_jobs=-1,
            random_state=random_state,
        )
    except ImportError:
        logger.warning("XGBoost not installed; skipping XGBRegressor.")

    try:
        from lightgbm import LGBMRegressor
        models["LGBMRegressor"] = LGBMRegressor(
            n_estimators=250,
            max_depth=8,
            learning_rate=0.07,
            n_jobs=-1,
            random_state=random_state,
            verbose=-1,
        )
    except ImportError:
        logger.warning("LightGBM not installed; skipping LGBMRegressor.")

    return models


def _extract_feature_importances(pipeline: Pipeline) -> list[dict]:
    """Extract top 12 feature importances from a fitted Pipeline."""
    model = pipeline.named_steps["model"]
    importances = getattr(model, "feature_importances_", None)
    if importances is None:
        return []
    pairs = sorted(
        zip(ALL_MODEL_FEATURES, [float(x) for x in importances]),
        key=lambda kv: kv[1],
        reverse=True,
    )
    total = sum(v for _, v in pairs) or 1.0
    return [
        {"feature": name, "importance_pct": round((val / total) * 100.0, 2)}
        for name, val in pairs[:12]
    ]


def train_all(
    dataset_path: Path = SYNTHETIC_DATASET_PATH,
    models_dir: Path = MODELS_DIR,
    max_rows: int = 80000,
) -> Dict[str, Any]:
    """Run full training, validation comparison, test evaluation, and artifact saving."""
    if not dataset_path.exists():
        raise FileNotFoundError(f"Dataset not found at {dataset_path}")

    models_dir.mkdir(parents=True, exist_ok=True)
    use_cols = list(dict.fromkeys(ALL_MODEL_FEATURES + [YIELD_TARGET, SUITABILITY_TARGET, "recommended_split"]))
    logger.info("Loading up to %d rows from %s...", max_rows, dataset_path)
    df = pd.read_csv(dataset_path, usecols=use_cols, nrows=max_rows)

    train_df = df[df["recommended_split"] == "train"].copy()
    val_df = df[df["recommended_split"] == "validation"].copy()
    test_df = df[df["recommended_split"] == "test"].copy()

    if train_df.empty or val_df.empty or test_df.empty:
        raise ValueError("Temporal splits (train/validation/test) must all be non-empty.")

    X_train, y_train = train_df[ALL_MODEL_FEATURES], train_df[YIELD_TARGET].values
    X_val, y_val = val_df[ALL_MODEL_FEATURES], val_df[YIELD_TARGET].values
    X_test, y_test = test_df[ALL_MODEL_FEATURES], test_df[YIELD_TARGET].values

    # 1. Compare Yield Regressors on Validation Split
    regressors = _build_regressors()
    comparison: Dict[str, Dict[str, float]] = {}
    fitted_pipelines: Dict[str, Pipeline] = {}

    for name, estimator in regressors.items():
        logger.info("Training %s...", name)
        pipe = Pipeline([
            ("preprocessor", build_preprocessor()),
            ("model", estimator),
        ])
        pipe.fit(X_train, y_train)
        val_pred = pipe.predict(X_val)
        metrics = evaluate_regression(y_val, val_pred)
        comparison[name] = metrics
        fitted_pipelines[name] = pipe
        logger.info("%s validation metrics: %s", name, metrics)

    best_name = min(comparison, key=lambda k: comparison[k]["rmse"])
    best_yield_pipe = fitted_pipelines[best_name]
    test_pred = best_yield_pipe.predict(X_test)
    yield_test_metrics = evaluate_regression(y_test, test_pred)

    # Residual std on validation for empirical uncertainty interval
    val_residuals = y_val - best_yield_pipe.predict(X_val)
    residual_std = round(float(np.std(val_residuals)), 2)

    joblib.dump(best_yield_pipe, models_dir / "yield_model.joblib", compress=3)

    # 2. Train Cultivation Suitability Classifier
    le = LabelEncoder()
    y_suit_train = le.fit_transform(train_df[SUITABILITY_TARGET].astype(str))
    y_suit_test = le.transform(test_df[SUITABILITY_TARGET].astype(str))

    try:
        from catboost import CatBoostClassifier
        suit_est = CatBoostClassifier(
            iterations=250,
            depth=6,
            learning_rate=0.08,
            random_seed=42,
            verbose=0,
        )
        suit_name = "CatBoostClassifier"
    except ImportError:
        suit_est = RandomForestClassifier(n_estimators=100, max_depth=14, n_jobs=-1, random_state=42)
        suit_name = "RandomForestClassifier"

    suit_pipe = Pipeline([
        ("preprocessor", build_preprocessor()),
        ("model", suit_est),
    ])
    suit_pipe.fit(X_train, y_suit_train)
    suit_test_pred = suit_pipe.predict(X_test).ravel()
    suit_test_metrics = evaluate_classification(y_suit_test, suit_test_pred)

    joblib.dump(suit_pipe, models_dir / "suitability_model.joblib", compress=3)
    joblib.dump(le, models_dir / "suitability_label_encoder.joblib", compress=3)

    metadata = {
        "model_version": "SesameAI_Demo_v1.0",
        "trained_at": utc_now_iso(),
        "dataset_name": dataset_path.name,
        "rows_used": len(df),
        "split_counts": {
            "train": len(train_df),
            "validation": len(val_df),
            "test": len(test_df),
        },
        "is_synthetic_training": True,
        "transparency_notice": (
            "Demonstration models trained on SesameAI_400K_Enhanced_Model_Dataset.csv "
            "(synthetic scenario data). Validation/test scores reflect simulator relationships, "
            "not real-world farm harvest accuracy."
        ),
        "selected_yield_model": best_name,
        "yield_validation_comparison": comparison,
        "yield_test_metrics": yield_test_metrics,
        "yield_residual_std_kg_ha": residual_std,
        "suitability_model": suit_name,
        "suitability_classes": list(le.classes_),
        "suitability_test_metrics": suit_test_metrics,
        "top_yield_features": _extract_feature_importances(best_yield_pipe),
        "features": ALL_MODEL_FEATURES,
    }

    (models_dir / "model_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    logger.info("Saved models and metadata to %s", models_dir)
    return metadata


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    parser = argparse.ArgumentParser(description="Train SesameAI demonstration models.")
    parser.add_argument("--max-rows", type=int, default=80000, help="Number of CSV rows to load.")
    args = parser.parse_args()
    meta = train_all(max_rows=args.max_rows)
    print(json.dumps({
        "selected_yield_model": meta["selected_yield_model"],
        "yield_test_metrics": meta["yield_test_metrics"],
        "suitability_test_metrics": meta["suitability_test_metrics"],
    }, indent=2))
