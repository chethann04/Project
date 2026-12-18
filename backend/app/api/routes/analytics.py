from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.core.database import get_db
from app.models.auth import User
from app.models.clinical import Admission, DischargeRecord, Patient
from app.models.facility import Bed, Department
from app.models.operations import HousekeepingTask, PredictionModelVersion, PredictionRecord
from app.services.report_service import generate_analytics_csv, generate_analytics_pdf

router = APIRouter(prefix="/analytics", tags=["Analytics & Reporting"])


def _build_analytics_payload(
    db: Session,
    department_id: Optional[int] = None,
    days: int = 30,
) -> dict:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)

    beds = db.execute(select(Bed)).scalars().all()
    depts = db.execute(select(Department).where(Department.is_active == True)).scalars().all()  # noqa: E712
    adms = db.execute(select(Admission)).scalars().all()
    hk_tasks = db.execute(select(HousekeepingTask)).scalars().all()
    discharges = db.execute(select(DischargeRecord)).scalars().all()
    patients = {p.id: p for p in db.execute(select(Patient)).scalars().all()}
    dept_map = {d.id: d.name for d in depts}

    if department_id:
        beds = [b for b in beds if b.department_id == department_id]
        adms = [a for a in adms if a.department_id == department_id]
        hk_tasks = [t for t in hk_tasks if t.department_id == department_id]

    adms_period = [
        a
        for a in adms
        if (a.admitted_at if a.admitted_at.tzinfo else a.admitted_at.replace(tzinfo=timezone.utc)) >= cutoff
    ]

    total_beds = len(beds)
    occupied_beds = sum(1 for b in beds if b.status in {"Occupied", "Discharge Pending"})
    overall_occupancy_pct = round((occupied_beds / max(1, total_beds)) * 100.0, 1)

    completed_adms = [a for a in adms_period if a.actual_discharge_at is not None]
    los_hours_list = []
    for a in completed_adms:
        adm_dt = a.admitted_at if a.admitted_at.tzinfo else a.admitted_at.replace(tzinfo=timezone.utc)
        dis_dt = a.actual_discharge_at if a.actual_discharge_at.tzinfo else a.actual_discharge_at.replace(tzinfo=timezone.utc)
        los_hours_list.append(max(1.0, (dis_dt - adm_dt).total_seconds() / 3600.0))
    avg_los_hours = round(sum(los_hours_list) / len(los_hours_list), 1) if los_hours_list else 0.0

    completed_hk = [t for t in hk_tasks if t.actual_duration_minutes is not None]
    avg_cleaning_mins = round(sum(t.actual_duration_minutes for t in completed_hk) / len(completed_hk), 1) if completed_hk else 45.0

    turnover_rate = round(len(completed_adms) / max(1, total_beds), 2)

    variances = [abs(d.variance_hours) for d in discharges if d.variance_hours is not None]
    avg_discharge_delay_hours = round(sum(variances) / len(variances), 2) if variances else 0.0

    # Department utilization
    dept_util = []
    for d in depts:
        if department_id and d.id != department_id:
            continue
        d_beds = [b for b in beds if b.department_id == d.id]
        if not d_beds:
            continue
        d_occ = sum(1 for b in d_beds if b.status in {"Occupied", "Discharge Pending"})
        d_avail = sum(1 for b in d_beds if b.status in {"Available", "Ready for Assignment"})
        d_hk = [t.actual_duration_minutes for t in completed_hk if t.department_id == d.id and t.actual_duration_minutes]
        d_dis = sum(1 for a in completed_adms if a.department_id == d.id)
        dept_util.append(
            {
                "department_id": d.id,
                "department_name": d.name,
                "total_beds": len(d_beds),
                "occupied_beds": d_occ,
                "available_beds": d_avail,
                "occupancy_pct": round((d_occ / len(d_beds)) * 100.0, 1),
                "avg_cleaning_minutes": round(sum(d_hk) / len(d_hk), 1) if d_hk else d.avg_cleaning_minutes,
                "discharges_count": d_dis,
            }
        )

    # Peak admission periods (by hour of day)
    hour_counts = {h: 0 for h in range(24)}
    for a in adms_period:
        dt = a.admitted_at if a.admitted_at.tzinfo else a.admitted_at.replace(tzinfo=timezone.utc)
        hour_counts[dt.hour] += 1
    peak_admissions = [{"hour": f"{h:02d}:00", "admissions": c} for h, c in hour_counts.items()]

    # Daily utilization & turnover series (last 14 days)
    daily_series = []
    for offset in range(13, -1, -1):
        day_dt = (now - timedelta(days=offset)).replace(hour=0, minute=0, second=0, microsecond=0)
        next_day = day_dt + timedelta(days=1)
        adm_c = sum(
            1
            for a in adms
            if day_dt <= (a.admitted_at if a.admitted_at.tzinfo else a.admitted_at.replace(tzinfo=timezone.utc)) < next_day
        )
        dis_c = sum(
            1
            for a in adms
            if a.actual_discharge_at
            and day_dt <= (a.actual_discharge_at if a.actual_discharge_at.tzinfo else a.actual_discharge_at.replace(tzinfo=timezone.utc)) < next_day
        )
        active_on_day = sum(
            1
            for a in adms
            if (a.admitted_at if a.admitted_at.tzinfo else a.admitted_at.replace(tzinfo=timezone.utc)) < next_day
            and (
                a.actual_discharge_at is None
                or (a.actual_discharge_at if a.actual_discharge_at.tzinfo else a.actual_discharge_at.replace(tzinfo=timezone.utc)) >= day_dt
            )
        )
        daily_series.append(
            {
                "date": day_dt.strftime("%b %d"),
                "admissions": adm_c,
                "discharges": dis_c,
                "occupancy_pct": round(min(100.0, (active_on_day / max(1, total_beds)) * 100.0), 1),
            }
        )

    # Predicted vs actual discharge comparison
    pred_records = db.execute(
        select(PredictionRecord).where(PredictionRecord.actual_discharge_at.is_not(None)).order_by(PredictionRecord.actual_discharge_at.desc())
    ).scalars().all()
    if department_id:
        pred_records = [p for p in pred_records if p.department_id == department_id]

    pva = []
    for pr in pred_records[:30]:
        pt = patients.get(pr.patient_id)
        p_dt = pr.predicted_discharge_at if pr.predicted_discharge_at.tzinfo else pr.predicted_discharge_at.replace(tzinfo=timezone.utc)
        a_dt = pr.actual_discharge_at if pr.actual_discharge_at.tzinfo else pr.actual_discharge_at.replace(tzinfo=timezone.utc)
        var_h = round((a_dt - p_dt).total_seconds() / 3600.0, 2)
        pva.append(
            {
                "mrn": pt.mrn if pt else f"SYN-{pr.patient_id}",
                "department_name": dept_map.get(pr.department_id, ""),
                "predicted_discharge_at": p_dt.isoformat(),
                "actual_discharge_at": a_dt.isoformat(),
                "variance_hours": var_h,
                "abs_error_hours": round(abs(var_h), 2),
            }
        )

    return {
        "summary": {
            "overall_occupancy_pct": overall_occupancy_pct,
            "avg_length_of_stay_hours": avg_los_hours,
            "bed_turnover_rate": turnover_rate,
            "avg_cleaning_minutes": avg_cleaning_mins,
            "avg_discharge_variance_hours": avg_discharge_delay_hours,
            "total_discharges_period": len(completed_adms),
            "total_beds": total_beds,
        },
        "department_utilization": dept_util,
        "daily_trends": daily_series,
        "peak_admission_periods": peak_admissions,
        "predicted_vs_actual": pva,
    }


