"""Model training, time-based validation, comparison, and persistence for BedFlow AI."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.ensemble import GradientBoostingRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.pipeline import Pipeline

from ml.evaluation.evaluator import evaluate_predictions
from ml.preprocessing.pipeline import (
    CLEANING_CATEGORICAL_FEATURES,
    CLEANING_FEATURE_COLUMNS,
    CLEANING_NUMERIC_FEATURES,
    DISCHARGE_CATEGORICAL_FEATURES,
    DISCHARGE_FEATURE_COLUMNS,
    DISCHARGE_NUMERIC_FEATURES,
    build_preprocessor,
    sanitize_and_validate_cleaning_df,
    sanitize_and_validate_discharge_df,
    time_based_split,
)

try:
    from xgboost import XGBRegressor  # type: ignore

    HAS_XGBOOST = True
except Exception:
    HAS_XGBOOST = False


class StatisticalBaselineModel(BaseEstimator, RegressorMixin):
    """Transparent grouped-median baseline used for benchmarking and low-data fallback."""

    def __init__(self, group_cols: Tuple[str, ...], fallback_col: str | None = None) -> None:
        self.group_cols = group_cols
        self.fallback_col = fallback_col
        self.group_medians_: Dict[Tuple[Any, ...], float] = {}
        self.fallback_medians_: Dict[Any, float] = {}
        self.global_median_: float = 24.0

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "StatisticalBaselineModel":
        df = X.copy()
        df["_target"] = np.asarray(y, dtype=float)
        self.global_median_ = float(df["_target"].median()) if len(df) else 24.0
        self.group_medians_ = {}
        for keys, grp in df.groupby(list(self.group_cols), dropna=False):
            key_tuple = keys if isinstance(keys, tuple) else (keys,)
            self.group_medians_[key_tuple] = float(grp["_target"].median())
        if self.fallback_col and self.fallback_col in df.columns:
            self.fallback_medians_ = {
                k: float(v) for k, v in df.groupby(self.fallback_col)["_target"].median().items()
            }
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        preds: List[float] = []
        for _, row in X.iterrows():
            key = tuple(row.get(c) for c in self.group_cols)
            if key in self.group_medians_:
                preds.append(self.group_medians_[key])
            elif self.fallback_col and row.get(self.fallback_col) in self.fallback_medians_:
                preds.append(self.fallback_medians_[row.get(self.fallback_col)])
            else:
                preds.append(self.global_median_)
        return np.asarray(preds, dtype=float)


def _compute_feature_importance(
    best_model: Any,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    feature_cols: List[str],
) -> Dict[str, float]:
    if isinstance(best_model, StatisticalBaselineModel):
        return {col: round(1.0 / len(best_model.group_cols), 4) if col in best_model.group_cols else 0.0 for col in feature_cols}
    try:
        perm = permutation_importance(
            best_model,
            X_val[feature_cols],
            y_val,
            n_repeats=5,
            random_state=42,
            scoring="neg_mean_absolute_error",
        )
        importances = np.maximum(0.0, perm.importances_mean)
        total = float(importances.sum()) or 1.0
        return {
            col: round(float(val / total), 4)
            for col, val in sorted(zip(feature_cols, importances), key=lambda x: x[1], reverse=True)
        }
    except Exception:
        return {col: round(1.0 / len(feature_cols), 4) for col in feature_cols}


def _train_model_suite(
    df: pd.DataFrame,
    feature_cols: List[str],
    numeric_cols: List[str],
    categorical_cols: List[str],
    target_col: str,
    baseline_group_cols: Tuple[str, ...],
    min_records: int,
    unit_divisor: float = 1.0,
) -> Dict[str, Any]:
    train_df, val_df = time_based_split(df, train_ratio=0.8)
    X_train, y_train = train_df[feature_cols], train_df[target_col]
    X_val, y_val = val_df[feature_cols], val_df[target_col]
    val_depts = val_df["department"] if "department" in val_df.columns else None

    candidates: List[Tuple[str, Any]] = [
        ("Statistical Baseline", StatisticalBaselineModel(group_cols=baseline_group_cols, fallback_col="department")),
    ]

    insufficient_data = len(df) < min_records
    if not insufficient_data:
        candidates.extend(
            [
                (
                    "Random Forest Regressor",
                    Pipeline(
                        [
                            ("prep", build_preprocessor(numeric_cols, categorical_cols)),
                            ("reg", RandomForestRegressor(n_estimators=120, max_depth=12, min_samples_leaf=4, random_state=42, n_jobs=1)),
                        ]
                    ),
                ),
                (
                    "Gradient Boosting Regressor",
                    Pipeline(
                        [
                            ("prep", build_preprocessor(numeric_cols, categorical_cols)),
                            ("reg", GradientBoostingRegressor(n_estimators=140, learning_rate=0.06, max_depth=4, random_state=42)),
                        ]
                    ),
                ),
                (
                    "HistGradientBoosting Regressor",
                    Pipeline(
                        [
                            ("prep", build_preprocessor(numeric_cols, categorical_cols)),
                            ("reg", HistGradientBoostingRegressor(max_iter=160, learning_rate=0.06, max_depth=6, random_state=42)),
                        ]
                    ),
                ),
            ]
        )
        if HAS_XGBOOST:
            candidates.append(
                (
                    "XGBoost Regressor",
                    Pipeline(
                        [
                            ("prep", build_preprocessor(numeric_cols, categorical_cols)),
                            ("reg", XGBRegressor(n_estimators=150, learning_rate=0.06, max_depth=5, random_state=42, n_jobs=1)),
                        ]
                    ),
                )
            )

    comparison: List[Dict[str, Any]] = []
    trained_models: Dict[str, Any] = {}
    metrics_by_name: Dict[str, Dict[str, Any]] = {}

    for name, estimator in candidates:
        estimator.fit(X_train, y_train)
        preds = np.maximum(0.5, estimator.predict(X_val))
        metrics = evaluate_predictions(y_val, preds, departments=val_depts, unit_divisor=unit_divisor)
        comparison.append(
            {
                "algorithm": name,
                "mae": metrics["mae"],
                "rmse": metrics["rmse"],
                "r2": metrics["r2"],
                "mean_error": metrics["mean_error"],
                "validation_samples": metrics["validation_samples"],
            }
        )
        trained_models[name] = estimator
        metrics_by_name[name] = metrics

    comparison.sort(key=lambda x: x["mae"])
    best_name = comparison[0]["algorithm"]
    best_estimator = trained_models[best_name]
    best_metrics = metrics_by_name[best_name]
    feature_importance = _compute_feature_importance(best_estimator, X_val, y_val, feature_cols)

    return {
        "best_algorithm": best_name,
        "is_baseline_fallback": insufficient_data or best_name == "Statistical Baseline",
        "estimator": best_estimator,
        "metrics": best_metrics,
        "comparison": comparison,
        "feature_importance": feature_importance,
        "training_records": int(len(df)),
        "train_split_records": int(len(train_df)),
        "validation_split_records": int(len(val_df)),
    }


def train_and_persist_models(
    admissions_df: pd.DataFrame,
    cleaning_df: pd.DataFrame,
    artifacts_dir: str | Path,
    min_records: int = 60,
    is_synthetic: bool = True,
    version_prefix: Optional[str] = None,
) -> Dict[str, Any]:
    """Train both discharge and cleaning models, evaluate, select winners, and persist bundles."""
    out_dir = Path(artifacts_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    clean_adm = sanitize_and_validate_discharge_df(admissions_df)
    clean_hk = sanitize_and_validate_cleaning_df(cleaning_df)

    ts_tag = version_prefix or datetime.now(timezone.utc).strftime("v%Y%m%d_%H%M%S")

    discharge_result = _train_model_suite(
        df=clean_adm,
        feature_cols=DISCHARGE_FEATURE_COLUMNS,
        numeric_cols=DISCHARGE_NUMERIC_FEATURES,
        categorical_cols=DISCHARGE_CATEGORICAL_FEATURES,
        target_col="remaining_stay_hours",
        baseline_group_cols=("department", "admission_type"),
        min_records=min_records,
        unit_divisor=1.0,
    )

    cleaning_result = _train_model_suite(
        df=clean_hk,
        feature_cols=CLEANING_FEATURE_COLUMNS,
        numeric_cols=CLEANING_NUMERIC_FEATURES,
        categorical_cols=CLEANING_CATEGORICAL_FEATURES,
        target_col="cleaning_duration_minutes",
        baseline_group_cols=("department", "bed_category"),
        min_records=min_records,
        unit_divisor=60.0,  # metrics also expressed in hours for unified DB columns, plus raw minutes stored
    )

    discharge_version = f"discharge_{ts_tag}"
    cleaning_version = f"cleaning_{ts_tag}"

    discharge_path = out_dir / f"{discharge_version}.joblib"
    cleaning_path = out_dir / f"{cleaning_version}.joblib"

    discharge_bundle = {
        "version_tag": discharge_version,
        "model_type": "discharge_duration",
        "algorithm": discharge_result["best_algorithm"],
        "is_baseline_fallback": discharge_result["is_baseline_fallback"],
        "is_synthetic_trained": is_synthetic,
        "feature_columns": DISCHARGE_FEATURE_COLUMNS,
        "estimator": discharge_result["estimator"],
        "metrics": discharge_result["metrics"],
        "comparison": discharge_result["comparison"],
        "feature_importance": discharge_result["feature_importance"],
        "training_records_count": discharge_result["training_records"],
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    cleaning_bundle = {
        "version_tag": cleaning_version,
        "model_type": "cleaning_duration",
        "algorithm": cleaning_result["best_algorithm"],
        "is_baseline_fallback": cleaning_result["is_baseline_fallback"],
        "is_synthetic_trained": is_synthetic,
        "feature_columns": CLEANING_FEATURE_COLUMNS,
        "estimator": cleaning_result["estimator"],
        "metrics": cleaning_result["metrics"],
        "comparison": cleaning_result["comparison"],
        "feature_importance": cleaning_result["feature_importance"],
        "training_records_count": cleaning_result["training_records"],
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }

    joblib.dump(discharge_bundle, discharge_path)
    joblib.dump(cleaning_bundle, cleaning_path)

    # Update active manifest
    manifest = {
        "active_discharge_version": discharge_version,
        "active_discharge_path": str(discharge_path),
        "active_cleaning_version": cleaning_version,
        "active_cleaning_path": str(cleaning_path),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    (out_dir / "active_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {
        "discharge": {
            "version_tag": discharge_version,
            "artifact_path": str(discharge_path),
            "algorithm": discharge_result["best_algorithm"],
            "is_baseline_fallback": discharge_result["is_baseline_fallback"],
            "is_synthetic_trained": is_synthetic,
            "training_records_count": discharge_result["training_records"],
            "metrics": discharge_result["metrics"],
            "comparison": discharge_result["comparison"],
            "feature_importance": discharge_result["feature_importance"],
        },
        "cleaning": {
            "version_tag": cleaning_version,
            "artifact_path": str(cleaning_path),
            "algorithm": cleaning_result["best_algorithm"],
            "is_baseline_fallback": cleaning_result["is_baseline_fallback"],
            "is_synthetic_trained": is_synthetic,
            "training_records_count": cleaning_result["training_records"],
            "metrics": cleaning_result["metrics"],
            "comparison": cleaning_result["comparison"],
            "feature_importance": cleaning_result["feature_importance"],
        },
    }
