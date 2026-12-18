"""Inference engine for BedFlow AI: predicts discharge time, cleaning duration, and bed ready time."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import joblib
import numpy as np
import pandas as pd

from ml.preprocessing.pipeline import CLEANING_FEATURE_COLUMNS, DISCHARGE_FEATURE_COLUMNS

try:
    import shap  # type: ignore

    HAS_SHAP = True
except Exception:
    HAS_SHAP = False


class BedTurnoverPredictor:
    """Loads active discharge & cleaning model bundles and runs calibrated inference."""

    def __init__(self, artifacts_dir: str | Path) -> None:
        self.artifacts_dir = Path(artifacts_dir)
        self._discharge_bundle: Optional[Dict[str, Any]] = None
        self._cleaning_bundle: Optional[Dict[str, Any]] = None
        self.reload()

    def reload(self) -> None:
        manifest_path = self.artifacts_dir / "active_manifest.json"
        if not manifest_path.exists():
            self._discharge_bundle = None
            self._cleaning_bundle = None
            return
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        d_path = Path(manifest["active_discharge_path"])
        c_path = Path(manifest["active_cleaning_path"])
        if not d_path.is_absolute():
            d_path = self.artifacts_dir / d_path.name
        if not c_path.is_absolute():
            c_path = self.artifacts_dir / c_path.name
        self._discharge_bundle = joblib.load(d_path) if d_path.exists() else None
        self._cleaning_bundle = joblib.load(c_path) if c_path.exists() else None

    @property
    def is_ready(self) -> bool:
        return self._discharge_bundle is not None and self._cleaning_bundle is not None

    def _explain_discharge_factors(
        self,
        row_df: pd.DataFrame,
        pred_hours: float,
    ) -> List[Dict[str, Any]]:
        """Generate human-readable local feature attributions via perturbation sensitivity (or SHAP)."""
        factors: List[Dict[str, Any]] = []
        if self._discharge_bundle is None:
            return factors

        estimator = self._discharge_bundle["estimator"]
        row = row_df.iloc[0]

        # Compare against neutral clinical baseline values to compute local directional effect
        baselines = {
            "clinical_stability_score": 6,
            "readiness_score": 6,
            "oxygen_dependency": 0,
            "vitals_stable": 1,
            "severity_score": 2,
            "comorbidities_count": 1,
            "doctor_est_remaining_hours": pred_hours,
            "age": 52,
        }
        labels = {
            "clinical_stability_score": f"Clinical stability score ({int(row['clinical_stability_score'])}/10)",
            "readiness_score": f"Discharge readiness score ({int(row['readiness_score'])}/10)",
            "oxygen_dependency": "Active oxygen dependency" if int(row["oxygen_dependency"]) == 1 else "No oxygen dependency",
            "vitals_stable": "Vitals stable" if int(row["vitals_stable"]) == 1 else "Vitals unstable",
            "severity_score": f"Admission severity level ({int(row['severity_score'])}/5)",
            "comorbidities_count": f"Comorbidities count ({int(row['comorbidities_count'])})",
            "doctor_est_remaining_hours": f"Clinician estimate ({round(float(row['doctor_est_remaining_hours']), 1)}h)",
            "age": f"Patient age ({int(row['age'])} yrs)",
        }

        effects: List[Dict[str, Any]] = []
        for col, neutral_val in baselines.items():
            if row[col] == neutral_val and col not in ("clinical_stability_score", "readiness_score"):
                continue
            perturbed = row_df.copy()
            perturbed[col] = neutral_val
            try:
                base_pred = float(estimator.predict(perturbed[DISCHARGE_FEATURE_COLUMNS])[0])
                delta_h = round(pred_hours - base_pred, 2)
            except Exception:
                delta_h = 0.0
            effects.append(
                {
                    "feature": col,
                    "label": labels[col],
                    "impact_hours": delta_h,
                    "direction": "increases_stay" if delta_h > 0.25 else ("reduces_stay" if delta_h < -0.25 else "neutral"),
                }
            )

        effects.sort(key=lambda x: abs(x["impact_hours"]), reverse=True)
        # Always include department & admission type context
        dept_factor = {
            "feature": "department",
            "label": f"{row['department']} ({row['admission_type']}) historical stay pattern",
            "impact_hours": round(float(row["dept_historical_avg_los_hours"]) - 60.0, 1) * 0.2,
            "direction": "context",
        }
        return effects[:4] + [dept_factor]

    def predict_turnover(
        self,
        discharge_features: Dict[str, Any],
        cleaning_features: Dict[str, Any],
        operational_delay_minutes: int = 0,
        reference_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Predict expected discharge time, cleaning duration, and bed ready time."""
        now = reference_time or datetime.now(timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)

        if not self.is_ready:
            # Transparent statistical fallback when no trained artifact is present
            rem_hours = max(2.0, float(discharge_features.get("doctor_est_remaining_hours") or 24.0))
            clean_mins = int(cleaning_features.get("dept_avg_cleaning_minutes") or 45)
            pred_discharge = now + timedelta(hours=rem_hours)
            pred_ready = pred_discharge + timedelta(minutes=clean_mins + operational_delay_minutes)
            margin_hours = max(3.0, rem_hours * 0.28)
            return {
                "discharge_model_version": "statistical_fallback_v1",
                "cleaning_model_version": "statistical_fallback_v1",
                "predicted_remaining_stay_hours": round(rem_hours, 2),
                "predicted_discharge_at": pred_discharge,
                "predicted_cleaning_minutes": clean_mins,
                "operational_delay_minutes": operational_delay_minutes,
                "predicted_bed_ready_at": pred_ready,
                "confidence_lower_at": max(now + timedelta(minutes=30), pred_discharge - timedelta(hours=margin_hours)),
                "confidence_upper_at": pred_discharge + timedelta(hours=margin_hours),
                "confidence_score": 0.55,
                "is_baseline_fallback": True,
                "is_demonstration": True,
                "contributing_factors": [
                    {
                        "feature": "baseline",
                        "label": "Statistical fallback (no trained ML bundle active)",
                        "impact_hours": 0.0,
                        "direction": "context",
                    }
                ],
                "generated_at": now,
            }

        d_row = {col: discharge_features.get(col) for col in DISCHARGE_FEATURE_COLUMNS}
        c_row = {col: cleaning_features.get(col) for col in CLEANING_FEATURE_COLUMNS}
        d_df = pd.DataFrame([d_row])
        c_df = pd.DataFrame([c_row])

        d_est = self._discharge_bundle["estimator"]
        c_est = self._cleaning_bundle["estimator"]

        pred_rem_hours = float(np.clip(d_est.predict(d_df[DISCHARGE_FEATURE_COLUMNS])[0], 1.0, 360.0))
        pred_clean_mins = int(np.clip(round(float(c_est.predict(c_df[CLEANING_FEATURE_COLUMNS])[0])), 15, 180))

        d_metrics = self._discharge_bundle.get("metrics", {})
        mae = float(d_metrics.get("mae", 6.0))
        p10 = abs(float(d_metrics.get("residual_p10", -mae * 1.4)))
        p90 = abs(float(d_metrics.get("residual_p90", mae * 1.4)))

        lower_offset = max(1.0, min(p10, pred_rem_hours * 0.6))
        upper_offset = max(1.5, p90)

        pred_discharge = now + timedelta(hours=pred_rem_hours)
        pred_ready = pred_discharge + timedelta(minutes=pred_clean_mins + operational_delay_minutes)
        conf_lower = max(now + timedelta(minutes=30), pred_discharge - timedelta(hours=lower_offset))
        conf_upper = pred_discharge + timedelta(hours=upper_offset)

        # Confidence score calibrated from R2 and uncertainty width (never 100%)
        r2 = max(0.0, min(0.95, float(d_metrics.get("r2", 0.65))))
        conf_score = round(float(np.clip(0.55 + 0.38 * r2, 0.45, 0.93)), 2)

        factors = self._explain_discharge_factors(d_df, pred_rem_hours)

        return {
            "discharge_model_version": self._discharge_bundle["version_tag"],
            "cleaning_model_version": self._cleaning_bundle["version_tag"],
            "predicted_remaining_stay_hours": round(pred_rem_hours, 2),
            "predicted_discharge_at": pred_discharge,
            "predicted_cleaning_minutes": pred_clean_mins,
            "operational_delay_minutes": operational_delay_minutes,
            "predicted_bed_ready_at": pred_ready,
            "confidence_lower_at": conf_lower,
            "confidence_upper_at": conf_upper,
            "confidence_score": conf_score,
            "is_baseline_fallback": bool(self._discharge_bundle.get("is_baseline_fallback", False)),
            "is_demonstration": bool(self._discharge_bundle.get("is_synthetic_trained", True)),
            "contributing_factors": factors,
            "generated_at": now,
        }
