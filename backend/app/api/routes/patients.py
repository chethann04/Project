from datetime import datetime, timezone
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.core.database import get_db
from app.models.auth import User
from app.models.clinical import (
    Admission,
    BedAssignment,
    DischargeAssessment,
    Patient,
    PatientProgress,
)
from app.models.facility import Bed, Department, Ward
from app.models.operations import PredictionRecord
from app.schemas.clinical import (
    DischargeAssessmentCreate,
    DischargeAssessmentOut,
    PatientCreate,
    PatientOut,
    PatientUpdate,
    ProgressCreate,
    ProgressOut,
)
from app.services.audit import log_audit
from app.services.bed_workflow import assign_bed_to_admission
from app.services.prediction_service import generate_prediction_for_admission

router = APIRouter(prefix="/patients", tags=["Patients & Clinical Progress"])


def _serialize_patients(db: Session, patients: List[Patient]) -> List[PatientOut]:
    if not patients:
        return []
    dept_map = {d.id: d.name for d in db.execute(select(Department)).scalars().all()}
    ward_map = {w.id: w.name for w in db.execute(select(Ward)).scalars().all()}
    user_map = {u.id: u.full_name for u in db.execute(select(User)).scalars().all()}
    bed_map = {b.id: b.bed_code for b in db.execute(select(Bed)).scalars().all()}

    p_ids = [p.id for p in patients]
    adms = db.execute(
        select(Admission).where(Admission.patient_id.in_(p_ids)).order_by(Admission.admitted_at.desc())
    ).scalars().all()
    latest_adm_by_p = {}
    for a in adms:
        if a.patient_id not in latest_adm_by_p:
            latest_adm_by_p[a.patient_id] = a

    adm_ids = [a.id for a in latest_adm_by_p.values()]
    assign_by_adm = {}
    pred_by_adm = {}
    if adm_ids:
        assigns = db.execute(
            select(BedAssignment).where(BedAssignment.admission_id.in_(adm_ids), BedAssignment.is_active == True)  # noqa: E712
        ).scalars().all()
        assign_by_adm = {a.admission_id: a for a in assigns}

        preds = db.execute(
            select(PredictionRecord)
            .where(PredictionRecord.admission_id.in_(adm_ids))
            .order_by(PredictionRecord.generated_at.desc())
        ).scalars().all()
        for pr in preds:
            if pr.admission_id not in pred_by_adm:
                pred_by_adm[pr.admission_id] = {
                    "id": pr.id,
                    "predicted_remaining_stay_hours": pr.predicted_remaining_stay_hours,
                    "predicted_discharge_at": pr.predicted_discharge_at.isoformat(),
                    "predicted_cleaning_minutes": pr.predicted_cleaning_minutes,
                    "predicted_bed_ready_at": pr.predicted_bed_ready_at.isoformat(),
                    "confidence_lower_at": pr.confidence_lower_at.isoformat(),
                    "confidence_upper_at": pr.confidence_upper_at.isoformat(),
                    "confidence_score": pr.confidence_score,
                    "discharge_model_version": pr.discharge_model_version,
                    "contributing_factors": pr.contributing_factors or [],
                    "is_demonstration": pr.is_demonstration,
                }

    out: List[PatientOut] = []
    for p in patients:
        adm = latest_adm_by_p.get(p.id)
        assign = assign_by_adm.get(adm.id) if adm else None
        out.append(
            PatientOut(
                id=p.id,
                mrn=p.mrn,
                full_name=p.full_name,
                age=p.age,
                gender=p.gender,
                department_id=p.department_id,
                department_name=dept_map.get(p.department_id) if p.department_id else None,
                ward_id=p.ward_id,
                ward_name=ward_map.get(p.ward_id) if p.ward_id else None,
                current_status=p.current_status,
                admission_type=p.admission_type,
                primary_diagnosis=p.primary_diagnosis,
                diagnosis_category=p.diagnosis_category,
                treatment_category=p.treatment_category,
                clinical_indicators=p.clinical_indicators,
                attending_doctor_id=p.attending_doctor_id,
                attending_doctor_name=user_map.get(p.attending_doctor_id) if p.attending_doctor_id else None,
                is_synthetic=p.is_synthetic,
                active_admission_id=adm.id if adm and adm.status not in {"Discharged", "Transferred"} else None,
                assigned_bed_id=assign.bed_id if assign else None,
                assigned_bed_code=bed_map.get(assign.bed_id) if assign else None,
                admitted_at=adm.admitted_at if adm else None,
                expected_discharge_at=adm.expected_discharge_at if adm else None,
                actual_discharge_at=adm.actual_discharge_at if adm else None,
                latest_prediction=pred_by_adm.get(adm.id) if adm else None,
                created_at=p.created_at,
            )
        )
    return out


