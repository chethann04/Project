from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.core.database import get_db
from app.models.auth import User
from app.models.clinical import Admission, AdmissionRequest, BedAssignment, Patient
from app.models.facility import Bed, Department, Hospital
from app.models.operations import HousekeepingTask, PredictionRecord
from app.services.prediction_service import compute_bed_availability_forecast

router = APIRouter(prefix="/dashboard", tags=["Hospital Dashboard"])


@router.get("/overview")
def get_dashboard_overview(
    department_id: Optional[int] = Query(default=None),
    _user: User = Depends(require_permissions("dashboard:view")),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    hospital = db.execute(select(Hospital)).scalars().first()
    threshold_pct = hospital.high_occupancy_threshold_pct if hospital else 85.0

    bed_q = select(Bed)
    if department_id:
        bed_q = bed_q.where(Bed.department_id == department_id)
    beds = db.execute(bed_q).scalars().all()

    total_beds = len(beds)
    occupied_beds = sum(1 for b in beds if b.status in {"Occupied", "Discharge Pending"})
    available_beds = sum(1 for b in beds if b.status in {"Available", "Ready for Assignment"})
    cleaning_beds = sum(1 for b in beds if b.status in {"Awaiting Cleaning", "Cleaning in Progress"})
    maintenance_beds = sum(1 for b in beds if b.status == "Under Maintenance")
    reserved_beds = sum(1 for b in beds if b.status == "Reserved")
    discharge_pending_beds = sum(1 for b in beds if b.status == "Discharge Pending")
    occupancy_pct = round((occupied_beds / max(1, total_beds)) * 100.0, 1)

    # Latest predictions for active admissions
    active_admissions = db.execute(
        select(Admission).where(Admission.status.notin_(["Discharged", "Transferred"]))
    ).scalars().all()
    active_adm_map = {a.id: a for a in active_admissions}

    preds = []
    if active_adm_map:
        all_preds = db.execute(
            select(PredictionRecord)
            .where(PredictionRecord.admission_id.in_(list(active_adm_map.keys())))
            .order_by(PredictionRecord.generated_at.desc())
        ).scalars().all()
        seen = set()
        for p in all_preds:
            if p.admission_id not in seen:
                seen.add(p.admission_id)
                if not department_id or p.department_id == department_id:
                    preds.append(p)

    end_of_today = now + timedelta(hours=24)
    expected_discharges_today = 0
    predicted_ready_24h = 0
    timeline_items = []

    bed_map = {b.id: b for b in db.execute(select(Bed)).scalars().all()}
    dept_map = {d.id: d for d in db.execute(select(Department)).scalars().all()}
    patient_map = {pt.id: pt for pt in db.execute(select(Patient)).scalars().all()}

    for p in sorted(preds, key=lambda x: x.predicted_discharge_at):
        p_dis = p.predicted_discharge_at if p.predicted_discharge_at.tzinfo else p.predicted_discharge_at.replace(tzinfo=timezone.utc)
        p_rdy = p.predicted_bed_ready_at if p.predicted_bed_ready_at.tzinfo else p.predicted_bed_ready_at.replace(tzinfo=timezone.utc)
        if p_dis <= end_of_today:
            expected_discharges_today += 1
        if p_rdy <= end_of_today:
            predicted_ready_24h += 1
        if len(timeline_items) < 10:
            pt = patient_map.get(p.patient_id)
            b = bed_map.get(p.bed_id) if p.bed_id else None
            d = dept_map.get(p.department_id)
            timeline_items.append(
                {
                    "prediction_id": p.id,
                    "admission_id": p.admission_id,
                    "patient_name": pt.full_name if pt else f"Patient #{p.patient_id}",
                    "mrn": pt.mrn if pt else "",
                    "bed_code": b.bed_code if b else "Unassigned",
                    "department_name": d.name if d else "Unknown",
                    "predicted_discharge_at": p_dis.isoformat(),
                    "predicted_cleaning_minutes": p.predicted_cleaning_minutes,
                    "predicted_bed_ready_at": p_rdy.isoformat(),
                    "confidence_lower_at": p.confidence_lower_at.isoformat(),
                    "confidence_upper_at": p.confidence_upper_at.isoformat(),
                    "confidence_score": p.confidence_score,
                }
            )

    # Hourly 24h bed availability projection (4-hour buckets)
    hourly_projection = []
    for h in [0, 4, 8, 12, 16, 20, 24]:
        cutoff = now + timedelta(hours=h)
        releases = sum(
            1
            for p in preds
            if (p.predicted_bed_ready_at if p.predicted_bed_ready_at.tzinfo else p.predicted_bed_ready_at.replace(tzinfo=timezone.utc)) <= cutoff
        )
        hourly_projection.append(
            {
                "label": "Now" if h == 0 else f"+{h}h",
                "hours_ahead": h,
                "projected_available": min(total_beds - maintenance_beds, available_beds + releases),
                "projected_occupied": max(0, occupied_beds - releases),
            }
        )

    # Department-wise occupancy
    dept_occupancy = []
    high_demand_alerts = []
    for d in sorted(dept_map.values(), key=lambda x: x.name):
        if department_id and d.id != department_id:
            continue
        d_beds = [b for b in beds if b.department_id == d.id]
        if not d_beds:
            continue
        d_tot = len(d_beds)
        d_occ = sum(1 for b in d_beds if b.status in {"Occupied", "Discharge Pending"})
        d_avail = sum(1 for b in d_beds if b.status in {"Available", "Ready for Assignment"})
        d_clean = sum(1 for b in d_beds if b.status in {"Awaiting Cleaning", "Cleaning in Progress"})
        d_maint = sum(1 for b in d_beds if b.status == "Under Maintenance")
        d_pct = round((d_occ / d_tot) * 100.0, 1)
        dept_occupancy.append(
            {
                "department_id": d.id,
                "department_name": d.name,
                "total": d_tot,
                "occupied": d_occ,
                "available": d_avail,
                "cleaning": d_clean,
                "maintenance": d_maint,
                "occupancy_pct": d_pct,
            }
        )
        if d_pct >= threshold_pct or d_avail == 0:
            high_demand_alerts.append(
                {
                    "department_id": d.id,
                    "department_name": d.name,
                    "occupancy_pct": d_pct,
                    "available_beds": d_avail,
                    "severity": "critical" if d_pct >= 90 or d_avail == 0 else "warning",
                    "message": f"{d.name} at {d_pct}% occupancy ({d_avail} bed(s) currently open).",
                }
            )

    # Weekly turnover trend (past 7 days admissions vs discharges)
    all_admissions = db.execute(select(Admission)).scalars().all()
    weekly_trends = []
    for offset in range(6, -1, -1):
        day_start = (now - timedelta(days=offset)).replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        adm_cnt = sum(
            1
            for a in all_admissions
            if day_start <= (a.admitted_at if a.admitted_at.tzinfo else a.admitted_at.replace(tzinfo=timezone.utc)) < day_end
        )
        dis_cnt = sum(
            1
            for a in all_admissions
            if a.actual_discharge_at
            and day_start <= (a.actual_discharge_at if a.actual_discharge_at.tzinfo else a.actual_discharge_at.replace(tzinfo=timezone.utc)) < day_end
        )
        weekly_trends.append(
            {
                "day": day_start.strftime("%a %d"),
                "admissions": adm_cnt,
                "discharges": dis_cnt,
            }
        )

    # Upcoming admissions (waiting list)
    waiting_reqs = db.execute(
        select(AdmissionRequest).where(AdmissionRequest.status == "Waiting").order_by(AdmissionRequest.requested_at.asc())
    ).scalars().all()
    upcoming_admissions = [
        {
            "request_id": r.id,
            "patient_name": patient_map[r.patient_id].full_name if r.patient_id in patient_map else f"Patient #{r.patient_id}",
            "department_name": dept_map[r.department_id].name if r.department_id in dept_map else "Unknown",
            "priority": r.priority,
            "preferred_bed_category": r.preferred_bed_category,
            "estimated_wait_minutes": r.estimated_wait_minutes,
        }
        for r in waiting_reqs[:6]
    ]

    # Beds requiring immediate attention (cleaning tasks + maintenance + discharge pending)
    hk_active = db.execute(
        select(HousekeepingTask).where(HousekeepingTask.status.in_(["Pending", "In Progress"]))
    ).scalars().all()
    attention_beds = []
    for t in hk_active[:5]:
        b = bed_map.get(t.bed_id)
        d = dept_map.get(t.department_id)
        attention_beds.append(
            {
                "bed_id": t.bed_id,
                "bed_code": b.bed_code if b else f"Bed #{t.bed_id}",
                "department_name": d.name if d else "",
                "issue": f"Housekeeping {t.status} ({t.cleaning_type})",
                "status": b.status if b else t.status,
                "priority": t.priority,
            }
        )
    for b in beds:
        if b.status == "Under Maintenance" and len(attention_beds) < 8:
            d = dept_map.get(b.department_id)
            attention_beds.append(
                {
                    "bed_id": b.id,
                    "bed_code": b.bed_code,
                    "department_name": d.name if d else "",
                    "issue": "Under Maintenance Hold",
                    "status": b.status,
                    "priority": "High",
                }
            )

    return {
        "hospital_name": hospital.name if hospital else "BedFlow Medical Center",
        "kpis": {
            "total_beds": total_beds,
            "occupied_beds": occupied_beds,
            "available_beds": available_beds,
            "beds_under_cleaning": cleaning_beds,
            "beds_under_maintenance": maintenance_beds,
            "reserved_beds": reserved_beds,
            "discharge_pending_beds": discharge_pending_beds,
            "expected_discharges_today": expected_discharges_today,
            "predicted_bed_availability_24h": available_beds + predicted_ready_24h,
            "occupancy_percentage": occupancy_pct,
        },
        "department_occupancy": dept_occupancy,
        "predicted_discharge_timeline": timeline_items,
        "availability_next_24h": hourly_projection,
        "weekly_turnover_trends": weekly_trends,
        "upcoming_admissions": upcoming_admissions,
        "beds_requiring_attention": attention_beds,
        "high_demand_alerts": high_demand_alerts,
    }


@router.get("/occupancy")
def get_dashboard_occupancy(
    _user: User = Depends(require_permissions("dashboard:view")),
    db: Session = Depends(get_db),
):
    depts = db.execute(select(Department).where(Department.is_active == True)).scalars().all()  # noqa: E712
    beds = db.execute(select(Bed)).scalars().all()
    items = []
    for d in depts:
        d_beds = [b for b in beds if b.department_id == d.id]
        tot = len(d_beds)
        occ = sum(1 for b in d_beds if b.status in {"Occupied", "Discharge Pending"})
        items.append(
            {
                "department_id": d.id,
                "department_name": d.name,
                "total_beds": tot,
                "occupied_beds": occ,
                "available_beds": sum(1 for b in d_beds if b.status in {"Available", "Ready for Assignment"}),
                "occupancy_pct": round((occ / max(1, tot)) * 100.0, 1),
            }
        )
    return {"departments": items}


@router.get("/forecast")
def get_dashboard_forecast(
    department_id: Optional[int] = Query(default=None),
    ward_id: Optional[int] = Query(default=None),
    bed_category: Optional[str] = Query(default=None),
    _user: User = Depends(require_permissions("dashboard:view")),
    db: Session = Depends(get_db),
):
    return compute_bed_availability_forecast(
        db,
        department_id=department_id,
        ward_id=ward_id,
        bed_category=bed_category,
    )
