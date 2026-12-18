"""Synthetic hospital operational dataset generator for BedFlow AI.

Generates realistic, de-identified historical admission, discharge, and
housekeeping cleaning records for model development and demonstration.
No real patient identifiers or PII are ever generated or used.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Tuple
import numpy as np
import pandas as pd

DEPARTMENTS = {
    "Cardiology": {"base_los_h": 76.0, "base_clean_m": 45.0, "code": "CARD"},
    "Orthopedics": {"base_los_h": 92.0, "base_clean_m": 50.0, "code": "ORTH"},
    "General Medicine": {"base_los_h": 64.0, "base_clean_m": 40.0, "code": "GMED"},
    "ICU": {"base_los_h": 118.0, "base_clean_m": 75.0, "code": "ICU"},
    "Emergency": {"base_los_h": 26.0, "base_clean_m": 35.0, "code": "EMER"},
    "Pediatrics": {"base_los_h": 48.0, "base_clean_m": 42.0, "code": "PEDS"},
}

ADMISSION_TYPES = ["Emergency", "Urgent", "Elective", "Transfer"]
DIAGNOSIS_CATEGORIES = [
    "Cardiovascular",
    "Musculoskeletal",
    "Respiratory",
    "Infectious",
    "Neurological",
    "Gastrointestinal",
    "Pediatric Care",
]
TREATMENT_CATEGORIES = ["Medical", "Surgical", "Observation", "Intensive Care", "Rehabilitation"]
MOBILITY_STATUSES = ["Independent", "Assisted", "Bedbound"]
BED_CATEGORIES = ["Standard", "Telemetry", "ICU", "Isolation", "Pediatric"]
CLEANING_TYPES = ["Standard Sanitization", "Deep Sanitization", "Isolation Terminal Clean"]


def generate_synthetic_datasets(
    n_admissions: int = 1200,
    seed: int = 42,
    output_dir: str | Path | None = None,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Generate realistic de-identified historical admission and cleaning DataFrames."""
    rng = np.random.default_rng(seed)
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    start_window = now - timedelta(days=210)

    dept_names = list(DEPARTMENTS.keys())
    dept_weights = [0.18, 0.16, 0.26, 0.12, 0.16, 0.12]

    admissions_rows = []
    cleaning_rows = []

    for i in range(n_admissions):
        dept = str(rng.choice(dept_names, p=dept_weights))
        dept_cfg = DEPARTMENTS[dept]

        adm_offset_hours = float(rng.uniform(0, 200 * 24))
        admitted_at = start_window + timedelta(hours=adm_offset_hours)
        admission_hour = admitted_at.hour
        admission_dow = admitted_at.weekday()
        admission_month = admitted_at.month

        if dept == "Pediatrics":
            age = int(rng.integers(1, 18))
            diag_cat = "Pediatric Care"
            bed_cat = "Pediatric"
        else:
            age = int(np.clip(rng.normal(56, 18), 18, 95))
            diag_cat = str(rng.choice(DIAGNOSIS_CATEGORIES[:-1]))
            if dept == "ICU":
                bed_cat = "ICU"
            elif dept == "Cardiology":
                bed_cat = str(rng.choice(["Telemetry", "Standard"], p=[0.65, 0.35]))
            else:
                bed_cat = str(rng.choice(["Standard", "Isolation", "Telemetry"], p=[0.74, 0.14, 0.12]))

        adm_type = str(
            rng.choice(
                ADMISSION_TYPES,
                p=[0.48, 0.22, 0.20, 0.10] if dept in ("Emergency", "ICU") else [0.28, 0.24, 0.38, 0.10],
            )
        )
        treatment_cat = str(
            rng.choice(
                TREATMENT_CATEGORIES,
                p=[0.30, 0.25, 0.10, 0.25, 0.10] if dept == "ICU" else [0.42, 0.26, 0.14, 0.06, 0.12],
            )
        )

        severity = int(np.clip(rng.integers(1, 6) + (1 if dept == "ICU" else 0), 1, 5))
        comorbidities = int(np.clip(rng.poisson(1.4 + (age > 65) * 1.1), 0, 7))
        oxygen_dep = bool(rng.random() < (0.55 if dept == "ICU" else 0.18))
        vitals_stable = bool(rng.random() < (0.58 if dept == "ICU" else 0.86))
        stability_score = int(
            np.clip(
                round(9 - severity * 1.1 - oxygen_dep * 1.5 - (not vitals_stable) * 1.8 + rng.normal(0, 1.0)),
                1,
                10,
            )
        )
        mobility = str(
            rng.choice(
                MOBILITY_STATUSES,
                p=[0.15, 0.35, 0.50] if stability_score <= 4 else ([0.45, 0.40, 0.15] if stability_score <= 7 else [0.75, 0.20, 0.05]),
            )
        )
        readiness_score = int(np.clip(round(stability_score * 0.85 + rng.normal(0.5, 1.2)), 1, 10))

        # True total length of stay (hours) driven by clinical + operational features
        type_mult = {"Emergency": 1.12, "Urgent": 1.05, "Elective": 0.84, "Transfer": 1.18}[adm_type]
        treat_mult = {
            "Medical": 1.0,
            "Surgical": 1.22,
            "Observation": 0.55,
            "Intensive Care": 1.38,
            "Rehabilitation": 1.15,
        }[treatment_cat]
        seasonal_mult = 1.08 if admission_month in (11, 12, 1, 2) else 1.0
        weekend_delay = 6.5 if admission_dow >= 4 else 0.0

        total_los_hours = (
            dept_cfg["base_los_h"] * type_mult * treat_mult * seasonal_mult
            + max(0, age - 50) * 0.38
            + comorbidities * 5.8
            + severity * 8.5
            + (14.0 if oxygen_dep else 0.0)
            + (12.0 if not vitals_stable else 0.0)
            + (8.5 if mobility == "Bedbound" else (3.0 if mobility == "Assisted" else 0.0))
            - stability_score * 3.2
            + weekend_delay
            + rng.normal(0, 7.5)
        )
        total_los_hours = float(np.clip(total_los_hours, 6.0, 360.0))

        # Simulate a mid-stay observation snapshot (length of stay so far)
        progress_fraction = float(rng.uniform(0.25, 0.85))
        los_so_far_hours = round(total_los_hours * progress_fraction, 2)
        remaining_stay_hours = round(max(1.0, total_los_hours - los_so_far_hours), 2)

        # Doctor's estimate is an imprecise early planning signal (noisy + occasional rounding), NOT the target
        doctor_est_remaining = round(
            max(2.0, remaining_stay_hours * rng.uniform(0.65, 1.35) + rng.normal(0.0, 11.0)),
            2,
        )

        actual_discharge_at = admitted_at + timedelta(hours=total_los_hours)
        is_isolation = bed_cat == "Isolation" or (rng.random() < 0.08)
        cleaning_type = (
            "Isolation Terminal Clean"
            if is_isolation
            else ("Deep Sanitization" if dept in ("ICU", "Orthopedics") and rng.random() < 0.45 else "Standard Sanitization")
        )
        maintenance_flag = bool(rng.random() < 0.06)
        shift_hour = actual_discharge_at.hour
        night_shift_delay = 8.0 if (shift_hour >= 22 or shift_hour < 6) else 0.0

        cleaning_minutes = (
            dept_cfg["base_clean_m"]
            + (28.0 if cleaning_type == "Isolation Terminal Clean" else (14.0 if cleaning_type == "Deep Sanitization" else 0.0))
            + (18.0 if bed_cat == "ICU" else 0.0)
            + (25.0 if maintenance_flag else 0.0)
            + night_shift_delay
            + rng.normal(0, 5.0)
        )
        cleaning_minutes = int(np.clip(round(cleaning_minutes), 18, 165))
        actual_bed_ready_at = actual_discharge_at + timedelta(minutes=cleaning_minutes)

        admissions_rows.append(
            {
                "record_index": i + 1,
                "age": age,
                "department": dept,
                "admission_type": adm_type,
                "diagnosis_category": diag_cat,
                "treatment_category": treatment_cat,
                "bed_category": bed_cat,
                "admitted_at": admitted_at.isoformat(),
                "actual_discharge_at": actual_discharge_at.isoformat(),
                "los_so_far_hours": los_so_far_hours,
                "clinical_stability_score": stability_score,
                "mobility_status": mobility,
                "oxygen_dependency": int(oxygen_dep),
                "vitals_stable": int(vitals_stable),
                "comorbidities_count": comorbidities,
                "severity_score": severity,
                "readiness_score": readiness_score,
                "doctor_est_remaining_hours": doctor_est_remaining,
                "dept_historical_avg_los_hours": dept_cfg["base_los_h"],
                "admission_hour": admission_hour,
                "admission_dayofweek": admission_dow,
                "admission_month": admission_month,
                "total_los_hours": round(total_los_hours, 2),
                "remaining_stay_hours": remaining_stay_hours,
            }
        )

        cleaning_rows.append(
            {
                "record_index": i + 1,
                "department": dept,
                "bed_category": bed_cat,
                "cleaning_type": cleaning_type,
                "is_isolation": int(is_isolation),
                "dept_avg_cleaning_minutes": dept_cfg["base_clean_m"],
                "maintenance_flag": int(maintenance_flag),
                "shift_hour": shift_hour,
                "dayofweek": actual_discharge_at.weekday(),
                "completed_at": actual_bed_ready_at.isoformat(),
                "cleaning_duration_minutes": cleaning_minutes,
            }
        )

    adm_df = pd.DataFrame(admissions_rows).sort_values("admitted_at").reset_index(drop=True)
    clean_df = pd.DataFrame(cleaning_rows).sort_values("completed_at").reset_index(drop=True)

    if output_dir is not None:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        adm_df.to_csv(out_path / "synthetic_admissions_history.csv", index=False)
        clean_df.to_csv(out_path / "synthetic_cleaning_history.csv", index=False)

    return adm_df, clean_df
