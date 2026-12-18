"""Unit tests for the BedFlow AI Machine Learning pipeline."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ml.datasets.synthetic_generator import generate_synthetic_datasets  # noqa: E402
from ml.prediction.predictor import BedTurnoverPredictor  # noqa: E402
from ml.preprocessing.pipeline import (  # noqa: E402
    sanitize_and_validate_cleaning_df,
    sanitize_and_validate_discharge_df,
    time_based_split,
)
from ml.training.trainer import train_and_persist_models  # noqa: E402


def test_pii_stripping_and_time_based_split():
    adm_df, clean_df = generate_synthetic_datasets(n_admissions=120, seed=7)
    # Inject forbidden PII columns to verify they are stripped automatically
    adm_df["patient_name"] = "Should Be Stripped"
    adm_df["phone_number"] = "555-0100"

    sanitized_adm = sanitize_and_validate_discharge_df(adm_df)
    assert "patient_name" not in sanitized_adm.columns
    assert "phone_number" not in sanitized_adm.columns
    assert len(sanitized_adm) > 100

    sanitized_clean = sanitize_and_validate_cleaning_df(clean_df)
    assert len(sanitized_clean) > 100

    train_df, val_df = time_based_split(sanitized_adm, train_ratio=0.8)
    assert train_df["admitted_at"].max() <= val_df["admitted_at"].min()


def test_low_data_falls_back_to_statistical_baseline(tmp_path):
    adm_df, clean_df = generate_synthetic_datasets(n_admissions=30, seed=11)
    result = train_and_persist_models(
        admissions_df=adm_df,
        cleaning_df=clean_df,
        artifacts_dir=tmp_path,
        min_records=60,
        is_synthetic=True,
    )
    assert result["discharge"]["is_baseline_fallback"] is True
    assert result["discharge"]["algorithm"] == "Statistical Baseline"


def test_full_ml_training_and_prediction_formula(tmp_path):
    adm_df, clean_df = generate_synthetic_datasets(n_admissions=240, seed=19)
    result = train_and_persist_models(
        admissions_df=adm_df,
        cleaning_df=clean_df,
        artifacts_dir=tmp_path,
        min_records=60,
        is_synthetic=True,
    )
    assert result["discharge"]["is_baseline_fallback"] is False
    assert result["discharge"]["metrics"]["mae"] > 0

    predictor = BedTurnoverPredictor(tmp_path)
    assert predictor.is_ready is True

    ref_time = datetime(2026, 12, 19, 8, 0, tzinfo=timezone.utc)
    pred = predictor.predict_turnover(
        discharge_features={
            "age": 62,
            "department": "Cardiology",
            "admission_type": "Urgent",
            "diagnosis_category": "Cardiovascular",
            "treatment_category": "Medical",
            "bed_category": "Telemetry",
            "los_so_far_hours": 36.0,
            "clinical_stability_score": 8,
            "mobility_status": "Independent",
            "oxygen_dependency": 0,
            "vitals_stable": 1,
            "comorbidities_count": 1,
            "severity_score": 2,
            "readiness_score": 8,
            "doctor_est_remaining_hours": 10.0,
            "dept_historical_avg_los_hours": 76.0,
            "admission_hour": 10,
            "admission_dayofweek": 2,
            "admission_month": 12,
        },
        cleaning_features={
            "department": "Cardiology",
            "bed_category": "Telemetry",
            "cleaning_type": "Standard Sanitization",
            "is_isolation": 0,
            "dept_avg_cleaning_minutes": 45,
            "maintenance_flag": 0,
            "shift_hour": 18,
            "dayofweek": 5,
        },
        operational_delay_minutes=15,
        reference_time=ref_time,
    )

    expected_ready = pred["predicted_discharge_at"] + timedelta(minutes=pred["predicted_cleaning_minutes"] + 15)
    assert abs((pred["predicted_bed_ready_at"] - expected_ready).total_seconds()) < 1.0
    assert pred["confidence_lower_at"] <= pred["predicted_discharge_at"] <= pred["confidence_upper_at"]
    assert len(pred["contributing_factors"]) >= 2