@router.get("/occupancy")
def analytics_occupancy(
    department_id: Optional[int] = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    _user: User = Depends(require_permissions("analytics:view")),
    db: Session = Depends(get_db),
):
    data = _build_analytics_payload(db, department_id=department_id, days=days)
    return {
        "summary": data["summary"],
        "department_utilization": data["department_utilization"],
        "daily_trends": data["daily_trends"],
    }


@router.get("/turnover")
def analytics_turnover(
    department_id: Optional[int] = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    _user: User = Depends(require_permissions("analytics:view")),
    db: Session = Depends(get_db),
):
    data = _build_analytics_payload(db, department_id=department_id, days=days)
    return {
        "summary": data["summary"],
        "daily_trends": data["daily_trends"],
        "peak_admission_periods": data["peak_admission_periods"],
    }


@router.get("/prediction-performance")
def analytics_prediction_performance(
    department_id: Optional[int] = Query(default=None),
    _user: User = Depends(require_permissions("analytics:view")),
    db: Session = Depends(get_db),
):
    data = _build_analytics_payload(db, department_id=department_id, days=30)
    models = db.execute(
        select(PredictionModelVersion).order_by(PredictionModelVersion.trained_at.desc())
    ).scalars().all()
    active_discharge = next((m for m in models if m.is_active and m.model_type == "discharge_duration"), None)
    active_cleaning = next((m for m in models if m.is_active and m.model_type == "cleaning_duration"), None)

    pva = data["predicted_vs_actual"]
    live_mae = round(sum(x["abs_error_hours"] for x in pva) / len(pva), 2) if pva else None

    return {
        "live_observed_mae_hours": live_mae,
        "observed_samples": len(pva),
        "predicted_vs_actual": pva,
        "active_discharge_model": {
            "version_tag": active_discharge.version_tag,
            "algorithm": active_discharge.algorithm,
            "mae_hours": active_discharge.mae_hours,
            "rmse_hours": active_discharge.rmse_hours,
            "r2_score": active_discharge.r2_score,
            "is_synthetic_trained": active_discharge.is_synthetic_trained,
            "metrics_json": active_discharge.metrics_json,
        }
        if active_discharge
        else None,
        "active_cleaning_model": {
            "version_tag": active_cleaning.version_tag,
            "algorithm": active_cleaning.algorithm,
            "mae_hours": active_cleaning.mae_hours,
            "rmse_hours": active_cleaning.rmse_hours,
            "r2_score": active_cleaning.r2_score,
            "is_synthetic_trained": active_cleaning.is_synthetic_trained,
            "metrics_json": active_cleaning.metrics_json,
        }
        if active_cleaning
        else None,
    }


@router.get("/export")
def export_analytics_report(
    format: str = Query(default="csv", pattern="^(csv|pdf)$"),
    department_id: Optional[int] = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    _user: User = Depends(require_permissions("analytics:view")),
    db: Session = Depends(get_db),
):
    data = _build_analytics_payload(db, department_id=department_id, days=days)
    if format == "csv":
        csv_body = generate_analytics_csv(data)
        return Response(
            content=csv_body,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="bedflow_analytics_report.csv"'},
        )
    pdf_bytes = generate_analytics_pdf(data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="bedflow_analytics_report.pdf"'},
    )
