from datetime import datetime, timezone
import io
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.core.config import get_settings
from app.core.database import get_db
from app.models.auth import User
from app.models.clinical import Admission, Patient
from app.models.facility import Bed, Department
from app.models.operations import PredictionModelVersion, PredictionRecord
from app.schemas.operations import ModelVersionOut, PredictionRecordOut, PredictRequest
from app.services.audit import log_audit
from app.services.prediction_service import (
    compute_bed_availability_forecast,
    generate_prediction_for_admission,
    get_predictor,
)
from ml.datasets.synthetic_generator import generate_synthetic_datasets
from ml.training.trainer import train_and_persist_models

router = APIRouter(prefix="/predictions", tags=["AI Bed Turnover Predictions"])


def _serialize_predictions(db: Session, preds: List[PredictionRecord]) -> List[PredictionRecordOut]:
    if not preds:
        return []
    patient_map = {p.id: p for p in db.execute(select(Patient)).scalars().all()}
    dept_map = {d.id: d.name for d in db.execute(select(Department)).scalars().all()}
    bed_map = {b.id: b.bed_code for b in db.execute(select(Bed)).scalars().all()}

    out: List[PredictionRecordOut] = []
    for p in preds:
        pt = patient_map.get(p.patient_id)
        out.append(
            PredictionRecordOut(
                id=p.id,
                admission_id=p.admission_id,
                patient_id=p.patient_id,
                patient_name=pt.full_name if pt else f"Patient #{p.patient_id}",
                mrn=pt.mrn if pt else "",
                bed_id=p.bed_id,
                bed_code=bed_map.get(p.bed_id) if p.bed_id else None,
                department_id=p.department_id,
                department_name=dept_map.get(p.department_id, ""),
                discharge_model_version=p.discharge_model_version,
                cleaning_model_version=p.cleaning_model_version,
                predicted_remaining_stay_hours=p.predicted_remaining_stay_hours,
                predicted_discharge_at=p.predicted_discharge_at,
                predicted_cleaning_minutes=p.predicted_cleaning_minutes,
                operational_delay_minutes=p.operational_delay_minutes,
                predicted_bed_ready_at=p.predicted_bed_ready_at,
                confidence_lower_at=p.confidence_lower_at,
                confidence_upper_at=p.confidence_upper_at,
                confidence_score=p.confidence_score,
                is_baseline_fallback=p.is_baseline_fallback,
                is_demonstration=p.is_demonstration,
                contributing_factors=p.contributing_factors or [],
                actual_discharge_at=p.actual_discharge_at,
                actual_bed_ready_at=p.actual_bed_ready_at,
                generated_at=p.generated_at,
            )
        )
    return out


@router.post("/predict", response_model=PredictionRecordOut)
def predict_admission_turnover(
    payload: PredictRequest,
    user: User = Depends(require_permissions("predictions:run")),
    db: Session = Depends(get_db),
):
    adm = db.get(Admission, payload.admission_id)
    if not adm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admission not found.")

    rec = generate_prediction_for_admission(
        db,
        admission=adm,
        operational_delay_minutes=payload.operational_delay_minutes,
        persist=True,
    )
    log_audit(
        db,
        user_id=user.id,
        user_email=user.email,
        action="PREDICTION_GENERATED",
        entity_type="prediction_record",
        entity_id=rec.id,
        details={"admission_id": adm.id, "predicted_bed_ready_at": rec.predicted_bed_ready_at.isoformat()},
    )
    db.commit()
    db.refresh(rec)
    return _serialize_predictions(db, [rec])[0]


@router.get("", response_model=List[PredictionRecordOut])
def list_predictions(
    department_id: Optional[int] = Query(default=None),
    active_only: bool = Query(default=True),
    _user: User = Depends(require_permissions("predictions:view")),
    db: Session = Depends(get_db),
):
    q = select(PredictionRecord)
    if department_id:
        q = q.where(PredictionRecord.department_id == department_id)
    if active_only:
        q = q.where(PredictionRecord.actual_discharge_at.is_(None))
    preds = db.execute(q.order_by(PredictionRecord.generated_at.desc())).scalars().all()
    # Keep latest prediction per admission when active_only
    if active_only:
        seen = set()
        deduped = []
        for p in preds:
            if p.admission_id not in seen:
                seen.add(p.admission_id)
                deduped.append(p)
        preds = deduped
    return _serialize_predictions(db, preds[:100])


@router.get("/forecast")
def get_bed_forecast(
    department_id: Optional[int] = Query(default=None),
    ward_id: Optional[int] = Query(default=None),
    bed_category: Optional[str] = Query(default=None),
    _user: User = Depends(require_permissions("predictions:view")),
    db: Session = Depends(get_db),
):
    return compute_bed_availability_forecast(
        db,
        department_id=department_id,
        ward_id=ward_id,
        bed_category=bed_category,
    )


@router.get("/models", response_model=List[ModelVersionOut])
def list_model_versions(
    _user: User = Depends(require_permissions("predictions:view")),
    db: Session = Depends(get_db),
):
    return db.execute(
        select(PredictionModelVersion).order_by(PredictionModelVersion.trained_at.desc())
    ).scalars().all()


