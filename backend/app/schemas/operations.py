from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class HousekeepingTaskOut(BaseModel):
    id: int
    bed_id: int
    bed_code: str
    department_id: int
    department_name: str
    ward_id: int
    ward_name: str
    bed_category: str
    assigned_to_user_id: Optional[int] = None
    assigned_to_name: Optional[str] = None
    cleaning_type: str
    status: str
    priority: str
    estimated_duration_minutes: int
    actual_duration_minutes: Optional[int] = None
    is_overdue: bool = False
    discharge_timestamp: Optional[datetime] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    notes: Optional[str] = None


class HousekeepingIssueRequest(BaseModel):
    issue_type: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=4)
    severity: str = "Medium"


class PredictRequest(BaseModel):
    admission_id: int
    operational_delay_minutes: int = Field(default=0, ge=0, le=720)


class ContributingFactorOut(BaseModel):
    feature: str
    label: str
    impact_hours: float
    direction: str


class PredictionRecordOut(BaseModel):
    id: int
    admission_id: int
    patient_id: int
    patient_name: str
    mrn: str
    bed_id: Optional[int] = None
    bed_code: Optional[str] = None
    department_id: int
    department_name: str
    discharge_model_version: str
    cleaning_model_version: str
    predicted_remaining_stay_hours: float
    predicted_discharge_at: datetime
    predicted_cleaning_minutes: int
    operational_delay_minutes: int
    predicted_bed_ready_at: datetime
    confidence_lower_at: datetime
    confidence_upper_at: datetime
    confidence_score: float
    is_baseline_fallback: bool
    is_demonstration: bool
    disclaimer: str = "Operational planning estimate only. Clinical discharge authority remains solely with the attending physician."
    contributing_factors: List[Dict[str, Any]] = []
    actual_discharge_at: Optional[datetime] = None
    actual_bed_ready_at: Optional[datetime] = None
    generated_at: datetime


class ModelVersionOut(BaseModel):
    id: int
    version_tag: str
    model_type: str
    algorithm: str
    training_records_count: int
    mae_hours: Optional[float] = None
    rmse_hours: Optional[float] = None
    r2_score: Optional[float] = None
    metrics_json: Optional[Dict[str, Any]] = None
    is_synthetic_trained: bool
    is_active: bool
    trained_at: datetime


class NotificationOut(BaseModel):
    id: int
    target_role: Optional[str] = None
    category: str
    severity: str
    title: str
    message: str
    entity_type: Optional[str] = None
    entity_id: Optional[int] = None
    is_read: bool
    created_at: datetime


class AuditLogOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    user_email: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    ip_address: Optional[str] = None
    created_at: datetime
