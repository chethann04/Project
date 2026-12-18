from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class PatientCreate(BaseModel):
    mrn: Optional[str] = None
    full_name: str = Field(min_length=2, max_length=160)
    age: int = Field(ge=0, le=120)
    gender: str = Field(min_length=1, max_length=24)
    department_id: int
    ward_id: Optional[int] = None
    admission_type: str = "Elective"
    primary_diagnosis: str = Field(min_length=2, max_length=160)
    diagnosis_category: str = "General Medicine"
    treatment_category: str = "Medical"
    severity_score: int = Field(default=2, ge=1, le=5)
    clinical_indicators: Optional[Dict[str, Any]] = None
    attending_doctor_id: Optional[int] = None
    expected_discharge_at: Optional[datetime] = None
    bed_id: Optional[int] = None
    admit_immediately: bool = True


class PatientUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    age: Optional[int] = Field(default=None, ge=0, le=120)
    gender: Optional[str] = None
    department_id: Optional[int] = None
    ward_id: Optional[int] = None
    primary_diagnosis: Optional[str] = None
    diagnosis_category: Optional[str] = None
    treatment_category: Optional[str] = None
    current_status: Optional[str] = None
    attending_doctor_id: Optional[int] = None
    clinical_indicators: Optional[Dict[str, Any]] = None


class PatientOut(BaseModel):
    id: int
    mrn: str
    full_name: str
    age: int
    gender: str
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    ward_id: Optional[int] = None
    ward_name: Optional[str] = None
    current_status: str
    admission_type: str
    primary_diagnosis: str
    diagnosis_category: str
    treatment_category: str
    clinical_indicators: Optional[Dict[str, Any]] = None
    attending_doctor_id: Optional[int] = None
    attending_doctor_name: Optional[str] = None
    is_synthetic: bool
    active_admission_id: Optional[int] = None
    assigned_bed_id: Optional[int] = None
    assigned_bed_code: Optional[str] = None
    admitted_at: Optional[datetime] = None
    expected_discharge_at: Optional[datetime] = None
    actual_discharge_at: Optional[datetime] = None
    latest_prediction: Optional[Dict[str, Any]] = None
    created_at: datetime


class AdmissionCreate(BaseModel):
    patient_id: int
    department_id: int
    ward_id: Optional[int] = None
    attending_doctor_id: Optional[int] = None
    admission_type: str = "Elective"
    severity_score: int = Field(default=2, ge=1, le=5)
    expected_discharge_at: Optional[datetime] = None
    bed_id: Optional[int] = None
    notes: Optional[str] = None


class AdmissionOut(BaseModel):
    id: int
    patient_id: int
    patient_name: str
    mrn: str
    department_id: int
    department_name: str
    ward_id: Optional[int] = None
    admission_type: str
    severity_score: int
    status: str
    bed_id: Optional[int] = None
    bed_code: Optional[str] = None
    admitted_at: datetime
    expected_discharge_at: Optional[datetime] = None
    actual_discharge_at: Optional[datetime] = None


class AssignBedRequest(BaseModel):
    bed_id: int
    notes: Optional[str] = None


class TransferBedRequest(BaseModel):
    target_bed_id: int
    reason: Optional[str] = Field(default="Clinical transfer", max_length=255)


class ProgressCreate(BaseModel):
    clinical_stability_score: int = Field(ge=1, le=10)
    mobility_status: str = "Assisted"
    oxygen_dependency: bool = False
    vitals_stable: bool = True
    comorbidities_count: int = Field(default=0, ge=0, le=20)
    progress_note: Optional[str] = None
    doctor_expected_discharge_at: Optional[datetime] = None
    patient_status: Optional[str] = None


class ProgressOut(BaseModel):
    id: int
    patient_id: int
    admission_id: int
    recorded_by_name: Optional[str] = None
    clinical_stability_score: int
    mobility_status: str
    oxygen_dependency: bool
    vitals_stable: bool
    comorbidities_count: int
    progress_note: Optional[str] = None
    doctor_expected_discharge_at: Optional[datetime] = None
    recorded_at: datetime


class DischargeAssessmentCreate(BaseModel):
    readiness_status: str = "Ready for Discharge"
    readiness_score: int = Field(ge=1, le=10)
    medication_reconciled: bool = True
    follow_up_arranged: bool = True
    barriers: Optional[str] = None
    doctor_expected_discharge_at: Optional[datetime] = None


class DischargeAssessmentOut(BaseModel):
    id: int
    admission_id: int
    patient_id: int
    assessed_by_name: Optional[str] = None
    readiness_status: str
    readiness_score: int
    medication_reconciled: bool
    follow_up_arranged: bool
    barriers: Optional[str] = None
    assessed_at: datetime


class DischargeCreate(BaseModel):
    admission_id: int
    discharge_summary: Optional[str] = None
    approve_immediately: bool = False


class DischargeRecordOut(BaseModel):
    id: int
    admission_id: int
    patient_id: int
    patient_name: str
    mrn: str
    bed_id: Optional[int] = None
    bed_code: Optional[str] = None
    department_name: str
    status: str
    predicted_discharge_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    actual_discharge_at: Optional[datetime] = None
    variance_hours: Optional[float] = None
    discharge_summary: Optional[str] = None
    initiated_by_name: Optional[str] = None
    approved_by_name: Optional[str] = None
    created_at: datetime


class AdmissionRequestCreate(BaseModel):
    patient_id: Optional[int] = None
    # Allow inline synthetic patient registration if patient_id is omitted
    patient_name: Optional[str] = None
    age: Optional[int] = Field(default=None, ge=0, le=120)
    gender: Optional[str] = None
    primary_diagnosis: Optional[str] = None
    diagnosis_category: str = "General Medicine"
    treatment_category: str = "Medical"
    department_id: int
    preferred_bed_category: str = "Standard"
    priority: str = "Standard"
    notes: Optional[str] = None


class AdmissionRequestOut(BaseModel):
    id: int
    patient_id: int
    patient_name: str
    mrn: str
    department_id: int
    department_name: str
    preferred_bed_category: str
    priority: str
    status: str
    estimated_wait_minutes: Optional[int] = None
    assigned_bed_id: Optional[int] = None
    assigned_bed_code: Optional[str] = None
    next_predicted_bed_code: Optional[str] = None
    next_predicted_ready_at: Optional[datetime] = None
    notes: Optional[str] = None
    requested_at: datetime
    fulfilled_at: Optional[datetime] = None