@router.post("/retrain")
def retrain_models(
    n_synthetic_records: int = Query(default=1200, ge=50, le=10000),
    admin: User = Depends(require_permissions("ml:manage")),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    datasets_dir = Path(settings.ML_DATASETS_DIR)
    adm_csv = datasets_dir / "uploaded_admissions_history.csv"
    clean_csv = datasets_dir / "uploaded_cleaning_history.csv"

    is_synthetic = True
    if adm_csv.exists() and clean_csv.exists():
        adm_df = pd.read_csv(adm_csv)
        clean_df = pd.read_csv(clean_csv)
        is_synthetic = False
    else:
        adm_df, clean_df = generate_synthetic_datasets(
            n_admissions=n_synthetic_records,
            seed=int(datetime.now(timezone.utc).timestamp()) % 10000,
            output_dir=datasets_dir,
        )

    # Also incorporate actual completed operational outcomes from the database if available
    completed_adms = db.execute(
        select(Admission).where(Admission.actual_discharge_at.is_not(None))
    ).scalars().all()
    if len(completed_adms) >= 5:
        dept_map = {d.id: d.name for d in db.execute(select(Department)).scalars().all()}
        patient_map = {p.id: p for p in db.execute(select(Patient)).scalars().all()}
        extra_rows = []
        for a in completed_adms:
            pt = patient_map.get(a.patient_id)
            if not pt or not a.actual_discharge_at:
                continue
            adm_dt = a.admitted_at if a.admitted_at.tzinfo else a.admitted_at.replace(tzinfo=timezone.utc)
            dis_dt = a.actual_discharge_at if a.actual_discharge_at.tzinfo else a.actual_discharge_at.replace(tzinfo=timezone.utc)
            total_los = max(2.0, (dis_dt - adm_dt).total_seconds() / 3600.0)
            extra_rows.append(
                {
                    "age": pt.age,
                    "department": dept_map.get(a.department_id, "General Medicine"),
                    "admission_type": a.admission_type,
                    "diagnosis_category": pt.diagnosis_category,
                    "treatment_category": pt.treatment_category,
                    "bed_category": "Standard",
                    "admitted_at": adm_dt.isoformat(),
                    "los_so_far_hours": round(total_los * 0.5, 2),
                    "clinical_stability_score": 7,
                    "mobility_status": "Assisted",
                    "oxygen_dependency": 0,
                    "vitals_stable": 1,
                    "comorbidities_count": 1,
                    "severity_score": a.severity_score,
                    "readiness_score": 7,
                    "doctor_est_remaining_hours": round(total_los * 0.5, 2),
                    "dept_historical_avg_los_hours": 64.0,
                    "admission_hour": adm_dt.hour,
                    "admission_dayofweek": adm_dt.weekday(),
                    "admission_month": adm_dt.month,
                    "remaining_stay_hours": round(total_los * 0.5, 2),
                }
            )
        if extra_rows:
            adm_df = pd.concat([adm_df, pd.DataFrame(extra_rows)], ignore_index=True)

    result = train_and_persist_models(
        admissions_df=adm_df,
        cleaning_df=clean_df,
        artifacts_dir=settings.ML_ARTIFACTS_DIR,
        min_records=settings.MIN_RECORDS_FOR_ML,
        is_synthetic=is_synthetic,
    )

    # Deactivate prior models and register new versions
    prior_models = db.execute(select(PredictionModelVersion)).scalars().all()
    for pm in prior_models:
        pm.is_active = False

    for key, m_type in [("discharge", "discharge_duration"), ("cleaning", "cleaning_duration")]:
        info = result[key]
        metrics = info["metrics"]
        db.add(
            PredictionModelVersion(
                version_tag=info["version_tag"],
                model_type=m_type,
                algorithm=info["algorithm"],
                artifact_path=info["artifact_path"],
                training_records_count=info["training_records_count"],
                mae_hours=metrics["mae"],
                rmse_hours=metrics["rmse"],
                r2_score=metrics["r2"],
                metrics_json={
                    "metrics": metrics,
                    "comparison": info["comparison"],
                    "feature_importance": info["feature_importance"],
                },
                is_synthetic_trained=is_synthetic,
                is_active=True,
                trained_by_user_id=admin.id,
            )
        )

    get_predictor(force_reload=True)
    log_audit(
        db,
        user_id=admin.id,
        user_email=admin.email,
        action="ML_MODELS_RETRAINED",
        entity_type="prediction_model_version",
        details={
            "discharge_version": result["discharge"]["version_tag"],
            "cleaning_version": result["cleaning"]["version_tag"],
        },
    )
    db.commit()
    return result


@router.post("/upload-dataset")
async def upload_historical_dataset(
    dataset_type: str = Query(..., pattern="^(admissions|cleaning)$"),
    file: UploadFile = File(...),
    admin: User = Depends(require_permissions("ml:manage")),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please upload a CSV file.")

    content = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid CSV file: {exc}")

    required_col = "remaining_stay_hours" if dataset_type == "admissions" else "cleaning_duration_minutes"
    if required_col not in df.columns:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"CSV must contain target column '{required_col}'.",
        )

    settings = get_settings()
    datasets_dir = Path(settings.ML_DATASETS_DIR)
    datasets_dir.mkdir(parents=True, exist_ok=True)
    target_name = "uploaded_admissions_history.csv" if dataset_type == "admissions" else "uploaded_cleaning_history.csv"
    save_path = datasets_dir / target_name
    df.to_csv(save_path, index=False)

    log_audit(
        db,
        user_id=admin.id,
        user_email=admin.email,
        action="DATASET_UPLOADED",
        entity_type="dataset",
        details={"dataset_type": dataset_type, "rows": len(df), "filename": file.filename},
    )
    db.commit()
    return {"message": f"Uploaded {len(df)} records for {dataset_type}.", "rows": len(df), "ready_for_retrain": True}


@router.get("/{prediction_id}", response_model=PredictionRecordOut)
def get_prediction(
    prediction_id: int,
    _user: User = Depends(require_permissions("predictions:view")),
    db: Session = Depends(get_db),
):
    pred = db.get(PredictionRecord, prediction_id)
    if not pred:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prediction record not found.")
    return _serialize_predictions(db, [pred])[0]
