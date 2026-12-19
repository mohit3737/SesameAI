"""
Preprocessing pipeline for SesameAI ML models.
Keeps all imputation and encoding inside scikit-learn ColumnTransformer
to prevent data leakage and handle missing real-world API fields gracefully.
"""
from __future__ import annotations

from typing import Any, Dict
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder

from ml.feature_config import ALL_MODEL_FEATURES, CATEGORICAL_FEATURES, NUMERIC_FEATURES


def build_preprocessor() -> ColumnTransformer:
    """Create a scikit-learn ColumnTransformer for numeric and categorical features."""
    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
        ]
    )

    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="constant", fill_value="Unknown")),
            (
                "encoder",
                OrdinalEncoder(
                    handle_unknown="use_encoded_value",
                    unknown_value=-1,
                ),
            ),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, NUMERIC_FEATURES),
            ("cat", categorical_transformer, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )


def prepare_inference_dataframe(feature_dict: Dict[str, Any]) -> pd.DataFrame:
    """
    Build a single-row DataFrame aligned to ALL_MODEL_FEATURES.
    Missing keys become NaN/None so the fitted pipeline imputer handles them cleanly.
    """
    row = {}
    for col in NUMERIC_FEATURES:
        val = feature_dict.get(col)
        try:
            row[col] = float(val) if val is not None and val != "" else np.nan
        except (TypeError, ValueError):
            row[col] = np.nan

    for col in CATEGORICAL_FEATURES:
        val = feature_dict.get(col)
        row[col] = str(val) if val is not None and str(val).strip() != "" else "Unknown"

    return pd.DataFrame([row], columns=ALL_MODEL_FEATURES)
