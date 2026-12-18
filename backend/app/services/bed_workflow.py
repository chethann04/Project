"""Transactional bed, admission, discharge, and housekeeping state machine."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.clinical import (
    Admission,
    BedAssignment,
    DischargeRecord,
    Patient,
)
from app.models.facility import Bed, BedStatusHistory, Department, MaintenanceRecord
from app.models.operations import HousekeepingTask, PredictionRecord
from app.services.audit import create_notification, log_audit

VALID_BED_STATUSES = {
    "Available",
    "Occupied",
    "Discharge Pending",
    "Awaiting Cleaning",
    "Cleaning in Progress",
    "Ready for Assignment",
    "Under Maintenance",
    "Reserved",
}

ASSIGNABLE_BED_STATUSES = {"Available", "Ready for Assignment", "Reserved"}

# Allowed manual transitions via change_bed_status
ALLOWED_BED_TRANSITIONS = {
    "Available": {"Reserved", "Under Maintenance", "Awaiting Cleaning"},
    "Ready for Assignment": {"Available", "Reserved", "Under Maintenance", "Awaiting Cleaning"},
    "Reserved": {"Available", "Ready for Assignment", "Under Maintenance"},
    "Occupied": {"Discharge Pending", "Under Maintenance"},
    "Discharge Pending": {"Occupied", "Awaiting Cleaning"},
    "Awaiting Cleaning": {"Cleaning in Progress", "Under Maintenance"},
    "Cleaning in Progress": {"Ready for Assignment", "Available", "Under Maintenance"},
    "Under Maintenance": {"Awaiting Cleaning", "Available", "Ready for Assignment"},
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def record_bed_status_change(
    db: Session,
    *,
    bed: Bed,
    new_status: str,
    user: User,
    reason: Optional[str] = None,
) -> None:
    prev = bed.status
    bed.status = new_status
    db.add(
        BedStatusHistory(
            bed_id=bed.id,
            previous_status=prev,
            new_status=new_status,
            changed_by_user_id=user.id,
            reason=reason,
            changed_at=utcnow(),
        )
    )
    log_audit(
        db,
        user_id=user.id,
        user_email=user.email,
        action="BED_STATUS_CHANGED",
        entity_type="bed",
        entity_id=bed.id,
        details={"bed_code": bed.bed_code, "from": prev, "to": new_status, "reason": reason},
    )


def manual_change_bed_status(
    db: Session,
    *,
    bed: Bed,
    new_status: str,
    user: User,
    reason: Optional[str] = None,
) -> Bed:
    if new_status not in VALID_BED_STATUSES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid bed status: {new_status}")

    if bed.status == new_status:
        return bed

    # Business rule: Cannot mark bed Available/Ready while an active patient assignment exists
    active_assignment = db.execute(
        select(BedAssignment).where(BedAssignment.bed_id == bed.id, BedAssignment.is_active == True)  # noqa: E712
    ).scalar_one_or_none()
    if active_assignment and new_status in ASSIGNABLE_BED_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot mark bed available while an active patient is assigned.",
        )

    # Business rule: Cannot bypass cleaning directly from Awaiting Cleaning -> Available/Ready
    if bed.status == "Awaiting Cleaning" and new_status in {"Available", "Ready for Assignment"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A bed awaiting cleaning must complete housekeeping sanitization before becoming available.",
        )

    # Business rule: Cannot set Occupied manually without assignment endpoint
    if new_status == "Occupied" and active_assignment is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Use bed assignment workflow to assign a patient and mark a bed Occupied.",
        )

    allowed = ALLOWED_BED_TRANSITIONS.get(bed.status, set())
    if new_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Transition from '{bed.status}' to '{new_status}' is not permitted.",
        )

    if new_status == "Under Maintenance":
        bed.maintenance_status = "Maintenance Active"
    elif bed.status == "Under Maintenance":
        bed.maintenance_status = "Operational"

    if new_status == "Awaiting Cleaning":
        bed.cleaning_status = "Needs Cleaning"
        existing_task = db.execute(
            select(HousekeepingTask).where(
                HousekeepingTask.bed_id == bed.id,
                HousekeepingTask.status.in_(["Pending", "In Progress"]),
            )
        ).scalar_one_or_none()
        if not existing_task:
            dept = db.get(Department, bed.department_id)
            db.add(
                HousekeepingTask(
                    bed_id=bed.id,
                    department_id=bed.department_id,
                    ward_id=bed.ward_id,
                    cleaning_type="Isolation Terminal Clean" if bed.bed_category == "Isolation" else "Standard Sanitization",
                    status="Pending",
                    priority="Normal",
                    estimated_duration_minutes=dept.avg_cleaning_minutes if dept else 45,
                )
            )
    elif new_status in {"Available", "Ready for Assignment"}:
        bed.cleaning_status = "Clean"

    record_bed_status_change(db, bed=bed, new_status=new_status, user=user, reason=reason)
    return bed


def assign_bed_to_admission(
    db: Session,
    *,
    admission: Admission,
    bed: Bed,
    user: User,
    reason: str = "Patient bed assignment",
) -> BedAssignment:
    if admission.status in {"Discharged", "Transferred"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot assign a bed to a discharged or closed admission.",
        )

    if bed.status not in ASSIGNABLE_BED_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Bed {bed.bed_code} is '{bed.status}' and cannot be assigned.",
        )

    existing_bed_assignment = db.execute(
        select(BedAssignment).where(BedAssignment.bed_id == bed.id, BedAssignment.is_active == True)  # noqa: E712
    ).scalar_one_or_none()
    if existing_bed_assignment is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Bed {bed.bed_code} already has an active patient assignment.",
        )

    existing_adm_assignment = db.execute(
        select(BedAssignment).where(BedAssignment.admission_id == admission.id, BedAssignment.is_active == True)  # noqa: E712
    ).scalar_one_or_none()
    if existing_adm_assignment is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Admission already has an active bed assignment. Use transfer instead.",
        )

    now = utcnow()
    assignment = BedAssignment(
        bed_id=bed.id,
        admission_id=admission.id,
        patient_id=admission.patient_id,
        assigned_by_user_id=user.id,
        assigned_at=now,
        is_active=True,
    )
    db.add(assignment)

    bed.cleaning_status = "In Use"
    bed.last_occupied_at = now
    record_bed_status_change(db, bed=bed, new_status="Occupied", user=user, reason=reason)

    patient = db.get(Patient, admission.patient_id)
    if patient:
        patient.department_id = bed.department_id
        patient.ward_id = bed.ward_id
        if patient.current_status == "Admitted":
            patient.current_status = "Under Treatment"

    admission.department_id = bed.department_id
    admission.ward_id = bed.ward_id

    log_audit(
        db,
        user_id=user.id,
        user_email=user.email,
        action="BED_ASSIGNED",
        entity_type="bed_assignment",
        entity_id=bed.id,
        details={"bed_code": bed.bed_code, "admission_id": admission.id, "patient_id": admission.patient_id},
    )
    return assignment


def transfer_patient_bed(
    db: Session,
    *,
    admission: Admission,
    target_bed: Bed,
    user: User,
    reason: str = "Clinical transfer",
) -> BedAssignment:
    now = utcnow()
    current_assignment = db.execute(
        select(BedAssignment).where(BedAssignment.admission_id == admission.id, BedAssignment.is_active == True)  # noqa: E712
    ).scalar_one_or_none()

    if current_assignment:
        if current_assignment.bed_id == target_bed.id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Patient is already assigned to this bed.")
        old_bed = db.get(Bed, current_assignment.bed_id)
        current_assignment.is_active = False
        current_assignment.released_at = now
        current_assignment.release_reason = f"Transferred: {reason}"
        db.flush()

        if old_bed:
            old_bed.last_discharge_at = now
            old_bed.cleaning_status = "Needs Cleaning"
            record_bed_status_change(db, bed=old_bed, new_status="Awaiting Cleaning", user=user, reason=f"Patient transferred: {reason}")
            dept = db.get(Department, old_bed.department_id)
            db.add(
                HousekeepingTask(
                    bed_id=old_bed.id,
                    department_id=old_bed.department_id,
                    ward_id=old_bed.ward_id,
                    cleaning_type="Isolation Terminal Clean" if old_bed.bed_category == "Isolation" else "Standard Sanitization",
                    status="Pending",
                    priority="High",
                    estimated_duration_minutes=dept.avg_cleaning_minutes if dept else 45,
                    discharge_timestamp=now,
                )
            )
            create_notification(
                db,
                target_role="housekeeping",
                category="cleaning_required",
                severity="info",
                title=f"Bed {old_bed.bed_code} Ready for Cleaning (Transfer)",
                message=f"Patient transferred out of {old_bed.bed_code}. Sanitization queued.",
                dedup_key=f"hk:transfer:{old_bed.id}:{int(now.timestamp())}",
                entity_type="bed",
                entity_id=old_bed.id,
            )

    new_assignment = assign_bed_to_admission(db, admission=admission, bed=target_bed, user=user, reason=f"Transfer in: {reason}")
    log_audit(
        db,
        user_id=user.id,
        user_email=user.email,
        action="PATIENT_TRANSFERRED",
        entity_type="admission",
        entity_id=admission.id,
        details={"target_bed_id": target_bed.id, "target_bed_code": target_bed.bed_code, "reason": reason},
    )
    return new_assignment


def approve_and_complete_discharge(
    db: Session,
    *,
    discharge_record: DischargeRecord,
    user: User,
    complete_now: bool = True,
) -> DischargeRecord:
    now = utcnow()
    if discharge_record.status == "Completed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Discharge is already completed.")

    discharge_record.approved_by_user_id = user.id
    discharge_record.approved_at = now
    discharge_record.status = "Completed" if complete_now else "Approved"

    admission = db.get(Admission, discharge_record.admission_id)
    patient = db.get(Patient, discharge_record.patient_id)

    if complete_now:
        discharge_record.actual_discharge_at = now
        if discharge_record.predicted_discharge_at:
            pred_dt = discharge_record.predicted_discharge_at
            if pred_dt.tzinfo is None:
                pred_dt = pred_dt.replace(tzinfo=timezone.utc)
            discharge_record.variance_hours = round((now - pred_dt).total_seconds() / 3600.0, 2)

        if admission:
            admission.status = "Discharged"
            admission.actual_discharge_at = now
        if patient:
            patient.current_status = "Discharged"

        # Update latest prediction record with actual discharge timestamp for model feedback
        latest_pred = db.execute(
            select(PredictionRecord)
            .where(PredictionRecord.admission_id == discharge_record.admission_id)
            .order_by(PredictionRecord.generated_at.desc())
        ).scalars().first()
        if latest_pred:
            latest_pred.actual_discharge_at = now

        # Release active bed assignment and move bed to Awaiting Cleaning
        active_assignment = db.execute(
            select(BedAssignment).where(
                BedAssignment.admission_id == discharge_record.admission_id,
                BedAssignment.is_active == True,  # noqa: E712
            )
        ).scalar_one_or_none()

        if active_assignment:
            bed = db.get(Bed, active_assignment.bed_id)
            active_assignment.is_active = False
            active_assignment.released_at = now
            active_assignment.release_reason = "Discharged"
            discharge_record.bed_id = active_assignment.bed_id
            db.flush()

            if bed:
                bed.last_discharge_at = now
                bed.cleaning_status = "Needs Cleaning"
                record_bed_status_change(
                    db,
                    bed=bed,
                    new_status="Awaiting Cleaning",
                    user=user,
                    reason="Patient discharged",
                )
                dept = db.get(Department, bed.department_id)
                hk_task = HousekeepingTask(
                    bed_id=bed.id,
                    department_id=bed.department_id,
                    ward_id=bed.ward_id,
                    discharge_record_id=discharge_record.id,
                    cleaning_type="Isolation Terminal Clean" if bed.bed_category == "Isolation" else "Standard Sanitization",
                    status="Pending",
                    priority="High",
                    estimated_duration_minutes=dept.avg_cleaning_minutes if dept else 45,
                    discharge_timestamp=now,
                )
                db.add(hk_task)
                create_notification(
                    db,
                    target_role="housekeeping",
                    category="cleaning_required",
                    severity="warning",
                    title=f"Cleaning Queued: {bed.bed_code}",
                    message=f"Patient discharged from {bed.bed_code}. Terminal/standard sanitization required.",
                    dedup_key=f"hk:discharge:{discharge_record.id}",
                    entity_type="bed",
                    entity_id=bed.id,
                )

    log_audit(
        db,
        user_id=user.id,
        user_email=user.email,
        action="DISCHARGE_APPROVED",
        entity_type="discharge_record",
        entity_id=discharge_record.id,
        details={"admission_id": discharge_record.admission_id, "completed": complete_now},
    )
    return discharge_record


def complete_housekeeping_task(
    db: Session,
    *,
    task: HousekeepingTask,
    user: User,
    notes: Optional[str] = None,
) -> HousekeepingTask:
    if task.status == "Completed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cleaning task is already completed.")

    now = utcnow()
    if task.started_at is None:
        task.started_at = now
    start_dt = task.started_at
    if start_dt.tzinfo is None:
        start_dt = start_dt.replace(tzinfo=timezone.utc)
    actual_mins = max(1, int(round((now - start_dt).total_seconds() / 60.0)))

    task.status = "Completed"
    task.completed_at = now
    task.actual_duration_minutes = actual_mins
    if task.assigned_to_user_id is None:
        task.assigned_to_user_id = user.id
    if notes:
        task.notes = notes

    bed = db.get(Bed, task.bed_id)
    if bed:
        if bed.status == "Under Maintenance":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bed has an active maintenance hold and cannot be marked Ready for Assignment.",
            )
        bed.cleaning_status = "Clean"
        record_bed_status_change(
            db,
            bed=bed,
            new_status="Ready for Assignment",
            user=user,
            reason=f"Cleaning completed in {actual_mins} min",
        )
        create_notification(
            db,
            target_role="reception",
            category="bed_ready",
            severity="info",
            title=f"Bed Ready: {bed.bed_code}",
            message=f"{bed.bed_code} passed sanitization ({actual_mins} min) and is Ready for Assignment.",
            dedup_key=f"bed_ready:hk:{task.id}",
            entity_type="bed",
            entity_id=bed.id,
        )

    # Update actual_bed_ready_at on linked prediction if available
    if task.discharge_record_id:
        dr = db.get(DischargeRecord, task.discharge_record_id)
        if dr:
            pred = db.execute(
                select(PredictionRecord)
                .where(PredictionRecord.admission_id == dr.admission_id)
                .order_by(PredictionRecord.generated_at.desc())
            ).scalars().first()
            if pred:
                pred.actual_bed_ready_at = now

    log_audit(
        db,
        user_id=user.id,
        user_email=user.email,
        action="HOUSEKEEPING_COMPLETED",
        entity_type="housekeeping_task",
        entity_id=task.id,
        details={"bed_id": task.bed_id, "actual_minutes": actual_mins},
    )
    return task
