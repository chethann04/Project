"""Data validation, cleaning, outlier clipping, and feature preprocessing pipelines."""

from __future__ import annotations

from typing import List, Tuple
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

DISCHARGE_NUMERIC_FEATURES: List[str] = [
    "age",
    "los_so_far_hours",
    "clinical_stability_score",
    "oxygen_dependency",
    "vitals_stable",
    "comorbidities_count",
    "severity_score",
    "readiness_score",
    "doctor_est_remaining_hours",
    "dept_historical_avg_los_hours",
    "admission_hour",
    "admission_dayofweek",
    "admission_month",
]

DISCHARGE_CATEGORICAL_FEATURES: List[str] = [
    "department",
    "admission_type",
    "diagnosis_category",
    "treatment_category",
    "bed_category",
    "mobility_status",
]

DISCHARGE_FEATURE_COLUMNS: List[str] = DISCHARGE_NUMERIC_FEATURES + DISCHARGE_CATEGORICAL_FEATURES

CLEANING_NUMERIC_FEATURES: List[str] = [
    "is_isolation",
    "dept_avg_cleaning_minutes",
    "maintenance_flag",
    "shift_hour",
    "dayofweek",
]

CLEANING_CATEGORICAL_FEATURES: List[str] = [
    "department",
    "bed_category",
    "cleaning_type",
]

CLEANING_FEATURE_COLUMNS: List[str] = CLEANING_NUMERIC_FEATURES + CLEANING_CATEGORICAL_FEATURES

FORBIDDEN_PII_COLUMNS = {
    "patient_name",
    "full_name",
    "name",
    "phone",
    "phone_number",
    "mrn",
    "patient_id",
    "ssn",
    "email",
    "address",
}


def sanitize_and_validate_discharge_df(df: pd.DataFrame) -> pd.DataFrame:
    """Validate required columns, drop any PII columns, handle missing values, and clip extreme outliers."""
    cleaned = df.copy()
    # Explicitly strip any accidental PII columns
    drop_cols = [c for c in cleaned.columns if c.lower() in FORBIDDEN_PII_COLUMNS]
    if drop_cols:
        cleaned = cleaned.drop(columns=drop_cols)

    required_target = "remaining_stay_hours"
    if required_target not in cleaned.columns:
        raise ValueError(f"Missing required target column: {required_target}")

    # Fill missing optional engineered features with safe defaults before pipeline imputation
    defaults = {
        "age": 50,
        "los_so_far_hours": 12.0,
        "clinical_stability_score": 5,
        "oxygen_dependency": 0,
        "vitals_stable": 1,
        "comorbidities_count": 1,
        "severity_score": 2,
        "readiness_score": 5,
        "doctor_est_remaining_hours": 24.0,
        "dept_historical_avg_los_hours": 60.0,
        "admission_hour": 10,
        "admission_dayofweek": 2,
        "admission_month": 6,
        "department": "General Medicine",
        "admission_type": "Elective",
        "diagnosis_category": "General",
        "treatment_category": "Medical",
        "bed_category": "Standard",
        "mobility_status": "Assisted",
    }
    for col, default_val in defaults.items():
        if col not in cleaned.columns:
            cleaned[col] = default_val

    cleaned = cleaned.dropna(subset=[required_target]).copy()
    cleaned[required_target] = pd.to_numeric(cleaned[required_target], errors="coerce")
    cleaned = cleaned.dropna(subset=[required_target]).copy()

    # Outlier filtering / clipping (IQR + clinical bounds 0.5h to 500h)
    cleaned = cleaned[(cleaned[required_target] >= 0.5) & (cleaned[required_target] <= 500.0)].copy()
    q1 = cleaned[required_target].quantile(0.01)
    q99 = cleaned[required_target].quantile(0.99)
    if pd.notna(q1) and pd.notna(q99) and q99 > q1:
        cleaned[required_target] = cleaned[required_target].clip(lower=max(0.5, float(q1)), upper=float(q99))

    if "admitted_at" in cleaned.columns:
        cleaned = cleaned.sort_values("admitted_at").reset_index(drop=True)

    return cleaned


def sanitize_and_validate_cleaning_df(df: pd.DataFrame) -> pd.DataFrame:
    """Validate and clean housekeeping duration dataset."""
    cleaned = df.copy()
    drop_cols = [c for c in cleaned.columns if c.lower() in FORBIDDEN_PII_COLUMNS]
    if drop_cols:
        cleaned = cleaned.drop(columns=drop_cols)

    required_target = "cleaning_duration_minutes"
    if required_target not in cleaned.columns:
        raise ValueError(f"Missing required target column: {required_target}")

    defaults = {
        "is_isolation": 0,
        "dept_avg_cleaning_minutes": 45.0,
        "maintenance_flag": 0,
        "shift_hour": 12,
        "dayofweek": 2,
        "department": "General Medicine",
        "bed_category": "Standard",
        "cleaning_type": "Standard Sanitization",
    }
    for col, default_val in defaults.items():
        if col not in cleaned.columns:
            cleaned[col] = default_val

    cleaned[required_target] = pd.to_numeric(cleaned[required_target], errors="coerce")
    cleaned = cleaned.dropna(subset=[required_target]).copy()
    cleaned = cleaned[(cleaned[required_target] >= 10) & (cleaned[required_target] <= 300)].copy()

    if "completed_at" in cleaned.columns:
        cleaned = cleaned.sort_values("completed_at").reset_index(drop=True)

    return cleaned


def build_preprocessor(numeric_features: List[str], categorical_features: List[str]) -> ColumnTransformer:
    """Create a scikit-learn ColumnTransformer for numeric + categorical features."""
    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, numeric_features),
            ("cat", categorical_transformer, categorical_features),
        ],
        remainder="drop",
    )


def time_based_split(df: pd.DataFrame, train_ratio: float = 0.8) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Split chronologically sorted records to prevent future data leakage."""
    split_idx = max(1, int(len(df) * train_ratio))
    if split_idx >= len(df):
        split_idx = len(df) - 1
    return df.iloc[:split_idx].copy(), df.iloc[split_idx:].copy()
