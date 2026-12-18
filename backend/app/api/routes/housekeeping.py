from datetime import datetime, timedelta, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.core.database import get_db
from app.models.auth import User
from app.models.facility import Bed, Department, MaintenanceRecord, Ward
from app.models.operations import HousekeepingTask
from app.schemas.operations import HousekeepingIssueRequest, HousekeepingTaskOut
from app.services.audit import create_notification, log_audit
from app.services.bed_workflow import complete_housekeeping_task, record_bed_status_change

router = APIRouter(prefix="/housekeeping", tags=["Housekeeping & Sanitization"])


def _serialize_tasks(db: Session, tasks: List[HousekeepingTask]) -> List[HousekeepingTaskOut]:
    if not tasks:
        return []
    now = datetime.now(timezone.utc)
    bed_map = {b.id: b for b in db.execute(select(Bed)).scalars().all()}
    dept_map = {d.id: d.name for d in db.execute(select(Department)).scalars().all()}
    ward_map = {w.id: w.name for w in db.execute(select(Ward)).scalars().all()}
    user_map = {u.id: u.full_name for u in db.execute(select(User)).scalars().all()}

    out: List[HousekeepingTaskOut] = []
    for t in tasks:
        b = bed_map.get(t.bed_id)
        base_dt = t.started_at or t.created_at
        if base_dt.tzinfo is None:
            base_dt = base_dt.replace(tzinfo=timezone.utc)
        overdue = (
            t.status in {"Pending", "In Progress"}
            and now > base_dt + timedelta(minutes=t.estimated_duration_minutes + 15)
        )
        out.append(
            HousekeepingTaskOut(
                id=t.id,
                bed_id=t.bed_id,
                bed_code=b.bed_code if b else f"Bed #{t.bed_id}",
                department_id=t.department_id,
                department_name=dept_map.get(t.department_id, ""),
                ward_id=t.ward_id,
                ward_name=ward_map.get(t.ward_id, ""),
                bed_category=b.bed_category if b else "Standard",
                assigned_to_user_id=t.assigned_to_user_id,
                assigned_to_name=user_map.get(t.assigned_to_user_id) if t.assigned_to_user_id else None,
                cleaning_type=t.cleaning_type,
                status=t.status,
                priority=t.priority,
                estimated_duration_minutes=t.estimated_duration_minutes,
                actual_duration_minutes=t.actual_duration_minutes,
                is_overdue=overdue,
                discharge_timestamp=t.discharge_timestamp,
                created_at=t.created_at,
                started_at=t.started_at,
                completed_at=t.completed_at,
                notes=t.notes,
            )
        )
    return out


@router.get("/tasks", response_model=List[HousekeepingTaskOut])
def list_housekeeping_tasks(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    department_id: Optional[int] = Query(default=None),
    _user: User = Depends(require_permissions("housekeeping:view")),
    db: Session = Depends(get_db),
):
    q = select(HousekeepingTask)
    if status_filter:
        q = q.where(HousekeepingTask.status == status_filter)
    if department_id:
        q = q.where(HousekeepingTask.department_id == department_id)
    tasks = db.execute(q.order_by(HousekeepingTask.created_at.desc())).scalars().all()
    return _serialize_tasks(db, tasks[:120])


@router.post("/tasks/{task_id}/start", response_model=HousekeepingTaskOut)
def start_cleaning_task(
    task_id: int,
    user: User = Depends(require_permissions("housekeeping:manage")),
    db: Session = Depends(get_db),
):
    task = db.get(HousekeepingTask, task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Housekeeping task not found.")
    if task.status != "Pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Task is already '{task.status}'.")

    now = datetime.now(timezone.utc)
    task.status = "In Progress"
    task.started_at = now
    task.assigned_to_user_id = user.id

    bed = db.get(Bed, task.bed_id)
    if bed and bed.status != "Under Maintenance":
        bed.cleaning_status = "In Progress"
        record_bed_status_change(db, bed=bed, new_status="Cleaning in Progress", user=user, reason="Housekeeping started sanitization")

    log_audit(
        db,
        user_id=user.id,
        user_email=user.email,
        action="HOUSEKEEPING_STARTED",
        entity_type="housekeeping_task",
        entity_id=task.id,
        details={"bed_id": task.bed_id},
    )
    db.commit()
    db.refresh(task)
    return _serialize_tasks(db, [task])[0]


@router.post("/tasks/{task_id}/complete", response_model=HousekeepingTaskOut)
def complete_cleaning_task(
    task_id: int,
    notes: Optional[str] = Query(default=None),
    user: User = Depends(require_permissions("housekeeping:manage")),
    db: Session = Depends(get_db),
):
    task = db.get(HousekeepingTask, task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Housekeeping task not found.")

    complete_housekeeping_task(db, task=task, user=user, notes=notes)
    db.commit()
    db.refresh(task)
    return _serialize_tasks(db, [task])[0]


@router.post("/tasks/{task_id}/report-issue", response_model=HousekeepingTaskOut)
def report_cleaning_issue(
    task_id: int,
    payload: HousekeepingIssueRequest,
    user: User = Depends(require_permissions("housekeeping:manage")),
    db: Session = Depends(get_db),
):
    task = db.get(HousekeepingTask, task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Housekeeping task not found.")

    task.status = "Maintenance Hold"
    task.notes = f"[{payload.issue_type}] {payload.description}"

    bed = db.get(Bed, task.bed_id)
    if bed:
        bed.maintenance_status = "Repair Needed"
        record_bed_status_change(db, bed=bed, new_status="Under Maintenance", user=user, reason=payload.issue_type)
        db.add(
            MaintenanceRecord(
                bed_id=bed.id,
                reported_by_user_id=user.id,
                issue_type=payload.issue_type,
                description=payload.description,
                severity=payload.severity,
                status="Open",
            )
        )
        create_notification(
            db,
            target_role="admin",
            category="maintenance_issue",
            severity="critical" if payload.severity == "High" else "warning",
            title=f"Housekeeping Maintenance Hold: {bed.bed_code}",
            message=f"{payload.issue_type}: {payload.description}",
            dedup_key=f"hk:maint:{task.id}",
            entity_type="bed",
            entity_id=bed.id,
        )

    db.commit()
    db.refresh(task)
    return _serialize_tasks(db, [task])[0]
