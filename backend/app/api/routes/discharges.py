from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.core.database import get_db
from app.models.auth import User
from app.models.clinical import Admission, BedAssignment, DischargeRecord, Patient
from app.models.facility import Bed, Department
from app.models.operations import PredictionRecord
from app.schemas.clinical import DischargeCreate, DischargeRecordOut
from app.services.audit import create_notification, log_audit
from app.services.bed_workflow import approve_and_complete_discharge

router = APIRouter(prefix="/discharges", tags=["Discharge Workflow"])


def _serialize_discharges(db: Session, records: List[DischargeRecord]) -> List[DischargeRecordOut]:
    if not records:
        return []
    patient_map = {p.id: p for p in db.execute(select(Patient)).scalars().all()}
    adm_map = {a.id: a for a in db.execute(select(Admission)).scalars().all()}
    dept_map = {d.id: d.name for d in db.execute(select(Department)).scalars().all()}
    bed_map = {b.id: b.bed_code for b in db.execute(select(Bed)).scalars().all()}
    user_map = {u.id: u.full_name for u in db.execute(select(User)).scalars().all()}

    out: List[DischargeRecordOut] = []
    for r in records:
        pt = patient_map.get(r.patient_id)
        adm = adm_map.get(r.admission_id)
        out.append(
            DischargeRecordOut(
                id=r.id,
                admission_id=r.admission_id,
                patient_id=r.patient_id,
                patient_name=pt.full_name if pt else "",
                mrn=pt.mrn if pt else "",
                bed_id=r.bed_id,
                bed_code=bed_map.get(r.bed_id) if r.bed_id else None,
                department_name=dept_map.get(adm.department_id, "") if adm else "",
                status=r.status,
                predicted_discharge_at=r.predicted_discharge_at,
                approved_at=r.approved_at,
                actual_discharge_at=r.actual_discharge_at,
                variance_hours=r.variance_hours,
                discharge_summary=r.discharge_summary,
                initiated_by_name=user_map.get(r.initiated_by_user_id),
                approved_by_name=user_map.get(r.approved_by_user_id) if r.approved_by_user_id else None,
                created_at=r.created_at,
            )
        )
    return out


@router.get("", response_model=List[DischargeRecordOut])
def list_discharges(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    _user: User = Depends(require_permissions("patients:view")),
    db: Session = Depends(get_db),
):
    q = select(DischargeRecord)
    if status_filter:
        q = q.where(DischargeRecord.status == status_filter)
    records = db.execute(q.order_by(DischargeRecord.created_at.desc())).scalars().all()
    return _serialize_discharges(db, records[:100])


@router.post("", response_model=DischargeRecordOut, status_code=status.HTTP_201_CREATED)
def initiate_discharge(
    payload: DischargeCreate,
    user: User = Depends(require_permissions("discharge:assess")),
    db: Session = Depends(get_db),
):
    adm = db.get(Admission, payload.admission_id)
    if not adm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admission not found.")
    if adm.status == "Discharged":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Admission is already discharged.")

    existing = db.execute(select(DischargeRecord).where(DischargeRecord.admission_id == adm.id)).scalar_one_or_none()
    if existing:
        return _serialize_discharges(db, [existing])[0]

    active_assign = db.execute(
        select(BedAssignment).where(BedAssignment.admission_id == adm.id, BedAssignment.is_active == True)  # noqa: E712
    ).scalar_one_or_none()
    latest_pred = db.execute(
        select(PredictionRecord).where(PredictionRecord.admission_id == adm.id).order_by(PredictionRecord.generated_at.desc())
    ).scalars().first()

    rec = DischargeRecord(
        admission_id=adm.id,
        patient_id=adm.patient_id,
        bed_id=active_assign.bed_id if active_assign else None,
        initiated_by_user_id=user.id,
        status="Pending Approval",
        predicted_discharge_at=latest_pred.predicted_discharge_at if latest_pred else adm.expected_discharge_at,
        discharge_summary=payload.discharge_summary,
    )
    db.add(rec)
    adm.status = "Discharge Assessment"
    patient = db.get(Patient, adm.patient_id)
    if patient:
        patient.current_status = "Discharge Assessment"
    if active_assign:
        bed = db.get(Bed, active_assign.bed_id)
        if bed and bed.status == "Occupied":
            bed.status = "Discharge Pending"

    db.flush()

    if payload.approve_immediately:
        perms = {p.code for p in user.role.permissions} if user.role else set()
        if "discharge:approve" not in perms:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an authorized Doctor or Administrator can approve discharge.",
            )
        approve_and_complete_discharge(db, discharge_record=rec, user=user, complete_now=True)
    else:
        create_notification(
            db,
            target_role="doctor",
            category="discharge_approval",
            severity="info",
            title="Discharge Approval Requested",
            message=f"Discharge workflow initiated for {patient.full_name if patient else adm.patient_id}.",
            dedup_key=f"discharge:init:{rec.id}",
            entity_type="discharge_record",
            entity_id=rec.id,
        )

    log_audit(
        db,
        user_id=user.id,
        user_email=user.email,
        action="DISCHARGE_INITIATED",
        entity_type="discharge_record",
        entity_id=rec.id,
        details={"admission_id": adm.id},
    )
    db.commit()
    db.refresh(rec)
    return _serialize_discharges(db, [rec])[0]


@router.post("/{discharge_id}/approve", response_model=DischargeRecordOut)
def approve_discharge(
    discharge_id: int,
    complete_now: bool = Query(default=True),
    user: User = Depends(require_permissions("discharge:approve")),
    db: Session = Depends(get_db),
):
    rec = db.get(DischargeRecord, discharge_id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discharge record not found.")

    approve_and_complete_discharge(db, discharge_record=rec, user=user, complete_now=complete_now)
    db.commit()
    db.refresh(rec)
    return _serialize_discharges(db, [rec])[0]


@router.post("/{discharge_id}/complete", response_model=DischargeRecordOut)
def complete_discharge(
    discharge_id: int,
    user: User = Depends(require_permissions("discharge:approve")),
    db: Session = Depends(get_db),
):
    rec = db.get(DischargeRecord, discharge_id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discharge record not found.")
    approve_and_complete_discharge(db, discharge_record=rec, user=user, complete_now=True)
    db.commit()
    db.refresh(rec)
    return _serialize_discharges(db, [rec])[0]
