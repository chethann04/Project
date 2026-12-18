from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.core.database import get_db
from app.models.auth import User
from app.models.clinical import BedAssignment, Patient
from app.models.facility import (
    Bed,
    BedStatusHistory,
    Department,
    Hospital,
    MaintenanceRecord,
    Room,
    Ward,
)
from app.models.operations import PredictionRecord
from app.schemas.facility import (
    BedCreate,
    BedOut,
    BedStatusChangeRequest,
    BedStatusHistoryOut,
    BedUpdate,
    DepartmentCreate,
    DepartmentOut,
    HospitalOut,
    HospitalSettingsUpdate,
    MaintenanceCreate,
    MaintenanceOut,
    RoomCreate,
    RoomOut,
    WardCreate,
    WardOut,
)
from app.services.audit import create_notification, log_audit
from app.services.bed_workflow import manual_change_bed_status, record_bed_status_change

router = APIRouter(tags=["Hospital Facility & Beds"])


def _serialize_beds(db: Session, beds: List[Bed]) -> List[BedOut]:
    if not beds:
        return []
    dept_map = {d.id: d.name for d in db.execute(select(Department)).scalars().all()}
    ward_map = {w.id: w.name for w in db.execute(select(Ward)).scalars().all()}
    room_map = {r.id: r.room_number for r in db.execute(select(Room)).scalars().all()}

    bed_ids = [b.id for b in beds]
    active_assigns = db.execute(
        select(BedAssignment).where(BedAssignment.bed_id.in_(bed_ids), BedAssignment.is_active == True)  # noqa: E712
    ).scalars().all()
    assign_by_bed = {a.bed_id: a for a in active_assigns}

    patient_ids = [a.patient_id for a in active_assigns]
    patient_map = {}
    if patient_ids:
        patient_map = {
            p.id: p.full_name
            for p in db.execute(select(Patient).where(Patient.id.in_(patient_ids))).scalars().all()
        }

    adm_ids = [a.admission_id for a in active_assigns]
    pred_by_adm = {}
    if adm_ids:
        preds = db.execute(
            select(PredictionRecord)
            .where(PredictionRecord.admission_id.in_(adm_ids))
            .order_by(PredictionRecord.generated_at.desc())
        ).scalars().all()
        for p in preds:
            if p.admission_id not in pred_by_adm:
                pred_by_adm[p.admission_id] = p

    out: List[BedOut] = []
    for b in beds:
        a = assign_by_bed.get(b.id)
        pred = pred_by_adm.get(a.admission_id) if a else None
        out.append(
            BedOut(
                id=b.id,
                bed_code=b.bed_code,
                hospital_id=b.hospital_id,
                department_id=b.department_id,
                department_name=dept_map.get(b.department_id, ""),
                ward_id=b.ward_id,
                ward_name=ward_map.get(b.ward_id, ""),
                room_id=b.room_id,
                room_number=room_map.get(b.room_id, ""),
                bed_category=b.bed_category,
                status=b.status,
                cleaning_status=b.cleaning_status,
                maintenance_status=b.maintenance_status,
                last_occupied_at=b.last_occupied_at,
                last_discharge_at=b.last_discharge_at,
                notes=b.notes,
                current_patient_id=a.patient_id if a else None,
                current_patient_name=patient_map.get(a.patient_id) if a else None,
                current_admission_id=a.admission_id if a else None,
                predicted_bed_ready_at=pred.predicted_bed_ready_at if pred else None,
                predicted_discharge_at=pred.predicted_discharge_at if pred else None,
            )
        )
    return out


@router.get("/hospitals", response_model=List[HospitalOut])
def list_hospitals(_user: User = Depends(require_permissions("beds:view")), db: Session = Depends(get_db)):
    return db.execute(select(Hospital)).scalars().all()


@router.put("/hospitals/{hospital_id}/settings", response_model=HospitalOut)
def update_hospital_settings(
    hospital_id: int,
    payload: HospitalSettingsUpdate,
    admin: User = Depends(require_permissions("beds:manage")),
    db: Session = Depends(get_db),
):
    hosp = db.get(Hospital, hospital_id)
    if not hosp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital not found.")
    if payload.name is not None:
        hosp.name = payload.name
    if payload.timezone is not None:
        hosp.timezone = payload.timezone
    if payload.high_occupancy_threshold_pct is not None:
        hosp.high_occupancy_threshold_pct = payload.high_occupancy_threshold_pct
    log_audit(db, user_id=admin.id, user_email=admin.email, action="HOSPITAL_SETTINGS_UPDATED", entity_type="hospital", entity_id=hosp.id)
    db.commit()
    db.refresh(hosp)
    return hosp


