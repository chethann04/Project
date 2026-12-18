from datetime import datetime, timezone
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.core.database import get_db
from app.models.auth import User
from app.models.clinical import Admission, AdmissionRequest, BedAssignment, Patient
from app.models.facility import Bed, Department
from app.models.operations import PredictionRecord
from app.schemas.clinical import (
    AdmissionCreate,
    AdmissionOut,
    AdmissionRequestCreate,
    AdmissionRequestOut,
    AssignBedRequest,
    TransferBedRequest,
)
from app.services.audit import create_notification, log_audit
from app.services.bed_workflow import assign_bed_to_admission, transfer_patient_bed
from app.services.prediction_service import generate_prediction_for_admission

router = APIRouter(prefix="/admissions", tags=["Admissions & Waiting List"])


def _serialize_admissions(db: Session, adms: List[Admission]) -> List[AdmissionOut]:
    if not adms:
        return []
    patient_map = {p.id: p for p in db.execute(select(Patient)).scalars().all()}
    dept_map = {d.id: d.name for d in db.execute(select(Department)).scalars().all()}
    bed_map = {b.id: b.bed_code for b in db.execute(select(Bed)).scalars().all()}
    adm_ids = [a.id for a in adms]
    assign_by_adm = {
        ba.admission_id: ba
        for ba in db.execute(
            select(BedAssignment).where(BedAssignment.admission_id.in_(adm_ids), BedAssignment.is_active == True)  # noqa: E712
        ).scalars().all()
    }
    return [
        AdmissionOut(
            id=a.id,
            patient_id=a.patient_id,
            patient_name=patient_map[a.patient_id].full_name if a.patient_id in patient_map else "",
            mrn=patient_map[a.patient_id].mrn if a.patient_id in patient_map else "",
            department_id=a.department_id,
            department_name=dept_map.get(a.department_id, ""),
            ward_id=a.ward_id,
            admission_type=a.admission_type,
            severity_score=a.severity_score,
            status=a.status,
            bed_id=assign_by_adm[a.id].bed_id if a.id in assign_by_adm else None,
            bed_code=bed_map.get(assign_by_adm[a.id].bed_id) if a.id in assign_by_adm else None,
            admitted_at=a.admitted_at,
            expected_discharge_at=a.expected_discharge_at,
            actual_discharge_at=a.actual_discharge_at,
        )
        for a in adms
    ]


@router.get("", response_model=List[AdmissionOut])
def list_admissions(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    department_id: Optional[int] = Query(default=None),
    _user: User = Depends(require_permissions("admissions:view")),
    db: Session = Depends(get_db),
):
    q = select(Admission)
    if status_filter:
        q = q.where(Admission.status == status_filter)
    if department_id:
        q = q.where(Admission.department_id == department_id)
    adms = db.execute(q.order_by(Admission.admitted_at.desc())).scalars().all()
    return _serialize_admissions(db, adms[:100])


