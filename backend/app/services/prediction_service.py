"""Prediction and multi-horizon bed availability forecasting service."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.clinical import (
    Admission,
    AdmissionRequest,
    BedAssignment,
    DischargeAssessment,
    Patient,
    PatientProgress,
)
from app.models.facility import Bed, Department, MaintenanceRecord
from app.models.operations import HousekeepingTask, PredictionRecord
from ml.prediction.predictor import BedTurnoverPredictor

_PREDICTOR_CACHE: Optional[BedTurnoverPredictor] = None


def get_predictor(force_reload: bool = False) -> BedTurnoverPredictor:
    global _PREDICTOR_CACHE
    settings = get_settings()
    if _PREDICTOR_CACHE is None or force_reload:
        _PREDICTOR_CACHE = BedTurnoverPredictor(settings.ML_ARTIFACTS_DIR)
    return _PREDICTOR_CACHE


def generate_prediction_for_admission(
    db: Session,
    *,
    admission: Admission,
    operational_delay_minutes: int = 0,
    persist: bool = True,
) -> PredictionRecord:
    """Build de-identified feature dict (zero PII) and run BedTurnoverPredictor."""
    now = datetime.now(timezone.utc)
    patient = db.get(Patient, admission.patient_id)
    dept = db.get(Department, admission.department_id)

    active_assign = db.execute(
        select(BedAssignment).where(BedAssignment.admission_id == admission.id, BedAssignment.is_active == True)  # noqa: E712
    ).scalar_one_or_none()
    bed = db.get(Bed, active_assign.bed_id) if active_assign else None

    latest_progress = db.execute(
        select(PatientProgress)
        .where(PatientProgress.admission_id == admission.id)
        .order_by(PatientProgress.recorded_at.desc())
    ).scalars().first()

    latest_assess = db.execute(
        select(DischargeAssessment)
        .where(DischargeAssessment.admission_id == admission.id)
        .order_by(DischargeAssessment.assessed_at.desc())
    ).scalars().first()

    admitted_at = admission.admitted_at
    if admitted_at.tzinfo is None:
        admitted_at = admitted_at.replace(tzinfo=timezone.utc)
    los_so_far_hours = max(0.5, (now - admitted_at).total_seconds() / 3600.0)

    # Historical department average LOS from completed admissions (fallback to baseline)
    dept_default_los = {
        "Cardiology": 76.0,
        "Orthopedics": 92.0,
        "General Medicine": 64.0,
        "ICU": 118.0,
        "Emergency": 26.0,
        "Pediatrics": 48.0,
    }
    dept_name = dept.name if dept else "General Medicine"
    dept_avg_los = dept_default_los.get(dept_name, 64.0)

    doc_exp_dt = (
        latest_progress.doctor_expected_discharge_at
        if latest_progress and latest_progress.doctor_expected_discharge_at
        else admission.expected_discharge_at
    )
    if doc_exp_dt:
        if doc_exp_dt.tzinfo is None:
            doc_exp_dt = doc_exp_dt.replace(tzinfo=timezone.utc)
        doc_est_rem_hours = max(1.5, (doc_exp_dt - now).total_seconds() / 3600.0)
    else:
        doc_est_rem_hours = max(6.0, dept_avg_los - los_so_far_hours)

    indicators = (patient.clinical_indicators or {}) if patient else {}
    stability = latest_progress.clinical_stability_score if latest_progress else int(indicators.get("stability", 6))
    mobility = latest_progress.mobility_status if latest_progress else str(indicators.get("mobility", "Assisted"))
    oxygen_dep = int(latest_progress.oxygen_dependency) if latest_progress else int(bool(indicators.get("oxygen", False)))
    vitals_ok = int(latest_progress.vitals_stable) if latest_progress else int(bool(indicators.get("vitals_stable", True)))
    comorb = latest_progress.comorbidities_count if latest_progress else int(indicators.get("comorbidities", 1))
    readiness = latest_assess.readiness_score if latest_assess else max(1, min(10, stability))

    bed_category = bed.bed_category if bed else "Standard"
    is_isolation = 1 if bed_category == "Isolation" else 0
    maint_flag = 1 if (bed and bed.maintenance_status != "Operational") else 0

    discharge_features: Dict[str, Any] = {
        "age": patient.age if patient else 52,
        "department": dept_name,
        "admission_type": admission.admission_type,
        "diagnosis_category": patient.diagnosis_category if patient else "General Medicine",
        "treatment_category": patient.treatment_category if patient else "Medical",
        "bed_category": bed_category,
        "los_so_far_hours": round(los_so_far_hours, 2),
        "clinical_stability_score": stability,
        "mobility_status": mobility,
        "oxygen_dependency": oxygen_dep,
        "vitals_stable": vitals_ok,
        "comorbidities_count": comorb,
        "severity_score": admission.severity_score,
        "readiness_score": readiness,
        "doctor_est_remaining_hours": round(doc_est_rem_hours, 2),
        "dept_historical_avg_los_hours": dept_avg_los,
        "admission_hour": admitted_at.hour,
        "admission_dayofweek": admitted_at.weekday(),
        "admission_month": admitted_at.month,
    }

    cleaning_features: Dict[str, Any] = {
        "department": dept_name,
        "bed_category": bed_category,
        "cleaning_type": "Isolation Terminal Clean" if is_isolation else "Standard Sanitization",
        "is_isolation": is_isolation,
        "dept_avg_cleaning_minutes": dept.avg_cleaning_minutes if dept else 45,
        "maintenance_flag": maint_flag,
        "shift_hour": now.hour,
        "dayofweek": now.weekday(),
    }

    predictor = get_predictor()
    result = predictor.predict_turnover(
        discharge_features=discharge_features,
        cleaning_features=cleaning_features,
        operational_delay_minutes=operational_delay_minutes,
        reference_time=now,
    )

    rec = PredictionRecord(
        admission_id=admission.id,
        patient_id=admission.patient_id,
        bed_id=bed.id if bed else None,
        department_id=admission.department_id,
        discharge_model_version=result["discharge_model_version"],
        cleaning_model_version=result["cleaning_model_version"],
        predicted_remaining_stay_hours=result["predicted_remaining_stay_hours"],
        predicted_discharge_at=result["predicted_discharge_at"],
        predicted_cleaning_minutes=result["predicted_cleaning_minutes"],
        operational_delay_minutes=result["operational_delay_minutes"],
        predicted_bed_ready_at=result["predicted_bed_ready_at"],
        confidence_lower_at=result["confidence_lower_at"],
        confidence_upper_at=result["confidence_upper_at"],
        confidence_score=result["confidence_score"],
        is_baseline_fallback=result["is_baseline_fallback"],
        is_demonstration=result["is_demonstration"],
        contributing_factors=result["contributing_factors"],
        generated_at=result["generated_at"],
    )
    if persist:
        db.add(rec)
        db.flush()
    return rec


def compute_bed_availability_forecast(
    db: Session,
    *,
    department_id: Optional[int] = None,
    ward_id: Optional[int] = None,
    bed_category: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute aggregate operational bed availability across 6h, 12h, 24h, 48h, and 7d windows."""
    now = datetime.now(timezone.utc)
    bed_query = select(Bed)
    if department_id:
        bed_query = bed_query.where(Bed.department_id == department_id)
    if ward_id:
        bed_query = bed_query.where(Bed.ward_id == ward_id)
    if bed_category:
        bed_query = bed_query.where(Bed.bed_category == bed_category)

    beds = db.execute(bed_query).scalars().all()
    bed_ids = {b.id for b in beds}
    total_beds = len(beds)

    currently_available = sum(1 for b in beds if b.status in {"Available", "Ready for Assignment"})
    currently_occupied = sum(1 for b in beds if b.status in {"Occupied", "Discharge Pending"})
    currently_cleaning = sum(1 for b in beds if b.status in {"Awaiting Cleaning", "Cleaning in Progress"})
    currently_maintenance = sum(1 for b in beds if b.status == "Under Maintenance")
    currently_reserved = sum(1 for b in beds if b.status == "Reserved")

    # Latest active predictions per active admission
    active_admissions = db.execute(
        select(Admission).where(Admission.status.notin_(["Discharged", "Transferred"]))
    ).scalars().all()
    active_adm_ids = [a.id for a in active_admissions]

    latest_preds_by_adm: Dict[int, PredictionRecord] = {}
    if active_adm_ids:
        preds = db.execute(
            select(PredictionRecord)
            .where(PredictionRecord.admission_id.in_(active_adm_ids))
            .order_by(PredictionRecord.generated_at.desc())
        ).scalars().all()
        for p in preds:
            if p.admission_id not in latest_preds_by_adm and (p.bed_id is None or p.bed_id in bed_ids or not (department_id or ward_id or bed_category)):
                if department_id and p.department_id != department_id:
                    continue
                if bed_ids and p.bed_id and p.bed_id not in bed_ids:
                    continue
                latest_preds_by_adm[p.admission_id] = p

    # Active housekeeping tasks (contribute to short-term availability after cleaning finishes)
    hk_tasks = db.execute(
        select(HousekeepingTask).where(HousekeepingTask.status.in_(["Pending", "In Progress"]))
    ).scalars().all()
    cleaning_ready_times: List[datetime] = []
    for t in hk_tasks:
        if bed_ids and t.bed_id not in bed_ids:
            continue
        base_t = t.started_at or t.created_at or now
        if base_t.tzinfo is None:
            base_t = base_t.replace(tzinfo=timezone.utc)
        cleaning_ready_times.append(base_t + timedelta(minutes=t.estimated_duration_minutes))

    # Pending admission requests (expected incoming demand)
    req_query = select(AdmissionRequest).where(AdmissionRequest.status == "Waiting")
    if department_id:
        req_query = req_query.where(AdmissionRequest.department_id == department_id)
    if bed_category:
        req_query = req_query.where(AdmissionRequest.preferred_bed_category == bed_category)
    waiting_count = len(db.execute(req_query).scalars().all())

    # Recent daily admission rate to estimate expected new arrivals beyond current waitlist
    seven_days_ago = now - timedelta(days=7)
    hist_adm_query = select(func.count(Admission.id)).where(Admission.admitted_at >= seven_days_ago)
    if department_id:
        hist_adm_query = hist_adm_query.where(Admission.department_id == department_id)
    recent_7d_admissions = int(db.execute(hist_adm_query).scalar() or 0)
    hourly_arrival_rate = max(0.05, recent_7d_admissions / (7.0 * 24.0))

    windows = [
        ("Next 6 Hours", 6),
        ("Next 12 Hours", 12),
        ("Next 24 Hours", 24),
        ("Next 48 Hours", 48),
        ("Next 7 Days", 168),
    ]

    window_forecasts = []
    for label, hours in windows:
        horizon_dt = now + timedelta(hours=hours)
        exp_discharges = 0
        exp_beds_ready_from_patients = 0
        for p in latest_preds_by_adm.values():
            p_dis = p.predicted_discharge_at
            p_rdy = p.predicted_bed_ready_at
            if p_dis.tzinfo is None:
                p_dis = p_dis.replace(tzinfo=timezone.utc)
            if p_rdy.tzinfo is None:
                p_rdy = p_rdy.replace(tzinfo=timezone.utc)
            if p_dis <= horizon_dt:
                exp_discharges += 1
            if p_rdy <= horizon_dt:
                exp_beds_ready_from_patients += 1

        exp_cleaning_completions = sum(1 for dt in cleaning_ready_times if dt <= horizon_dt)
        # Expected new admissions = queued waiting patients + projected arrivals scaled reasonably
        projected_new_arrivals = int(round(waiting_count + hourly_arrival_rate * hours * 0.65))
        net_releases = currently_available + exp_beds_ready_from_patients + exp_cleaning_completions
        absorbable_admissions = min(projected_new_arrivals, max(0, total_beds - currently_maintenance - currently_reserved))

        usable_capacity = max(1, total_beds - currently_maintenance)
        expected_occupied = max(0, min(usable_capacity, currently_occupied - exp_beds_ready_from_patients + absorbable_admissions))
        expected_available = max(0, usable_capacity - expected_occupied - currently_reserved)
        occ_pct = round((expected_occupied / max(1, total_beds)) * 100.0, 1)

        window_forecasts.append(
            {
                "window": label,
                "hours": hours,
                "expected_available_beds": expected_available,
                "expected_occupied_beds": expected_occupied,
                "expected_discharges": exp_discharges,
                "expected_cleaning_completions": exp_cleaning_completions,
                "expected_new_admissions": projected_new_arrivals,
                "predicted_occupancy_pct": occ_pct,
                "gross_bed_releases": net_releases,
            }
        )

    # Department-wise demand & 24h outlook
    depts = db.execute(select(Department).where(Department.is_active == True)).scalars().all()  # noqa: E712
    dept_forecasts = []
    horizon_24h = now + timedelta(hours=24)
    for d in depts:
        if department_id and d.id != department_id:
            continue
        d_beds = [b for b in beds if b.department_id == d.id]
        if not d_beds:
            continue
        d_total = len(d_beds)
        d_occ = sum(1 for b in d_beds if b.status in {"Occupied", "Discharge Pending"})
        d_avail = sum(1 for b in d_beds if b.status in {"Available", "Ready for Assignment"})
        d_clean = sum(1 for b in d_beds if b.status in {"Awaiting Cleaning", "Cleaning in Progress"})
        d_maint = sum(1 for b in d_beds if b.status == "Under Maintenance")
        d_wait = db.execute(
            select(func.count(AdmissionRequest.id)).where(
                AdmissionRequest.department_id == d.id,
                AdmissionRequest.status == "Waiting",
            )
        ).scalar() or 0
        d_dis_24 = sum(
            1
            for p in latest_preds_by_adm.values()
            if p.department_id == d.id
            and (
                p.predicted_bed_ready_at.replace(tzinfo=timezone.utc)
                if p.predicted_bed_ready_at.tzinfo is None
                else p.predicted_bed_ready_at
            )
            <= horizon_24h
        )
        occ_pct = round((d_occ / d_total) * 100.0, 1)
        shortage_risk = "High" if (occ_pct >= 85.0 or (d_avail + d_dis_24) <= int(d_wait)) else ("Moderate" if occ_pct >= 70.0 else "Low")
        dept_forecasts.append(
            {
                "department_id": d.id,
                "department_name": d.name,
                "total_beds": d_total,
                "occupied_beds": d_occ,
                "available_beds": d_avail,
                "cleaning_beds": d_clean,
                "maintenance_beds": d_maint,
                "waiting_requests": int(d_wait),
                "expected_ready_24h": d_dis_24,
                "occupancy_pct": occ_pct,
                "shortage_risk": shortage_risk,
            }
        )

    return {
        "generated_at": now.isoformat(),
        "total_beds": total_beds,
        "currently_available": currently_available,
        "currently_occupied": currently_occupied,
        "currently_cleaning": currently_cleaning,
        "currently_maintenance": currently_maintenance,
        "waiting_list_count": waiting_count,
        "windows": window_forecasts,
        "department_demand": dept_forecasts,
    }