@router.get("/departments", response_model=List[DepartmentOut])
def list_departments(_user: User = Depends(require_permissions("beds:view")), db: Session = Depends(get_db)):
    return db.execute(select(Department).order_by(Department.name)).scalars().all()


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    admin: User = Depends(require_permissions("beds:manage")),
    db: Session = Depends(get_db),
):
    dept = Department(**payload.model_dump())
    db.add(dept)
    db.flush()
    log_audit(db, user_id=admin.id, user_email=admin.email, action="DEPARTMENT_CREATED", entity_type="department", entity_id=dept.id, details={"name": dept.name})
    db.commit()
    db.refresh(dept)
    return dept


@router.get("/wards", response_model=List[WardOut])
def list_wards(
    department_id: Optional[int] = Query(default=None),
    _user: User = Depends(require_permissions("beds:view")),
    db: Session = Depends(get_db),
):
    q = select(Ward)
    if department_id:
        q = q.where(Ward.department_id == department_id)
    wards = db.execute(q.order_by(Ward.name)).scalars().all()
    dept_map = {d.id: d.name for d in db.execute(select(Department)).scalars().all()}
    return [
        WardOut(
            id=w.id,
            department_id=w.department_id,
            department_name=dept_map.get(w.department_id),
            code=w.code,
            name=w.name,
            ward_type=w.ward_type,
            capacity=w.capacity,
        )
        for w in wards
    ]


@router.post("/wards", response_model=WardOut, status_code=status.HTTP_201_CREATED)
def create_ward(
    payload: WardCreate,
    admin: User = Depends(require_permissions("beds:manage")),
    db: Session = Depends(get_db),
):
    dept = db.get(Department, payload.department_id)
    if not dept:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found.")
    ward = Ward(**payload.model_dump())
    db.add(ward)
    db.flush()
    log_audit(db, user_id=admin.id, user_email=admin.email, action="WARD_CREATED", entity_type="ward", entity_id=ward.id, details={"name": ward.name})
    db.commit()
    db.refresh(ward)
    return WardOut(
        id=ward.id,
        department_id=ward.department_id,
        department_name=dept.name,
        code=ward.code,
        name=ward.name,
        ward_type=ward.ward_type,
        capacity=ward.capacity,
    )


@router.get("/rooms", response_model=List[RoomOut])
def list_rooms(
    ward_id: Optional[int] = Query(default=None),
    _user: User = Depends(require_permissions("beds:view")),
    db: Session = Depends(get_db),
):
    q = select(Room)
    if ward_id:
        q = q.where(Room.ward_id == ward_id)
    return db.execute(q.order_by(Room.room_number)).scalars().all()