@router.post("", response_model=AdmissionOut, status_code=status.HTTP_201_CREATED)
def create_admission(
    payload: AdmissionCreate,
    user: User = Depends(require_permissions("admissions:manage")),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, payload.patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")
    dept = db.get(Department, payload.department_id)
    if not dept:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found.")

    adm = Admission(
        patient_id=patient.id,
        hospital_id=dept.hospital_id,
        department_id=dept.id,
        ward_id=payload.ward_id,
        attending_doctor_id=payload.attending_doctor_id or patient.attending_doctor_id,
        admission_type=payload.admission_type,
        severity_score=payload.severity_score,
        status="Admitted",
        admitted_at=datetime.now(timezone.utc),
        expected_discharge_at=payload.expected_discharge_at,
        notes=payload.notes,
    )
    db.add(adm)
    patient.current_status = "Admitted"
    patient.department_id = dept.id
    db.flush()

    if payload.bed_id:
        bed = db.get(Bed, payload.bed_id)
        if not bed:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found.")
        assign_bed_to_admission(db, admission=adm, bed=bed, user=user, reason="Admission bed assignment")

    pred = generate_prediction_for_admission(db, admission=adm, persist=True)
    if not adm.expected_discharge_at:
        adm.expected_discharge_at = pred.predicted_discharge_at

    log_audit(
        db,
        user_id=user.id,
        user_email=user.email,
        action="ADMISSION_CREATED",
        entity_type="admission",
        entity_id=adm.id,
        details={"patient_id": patient.id, "department": dept.name},
    )
    db.commit()
    db.refresh(adm)
    return _serialize_admissions(db, [adm])[0]


@router.post("/{admission_id}/assign-bed", response_model=AdmissionOut)
def assign_bed(
    admission_id: int,
    payload: AssignBedRequest,
    user: User = Depends(require_permissions("beds:assign")),
    db: Session = Depends(get_db),
):
    adm = db.get(Admission, admission_id)
    if not adm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admission not found.")
    bed = db.get(Bed, payload.bed_id)
    if not bed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found.")

    assign_bed_to_admission(db, admission=adm, bed=bed, user=user, reason=payload.notes or "Authorized bed assignment")
    generate_prediction_for_admission(db, admission=adm, persist=True)
    db.commit()
    db.refresh(adm)
    return _serialize_admissions(db, [adm])[0]


@router.post("/{admission_id}/transfer-bed", response_model=AdmissionOut)
def transfer_bed(
    admission_id: int,
    payload: TransferBedRequest,
    user: User = Depends(require_permissions("beds:assign")),
    db: Session = Depends(get_db),
):
    adm = db.get(Admission, admission_id)
    if not adm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admission not found.")
    target_bed = db.get(Bed, payload.target_bed_id)
    if not target_bed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target bed not found.")

    transfer_patient_bed(db, admission=adm, target_bed=target_bed, user=user, reason=payload.reason or "Clinical transfer")
    generate_prediction_for_admission(db, admission=adm, persist=True)
    db.commit()
    db.refresh(adm)
    return _serialize_admissions(db, [adm])[0]


@router.get("/requests", response_model=List[AdmissionRequestOut])
def list_admission_requests(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    department_id: Optional[int] = Query(default=None),
    _user: User = Depends(require_permissions("admissions:view")),
    db: Session = Depends(get_db),
):
    q = select(AdmissionRequest)
    if status_filter:
        q = q.where(AdmissionRequest.status == status_filter)
    if department_id:
        q = q.where(AdmissionRequest.department_id == department_id)
    reqs = db.execute(q.order_by(AdmissionRequest.requested_at.desc())).scalars().all()

    patient_map = {p.id: p for p in db.execute(select(Patient)).scalars().all()}
    dept_map = {d.id: d.name for d in db.execute(select(Department)).scalars().all()}
    bed_map = {b.id: b.bed_code for b in db.execute(select(Bed)).scalars().all()}

    now = datetime.now(timezone.utc)
    # Next predicted ready bed per department
    preds = db.execute(
        select(PredictionRecord)
        .where(PredictionRecord.actual_discharge_at.is_(None))
        .order_by(PredictionRecord.predicted_bed_ready_at.asc())
    ).scalars().all()
    next_pred_by_dept = {}
    for pr in preds:
        if pr.department_id not in next_pred_by_dept and pr.bed_id:
            next_pred_by_dept[pr.department_id] = pr

    out: List[AdmissionRequestOut] = []
    for r in reqs:
        next_p = next_pred_by_dept.get(r.department_id)
        est_wait = r.estimated_wait_minutes
        if r.status == "Waiting" and next_p:
            p_ready = next_p.predicted_bed_ready_at
            if p_ready.tzinfo is None:
                p_ready = p_ready.replace(tzinfo=timezone.utc)
            est_wait = max(5, int((p_ready - now).total_seconds() / 60.0))

        pt = patient_map.get(r.patient_id)
        out.append(
            AdmissionRequestOut(
                id=r.id,
                patient_id=r.patient_id,
                patient_name=pt.full_name if pt else "",
                mrn=pt.mrn if pt else "",
                department_id=r.department_id,
                department_name=dept_map.get(r.department_id, ""),
                preferred_bed_category=r.preferred_bed_category,
                priority=r.priority,
                status=r.status,
                estimated_wait_minutes=est_wait,
                assigned_bed_id=r.assigned_bed_id,
                assigned_bed_code=bed_map.get(r.assigned_bed_id) if r.assigned_bed_id else None,
                next_predicted_bed_code=bed_map.get(next_p.bed_id) if (next_p and next_p.bed_id) else None,
                next_predicted_ready_at=next_p.predicted_bed_ready_at if next_p else None,
                notes=r.notes,
                requested_at=r.requested_at,
                fulfilled_at=r.fulfilled_at,
            )
        )
    return out


@router.post("/requests", response_model=AdmissionRequestOut, status_code=status.HTTP_201_CREATED)
def create_admission_request(
    payload: AdmissionRequestCreate,
    user: User = Depends(require_permissions("admissions:manage")),
    db: Session = Depends(get_db),
):
    dept = db.get(Department, payload.department_id)
    if not dept:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found.")

    if payload.patient_id:
        patient = db.get(Patient, payload.patient_id)
        if not patient:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")
    else:
        if not payload.patient_name or payload.age is None or not payload.gender or not payload.primary_diagnosis:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Provide either patient_id or patient_name, age, gender, and primary_diagnosis.",
            )
        patient = Patient(
            mrn=f"SYN-{uuid.uuid4().hex[:6].upper()}",
            full_name=payload.patient_name,
            age=payload.age,
            gender=payload.gender,
            department_id=dept.id,
            current_status="Admitted",
            admission_type=payload.priority if payload.priority in ("Emergency", "Urgent", "Elective") else "Urgent",
            primary_diagnosis=payload.primary_diagnosis,
            diagnosis_category=payload.diagnosis_category,
            treatment_category=payload.treatment_category,
            is_synthetic=True,
        )
        db.add(patient)
        db.flush()

    req = AdmissionRequest(
        patient_id=patient.id,
        department_id=dept.id,
        preferred_bed_category=payload.preferred_bed_category,
        priority=payload.priority,
        priority_assigned_by_user_id=user.id,
        requested_by_user_id=user.id,
        status="Waiting",
        estimated_wait_minutes=30 if payload.priority == "Emergency" else 60,
        notes=payload.notes,
    )
    db.add(req)
    db.flush()
    create_notification(
        db,
        target_role="reception",
        category="waiting_list",
        severity="warning" if payload.priority == "Emergency" else "info",
        title=f"New {payload.priority} Admission Request",
        message=f"{patient.full_name} added to {dept.name} waiting list ({payload.preferred_bed_category}).",
        dedup_key=f"adm_req:{req.id}",
        entity_type="admission_request",
        entity_id=req.id,
    )
    log_audit(
        db,
        user_id=user.id,
        user_email=user.email,
        action="ADMISSION_REQUEST_CREATED",
        entity_type="admission_request",
        entity_id=req.id,
        details={"priority": payload.priority, "department": dept.name},
    )
    db.commit()
    db.refresh(req)
    return AdmissionRequestOut(
        id=req.id,
        patient_id=patient.id,
        patient_name=patient.full_name,
        mrn=patient.mrn,
        department_id=dept.id,
        department_name=dept.name,
        preferred_bed_category=req.preferred_bed_category,
        priority=req.priority,
        status=req.status,
        estimated_wait_minutes=req.estimated_wait_minutes,
        notes=req.notes,
        requested_at=req.requested_at,
    )