@router.get("")
def list_patients(
    department_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_permissions("patients:view")),
    db: Session = Depends(get_db),
):
    q = select(Patient)
    if department_id:
        q = q.where(Patient.department_id == department_id)
    if status_filter:
        q = q.where(Patient.current_status == status_filter)
    if search:
        term = f"%{search.strip()}%"
        q = q.where(or_(Patient.full_name.ilike(term), Patient.mrn.ilike(term), Patient.primary_diagnosis.ilike(term)))

    all_patients = db.execute(q.order_by(Patient.updated_at.desc())).scalars().all()
    total = len(all_patients)
    start = (page - 1) * page_size
    paged = all_patients[start : start + page_size]
    return {
        "items": _serialize_patients(db, paged),
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("", response_model=PatientOut, status_code=status.HTTP_201_CREATED)
def create_patient(
    payload: PatientCreate,
    user: User = Depends(require_permissions("patients:manage")),
    db: Session = Depends(get_db),
):
    dept = db.get(Department, payload.department_id)
    if not dept:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found.")

    mrn = payload.mrn or f"SYN-{uuid.uuid4().hex[:6].upper()}"
    existing_mrn = db.execute(select(Patient).where(Patient.mrn == mrn)).scalar_one_or_none()
    if existing_mrn:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Patient MRN already exists.")

    patient = Patient(
        mrn=mrn,
        full_name=payload.full_name,
        age=payload.age,
        gender=payload.gender,
        department_id=payload.department_id,
        ward_id=payload.ward_id,
        current_status="Admitted",
        admission_type=payload.admission_type,
        primary_diagnosis=payload.primary_diagnosis,
        diagnosis_category=payload.diagnosis_category,
        treatment_category=payload.treatment_category,
        clinical_indicators=payload.clinical_indicators or {"stability": 6, "oxygen": False, "vitals_stable": True},
        attending_doctor_id=payload.attending_doctor_id or (user.id if user.role and user.role.name == "doctor" else None),
        is_synthetic=True,
    )
    db.add(patient)
    db.flush()

    if payload.admit_immediately:
        adm = Admission(
            patient_id=patient.id,
            hospital_id=dept.hospital_id,
            department_id=payload.department_id,
            ward_id=payload.ward_id,
            attending_doctor_id=patient.attending_doctor_id,
            admission_type=payload.admission_type,
            severity_score=payload.severity_score,
            status="Admitted",
            admitted_at=datetime.now(timezone.utc),
            expected_discharge_at=payload.expected_discharge_at,
        )
        db.add(adm)
        db.flush()

        if payload.bed_id:
            bed = db.get(Bed, payload.bed_id)
            if not bed:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected bed not found.")
            assign_bed_to_admission(db, admission=adm, bed=bed, user=user, reason="Initial admission bed assignment")

        pred = generate_prediction_for_admission(db, admission=adm, persist=True)
        if not adm.expected_discharge_at:
            adm.expected_discharge_at = pred.predicted_discharge_at

    log_audit(
        db,
        user_id=user.id,
        user_email=user.email,
        action="PATIENT_REGISTERED",
        entity_type="patient",
        entity_id=patient.id,
        details={"mrn": patient.mrn, "department": dept.name},
    )
    db.commit()
    db.refresh(patient)
    return _serialize_patients(db, [patient])[0]


@router.get("/{patient_id}", response_model=PatientOut)
def get_patient(
    patient_id: int,
    _user: User = Depends(require_permissions("patients:view")),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")
    return _serialize_patients(db, [patient])[0]


@router.put("/{patient_id}", response_model=PatientOut)
def update_patient(
    patient_id: int,
    payload: PatientUpdate,
    user: User = Depends(require_permissions("patients:manage")),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    for field in (
        "full_name",
        "age",
        "gender",
        "department_id",
        "ward_id",
        "primary_diagnosis",
        "diagnosis_category",
        "treatment_category",
        "current_status",
        "attending_doctor_id",
        "clinical_indicators",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(patient, field, val)

    log_audit(db, user_id=user.id, user_email=user.email, action="PATIENT_UPDATED", entity_type="patient", entity_id=patient.id)
    db.commit()
    db.refresh(patient)
    return _serialize_patients(db, [patient])[0]


@router.get("/{patient_id}/progress", response_model=List[ProgressOut])
def get_patient_progress(
    patient_id: int,
    _user: User = Depends(require_permissions("patients:view")),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(PatientProgress).where(PatientProgress.patient_id == patient_id).order_by(PatientProgress.recorded_at.desc())
    ).scalars().all()
    user_map = {u.id: u.full_name for u in db.execute(select(User)).scalars().all()}
    return [
        ProgressOut(
            id=r.id,
            patient_id=r.patient_id,
            admission_id=r.admission_id,
            recorded_by_name=user_map.get(r.recorded_by_user_id) if r.recorded_by_user_id else None,
            clinical_stability_score=r.clinical_stability_score,
            mobility_status=r.mobility_status,
            oxygen_dependency=r.oxygen_dependency,
            vitals_stable=r.vitals_stable,
            comorbidities_count=r.comorbidities_count,
            progress_note=r.progress_note,
            doctor_expected_discharge_at=r.doctor_expected_discharge_at,
            recorded_at=r.recorded_at,
        )
        for r in rows
    ]


@router.post("/{patient_id}/progress")
def add_patient_progress(
    patient_id: int,
    payload: ProgressCreate,
    user: User = Depends(require_permissions("patients:progress")),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    adm = db.execute(
        select(Admission)
        .where(Admission.patient_id == patient_id, Admission.status.notin_(["Discharged", "Transferred"]))
        .order_by(Admission.admitted_at.desc())
    ).scalars().first()
    if not adm:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Patient has no active admission.")

    progress = PatientProgress(
        patient_id=patient.id,
        admission_id=adm.id,
        recorded_by_user_id=user.id,
        clinical_stability_score=payload.clinical_stability_score,
        mobility_status=payload.mobility_status,
        oxygen_dependency=payload.oxygen_dependency,
        vitals_stable=payload.vitals_stable,
        comorbidities_count=payload.comorbidities_count,
        progress_note=payload.progress_note,
        doctor_expected_discharge_at=payload.doctor_expected_discharge_at,
    )
    db.add(progress)
    patient.clinical_indicators = {
        "stability": payload.clinical_stability_score,
        "mobility": payload.mobility_status,
        "oxygen": payload.oxygen_dependency,
        "vitals_stable": payload.vitals_stable,
        "comorbidities": payload.comorbidities_count,
    }
    if payload.patient_status:
        patient.current_status = payload.patient_status
        adm.status = payload.patient_status
    if payload.doctor_expected_discharge_at:
        adm.expected_discharge_at = payload.doctor_expected_discharge_at

    db.flush()
    pred = generate_prediction_for_admission(db, admission=adm, persist=True)
    log_audit(
        db,
        user_id=user.id,
        user_email=user.email,
        action="PATIENT_PROGRESS_RECORDED",
        entity_type="patient",
        entity_id=patient.id,
        details={"stability": payload.clinical_stability_score, "new_predicted_discharge": pred.predicted_discharge_at.isoformat()},
    )
    db.commit()
    return {
        "progress_id": progress.id,
        "updated_prediction": {
            "id": pred.id,
            "predicted_discharge_at": pred.predicted_discharge_at.isoformat(),
            "predicted_bed_ready_at": pred.predicted_bed_ready_at.isoformat(),
            "predicted_remaining_stay_hours": pred.predicted_remaining_stay_hours,
            "predicted_cleaning_minutes": pred.predicted_cleaning_minutes,
        },
    }


@router.get("/{patient_id}/assessments", response_model=List[DischargeAssessmentOut])
def get_discharge_assessments(
    patient_id: int,
    _user: User = Depends(require_permissions("patients:view")),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(DischargeAssessment).where(DischargeAssessment.patient_id == patient_id).order_by(DischargeAssessment.assessed_at.desc())
    ).scalars().all()
    user_map = {u.id: u.full_name for u in db.execute(select(User)).scalars().all()}
    return [
        DischargeAssessmentOut(
            id=r.id,
            admission_id=r.admission_id,
            patient_id=r.patient_id,
            assessed_by_name=user_map.get(r.assessed_by_user_id),
            readiness_status=r.readiness_status,
            readiness_score=r.readiness_score,
            medication_reconciled=r.medication_reconciled,
            follow_up_arranged=r.follow_up_arranged,
            barriers=r.barriers,
            assessed_at=r.assessed_at,
        )
        for r in rows
    ]


@router.post("/{patient_id}/assessments")
def record_discharge_assessment(
    patient_id: int,
    payload: DischargeAssessmentCreate,
    user: User = Depends(require_permissions("discharge:assess")),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    adm = db.execute(
        select(Admission)
        .where(Admission.patient_id == patient_id, Admission.status.notin_(["Discharged", "Transferred"]))
        .order_by(Admission.admitted_at.desc())
    ).scalars().first()
    if not adm:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Patient has no active admission.")

    assess = DischargeAssessment(
        admission_id=adm.id,
        patient_id=patient.id,
        assessed_by_user_id=user.id,
        readiness_status=payload.readiness_status,
        readiness_score=payload.readiness_score,
        medication_reconciled=payload.medication_reconciled,
        follow_up_arranged=payload.follow_up_arranged,
        barriers=payload.barriers,
    )
    db.add(assess)
    if payload.readiness_status == "Ready for Discharge":
        patient.current_status = "Discharge Assessment"
        adm.status = "Discharge Assessment"
        active_assign = db.execute(
            select(BedAssignment).where(BedAssignment.admission_id == adm.id, BedAssignment.is_active == True)  # noqa: E712
        ).scalar_one_or_none()
        if active_assign:
            bed = db.get(Bed, active_assign.bed_id)
            if bed and bed.status == "Occupied":
                bed.status = "Discharge Pending"

    if payload.doctor_expected_discharge_at:
        adm.expected_discharge_at = payload.doctor_expected_discharge_at

    db.flush()
    pred = generate_prediction_for_admission(db, admission=adm, persist=True)
    log_audit(
        db,
        user_id=user.id,
        user_email=user.email,
        action="DISCHARGE_ASSESSMENT_RECORDED",
        entity_type="discharge_assessment",
        entity_id=assess.id,
        details={"readiness_status": payload.readiness_status, "readiness_score": payload.readiness_score},
    )
    db.commit()
    return {
        "assessment_id": assess.id,
        "readiness_status": assess.readiness_status,
        "updated_prediction": {
            "id": pred.id,
            "predicted_discharge_at": pred.predicted_discharge_at.isoformat(),
            "predicted_bed_ready_at": pred.predicted_bed_ready_at.isoformat(),
            "predicted_remaining_stay_hours": pred.predicted_remaining_stay_hours,
        },
    }


@router.get("/{patient_id}/history")
def get_patient_history(
    patient_id: int,
    _user: User = Depends(require_permissions("patients:view")),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    admissions = db.execute(
        select(Admission).where(Admission.patient_id == patient_id).order_by(Admission.admitted_at.desc())
    ).scalars().all()
    progress_list = db.execute(
        select(PatientProgress).where(PatientProgress.patient_id == patient_id).order_by(PatientProgress.recorded_at.desc())
    ).scalars().all()
    preds = db.execute(
        select(PredictionRecord).where(PredictionRecord.patient_id == patient_id).order_by(PredictionRecord.generated_at.desc())
    ).scalars().all()
    dept_map = {d.id: d.name for d in db.execute(select(Department)).scalars().all()}

    return {
        "patient_id": patient.id,
        "mrn": patient.mrn,
        "admissions": [
            {
                "id": a.id,
                "department_name": dept_map.get(a.department_id, ""),
                "admission_type": a.admission_type,
                "status": a.status,
                "admitted_at": a.admitted_at.isoformat(),
                "actual_discharge_at": a.actual_discharge_at.isoformat() if a.actual_discharge_at else None,
            }
            for a in admissions
        ],
        "progress_entries": [
            {
                "id": pr.id,
                "clinical_stability_score": pr.clinical_stability_score,
                "mobility_status": pr.mobility_status,
                "oxygen_dependency": pr.oxygen_dependency,
                "vitals_stable": pr.vitals_stable,
                "progress_note": pr.progress_note,
                "recorded_at": pr.recorded_at.isoformat(),
            }
            for pr in progress_list
        ],
        "predictions": [
            {
                "id": p.id,
                "predicted_discharge_at": p.predicted_discharge_at.isoformat(),
                "predicted_bed_ready_at": p.predicted_bed_ready_at.isoformat(),
                "predicted_cleaning_minutes": p.predicted_cleaning_minutes,
                "confidence_score": p.confidence_score,
                "generated_at": p.generated_at.isoformat(),
            }
            for p in preds
        ],
    }