@router.post("/rooms", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
def create_room(
    payload: RoomCreate,
    admin: User = Depends(require_permissions("beds:manage")),
    db: Session = Depends(get_db),
):
    room = Room(**payload.model_dump())
    db.add(room)
    db.flush()
    log_audit(db, user_id=admin.id, user_email=admin.email, action="ROOM_CREATED", entity_type="room", entity_id=room.id)
    db.commit()
    db.refresh(room)
    return room


@router.get("/beds")
def list_beds(
    department_id: Optional[int] = Query(default=None),
    ward_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    bed_category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=60, ge=1, le=200),
    _user: User = Depends(require_permissions("beds:view")),
    db: Session = Depends(get_db),
):
    q = select(Bed)
    if department_id:
        q = q.where(Bed.department_id == department_id)
    if ward_id:
        q = q.where(Bed.ward_id == ward_id)
    if status_filter:
        q = q.where(Bed.status == status_filter)
    if bed_category:
        q = q.where(Bed.bed_category == bed_category)
    if search:
        q = q.where(Bed.bed_code.ilike(f"%{search.strip()}%"))

    all_beds = db.execute(q.order_by(Bed.department_id, Bed.bed_code)).scalars().all()
    total = len(all_beds)
    start = (page - 1) * page_size
    paged = all_beds[start : start + page_size]
    return {
        "items": _serialize_beds(db, paged),
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/beds/availability", response_model=List[BedOut])
def get_available_beds(
    department_id: Optional[int] = Query(default=None),
    bed_category: Optional[str] = Query(default=None),
    _user: User = Depends(require_permissions("beds:view")),
    db: Session = Depends(get_db),
):
    q = select(Bed).where(Bed.status.in_(["Available", "Ready for Assignment", "Reserved"]))
    if department_id:
        q = q.where(Bed.department_id == department_id)
    if bed_category:
        q = q.where(Bed.bed_category == bed_category)
    beds = db.execute(q.order_by(Bed.bed_code)).scalars().all()
    return _serialize_beds(db, beds)


@router.post("/beds", response_model=BedOut, status_code=status.HTTP_201_CREATED)
def create_bed(
    payload: BedCreate,
    admin: User = Depends(require_permissions("beds:manage")),
    db: Session = Depends(get_db),
):
    existing = db.execute(
        select(Bed).where(Bed.hospital_id == payload.hospital_id, Bed.bed_code == payload.bed_code)
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Bed code already exists in this hospital.")

    bed = Bed(
        bed_code=payload.bed_code,
        hospital_id=payload.hospital_id,
        department_id=payload.department_id,
        ward_id=payload.ward_id,
        room_id=payload.room_id,
        bed_category=payload.bed_category,
        status="Available",
        cleaning_status="Clean",
        maintenance_status="Operational",
        notes=payload.notes,
    )
    db.add(bed)
    db.flush()
    record_bed_status_change(db, bed=bed, new_status="Available", user=admin, reason="Bed created")
    db.commit()
    db.refresh(bed)
    return _serialize_beds(db, [bed])[0]


@router.get("/beds/{bed_id}", response_model=BedOut)
def get_bed(
    bed_id: int,
    _user: User = Depends(require_permissions("beds:view")),
    db: Session = Depends(get_db),
):
    bed = db.get(Bed, bed_id)
    if not bed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found.")
    return _serialize_beds(db, [bed])[0]


@router.put("/beds/{bed_id}", response_model=BedOut)
def update_bed(
    bed_id: int,
    payload: BedUpdate,
    admin: User = Depends(require_permissions("beds:manage")),
    db: Session = Depends(get_db),
):
    bed = db.get(Bed, bed_id)
    if not bed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found.")
    if payload.bed_category is not None:
        bed.bed_category = payload.bed_category
    if payload.ward_id is not None:
        bed.ward_id = payload.ward_id
    if payload.room_id is not None:
        bed.room_id = payload.room_id
    if payload.notes is not None:
        bed.notes = payload.notes
    log_audit(db, user_id=admin.id, user_email=admin.email, action="BED_UPDATED", entity_type="bed", entity_id=bed.id)
    db.commit()
    db.refresh(bed)
    return _serialize_beds(db, [bed])[0]


@router.post("/beds/{bed_id}/status", response_model=BedOut)
def change_bed_status(
    bed_id: int,
    payload: BedStatusChangeRequest,
    user: User = Depends(require_permissions("beds:status_change")),
    db: Session = Depends(get_db),
):
    bed = db.get(Bed, bed_id)
    if not bed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found.")
    manual_change_bed_status(db, bed=bed, new_status=payload.new_status, user=user, reason=payload.reason)
    db.commit()
    db.refresh(bed)
    return _serialize_beds(db, [bed])[0]


@router.get("/beds/{bed_id}/history", response_model=List[BedStatusHistoryOut])
def get_bed_history(
    bed_id: int,
    _user: User = Depends(require_permissions("beds:view")),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(BedStatusHistory).where(BedStatusHistory.bed_id == bed_id).order_by(BedStatusHistory.changed_at.desc())
    ).scalars().all()
    user_map = {u.id: u.full_name for u in db.execute(select(User)).scalars().all()}
    return [
        BedStatusHistoryOut(
            id=r.id,
            bed_id=r.bed_id,
            previous_status=r.previous_status,
            new_status=r.new_status,
            changed_by_name=user_map.get(r.changed_by_user_id) if r.changed_by_user_id else None,
            reason=r.reason,
            changed_at=r.changed_at,
        )
        for r in rows
    ]


@router.get("/maintenance", response_model=List[MaintenanceOut])
def list_maintenance(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    _user: User = Depends(require_permissions("beds:view")),
    db: Session = Depends(get_db),
):
    q = select(MaintenanceRecord)
    if status_filter:
        q = q.where(MaintenanceRecord.status == status_filter)
    recs = db.execute(q.order_by(MaintenanceRecord.reported_at.desc())).scalars().all()
    bed_map = {b.id: b for b in db.execute(select(Bed)).scalars().all()}
    dept_map = {d.id: d.name for d in db.execute(select(Department)).scalars().all()}
    return [
        MaintenanceOut(
            id=r.id,
            bed_id=r.bed_id,
            bed_code=bed_map[r.bed_id].bed_code if r.bed_id in bed_map else "",
            department_name=dept_map.get(bed_map[r.bed_id].department_id, "") if r.bed_id in bed_map else "",
            issue_type=r.issue_type,
            description=r.description,
            severity=r.severity,
            status=r.status,
            reported_at=r.reported_at,
            resolved_at=r.resolved_at,
        )
        for r in recs
    ]


@router.post("/maintenance", response_model=MaintenanceOut, status_code=status.HTTP_201_CREATED)
def report_maintenance(
    payload: MaintenanceCreate,
    user: User = Depends(require_permissions("beds:status_change")),
    db: Session = Depends(get_db),
):
    bed = db.get(Bed, payload.bed_id)
    if not bed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found.")
    rec = MaintenanceRecord(
        bed_id=bed.id,
        reported_by_user_id=user.id,
        issue_type=payload.issue_type,
        description=payload.description,
        severity=payload.severity,
        status="Open",
    )
    db.add(rec)
    bed.maintenance_status = "Repair Needed"
    if bed.status not in {"Occupied", "Discharge Pending"}:
        record_bed_status_change(db, bed=bed, new_status="Under Maintenance", user=user, reason=payload.issue_type)
    create_notification(
        db,
        target_role="admin",
        category="maintenance_issue",
        severity="warning",
        title=f"Maintenance Issue: {bed.bed_code}",
        message=f"{payload.issue_type} ({payload.severity}): {payload.description}",
        dedup_key=f"maint:open:{bed.id}:{int(datetime.now(timezone.utc).timestamp())}",
        entity_type="bed",
        entity_id=bed.id,
    )
    db.commit()
    db.refresh(rec)
    dept = db.get(Department, bed.department_id)
    return MaintenanceOut(
        id=rec.id,
        bed_id=rec.bed_id,
        bed_code=bed.bed_code,
        department_name=dept.name if dept else "",
        issue_type=rec.issue_type,
        description=rec.description,
        severity=rec.severity,
        status=rec.status,
        reported_at=rec.reported_at,
        resolved_at=rec.resolved_at,
    )


@router.post("/maintenance/{record_id}/resolve", response_model=MaintenanceOut)
def resolve_maintenance(
    record_id: int,
    user: User = Depends(require_permissions("beds:status_change")),
    db: Session = Depends(get_db),
):
    rec = db.get(MaintenanceRecord, record_id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maintenance record not found.")
    rec.status = "Resolved"
    rec.resolved_at = datetime.now(timezone.utc)
    bed = db.get(Bed, rec.bed_id)
    if bed:
        bed.maintenance_status = "Operational"
        if bed.status == "Under Maintenance":
            record_bed_status_change(db, bed=bed, new_status="Awaiting Cleaning", user=user, reason="Maintenance resolved; sanitization required")
    log_audit(db, user_id=user.id, user_email=user.email, action="MAINTENANCE_RESOLVED", entity_type="maintenance_record", entity_id=rec.id)
    db.commit()
    db.refresh(rec)
    dept = db.get(Department, bed.department_id) if bed else None
    return MaintenanceOut(
        id=rec.id,
        bed_id=rec.bed_id,
        bed_code=bed.bed_code if bed else "",
        department_name=dept.name if dept else "",
        issue_type=rec.issue_type,
        description=rec.description,
        severity=rec.severity,
        status=rec.status,
        reported_at=rec.reported_at,
        resolved_at=rec.resolved_at,
    )
