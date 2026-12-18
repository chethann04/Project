from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class HospitalOut(BaseModel):
    id: int
    code: str
    name: str
    timezone: str
    address: Optional[str] = None
    total_licensed_beds: int
    high_occupancy_threshold_pct: float


class HospitalSettingsUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    timezone: Optional[str] = None
    high_occupancy_threshold_pct: Optional[float] = Field(default=None, ge=50.0, le=99.0)


class DepartmentCreate(BaseModel):
    hospital_id: int = 1
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    floor: Optional[str] = None
    avg_cleaning_minutes: int = Field(default=45, ge=15, le=240)


class DepartmentOut(BaseModel):
    id: int
    hospital_id: int
    code: str
    name: str
    floor: Optional[str] = None
    avg_cleaning_minutes: int
    is_active: bool


class WardCreate(BaseModel):
    department_id: int
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    ward_type: str = "General"
    capacity: int = Field(default=10, ge=1, le=200)


class WardOut(BaseModel):
    id: int
    department_id: int
    department_name: Optional[str] = None
    code: str
    name: str
    ward_type: str
    capacity: int


class RoomCreate(BaseModel):
    ward_id: int
    room_number: str = Field(min_length=1, max_length=32)
    room_type: str = "Standard"
    is_isolation: bool = False


class RoomOut(BaseModel):
    id: int
    ward_id: int
    room_number: str
    room_type: str
    is_isolation: bool


class BedCreate(BaseModel):
    bed_code: str = Field(min_length=2, max_length=40)
    hospital_id: int = 1
    department_id: int
    ward_id: int
    room_id: int
    bed_category: str = "Standard"
    notes: Optional[str] = None


class BedUpdate(BaseModel):
    bed_category: Optional[str] = None
    ward_id: Optional[int] = None
    room_id: Optional[int] = None
    notes: Optional[str] = None


class BedStatusChangeRequest(BaseModel):
    new_status: str
    reason: Optional[str] = Field(default=None, max_length=255)


class BedOut(BaseModel):
    id: int
    bed_code: str
    hospital_id: int
    department_id: int
    department_name: str
    ward_id: int
    ward_name: str
    room_id: int
    room_number: str
    bed_category: str
    status: str
    cleaning_status: str
    maintenance_status: str
    last_occupied_at: Optional[datetime] = None
    last_discharge_at: Optional[datetime] = None
    notes: Optional[str] = None
    current_patient_id: Optional[int] = None
    current_patient_name: Optional[str] = None
    current_admission_id: Optional[int] = None
    predicted_bed_ready_at: Optional[datetime] = None
    predicted_discharge_at: Optional[datetime] = None


class BedStatusHistoryOut(BaseModel):
    id: int
    bed_id: int
    previous_status: Optional[str]
    new_status: str
    changed_by_name: Optional[str] = None
    reason: Optional[str] = None
    changed_at: datetime


class MaintenanceCreate(BaseModel):
    bed_id: int
    issue_type: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=4)
    severity: str = "Medium"


class MaintenanceOut(BaseModel):
    id: int
    bed_id: int
    bed_code: str
    department_name: str
    issue_type: str
    description: str
    severity: str
    status: str
    reported_at: datetime
    resolved_at: Optional[datetime] = None