@router.post("/requests/{request_id}/assign-bed", response_model=AdmissionRequestOut)
def fulfill_admission_request(
    request_id: int,
    payload: AssignBedRequest,
    user: User = Depends(require_permissions("beds:assign")),
    db: Session = Depends(get_db),
):
    req = db.get(AdmissionRequest, request_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admission request not found.")
    if req.status != "Waiting":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Request is already '{req.status}'.")

    bed = db.get(Bed, payload.bed_id)
    if not bed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found.")

    patient = db.get(Patient, req.patient_id)
    dept = db.get(Department, bed.department_id)
    if not patient or not dept:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient or department not found.")

    # Find or create active admission
    adm = db.execute(
        select(Admission)
        .where(Admission.patient_id == patient.id, Admission.status.notin_(["Discharged", "Transferred"]))
        .order_by(Admission.admitted_at.desc())
    ).scalars().first()
    if adm is None:
        adm = Admission(
            patient_id=patient.id,
            hospital_id=dept.hospital_id,
            department_id=bed.department_id,
            ward_id=bed.ward_id,
            attending_doctor_id=patient.attending_doctor_id,
            admission_type=patient.admission_type,
            severity_score=4 if req.priority == "Emergency" else 2,
            status="Admitted",
            admitted_at=datetime.now(timezone.utc),
        )
        db.add(adm)
        db.flush()

    assign_bed_to_admission(db, admission=adm, bed=bed, user=user, reason=f"Assigned from waiting list request #{req.id}")
    pred = generate_prediction_for_admission(db, admission=adm, persist=True)
    adm.expected_discharge_at = pred.predicted_discharge_at

    req.status = "Bed Assigned"
    req.assigned_bed_id = bed.id
    req.fulfilled_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(req)

    return AdmissionRequestOut(
        id=req.id,
        patient_id=patient.id,
        patient_name=patient.full_name,
        mrn=patient.mrn,
        department_id=req.department_id,
        department_name=dept.name,
        preferred_bed_category=req.preferred_bed_category,
        priority=req.priority,
        status=req.status,
        estimated_wait_minutes=req.estimated_wait_minutes,
        assigned_bed_id=bed.id,
        assigned_bed_code=bed.bed_code,
        notes=req.notes,
        requested_at=req.requested_at,
        fulfilled_at=req.fulfilled_at,
    )


@router.post("/requests/{request_id}/cancel")
def cancel_admission_request(
    request_id: int,
    user: User = Depends(require_permissions("admissions:manage")),
    db: Session = Depends(get_db),
):
    req = db.get(AdmissionRequest, request_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admission request not found.")
    req.status = "Cancelled"
    log_audit(db, user_id=user.id, user_email=user.email, action="ADMISSION_REQUEST_CANCELLED", entity_type="admission_request", entity_id=req.id)
    db.commit()
    return {"message": "Admission request cancelled."}
