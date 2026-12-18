from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Patient(Base):
    __tablename__ = "patients"
    __table_args__ = (
        Index("ix_patients_status_dept", "current_status", "department_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mrn: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    gender: Mapped[str] = mapped_column(String(24), nullable=False)
    department_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("departments.id"), nullable=True, index=True)
    ward_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("wards.id"), nullable=True)
    # Valid statuses: Admitted, Under Treatment, Recovering, Discharge Assessment, Discharge Approved, Discharged, Transferred
    current_status: Mapped[str] = mapped_column(String(40), default="Admitted", nullable=False, index=True)
    admission_type: Mapped[str] = mapped_column(String(40), default="Elective", nullable=False)
    primary_diagnosis: Mapped[str] = mapped_column(String(160), nullable=False)
    diagnosis_category: Mapped[str] = mapped_column(String(80), default="General Medicine", nullable=False)
    treatment_category: Mapped[str] = mapped_column(String(80), default="Medical", nullable=False)
    clinical_indicators: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    attending_doctor_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    admissions: Mapped[list["Admission"]] = relationship("Admission", back_populates="patient")


class Admission(Base):
    __tablename__ = "admissions"
    __table_args__ = (
        Index("ix_admissions_patient_status", "patient_id", "status"),
        Index("ix_admissions_dept_admitted", "department_id", "admitted_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    hospital_id: Mapped[int] = mapped_column(Integer, ForeignKey("hospitals.id"), nullable=False, index=True)
    department_id: Mapped[int] = mapped_column(Integer, ForeignKey("departments.id"), nullable=False, index=True)
    ward_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("wards.id"), nullable=True)
    attending_doctor_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    admission_type: Mapped[str] = mapped_column(String(40), default="Elective", nullable=False)
    severity_score: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="Admitted", nullable=False, index=True)
    admitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    expected_discharge_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_discharge_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    patient: Mapped["Patient"] = relationship("Patient", back_populates="admissions")


class BedAssignment(Base):
    __tablename__ = "bed_assignments"
    __table_args__ = (
        Index("ix_bed_assignments_bed_active", "bed_id", "is_active"),
        Index("ix_bed_assignments_admission_active", "admission_id", "is_active"),
        Index(
            "uq_active_bed_assignment",
            "bed_id",
            unique=True,
            sqlite_where=text("is_active = 1"),
            postgresql_where=text("is_active = true"),
        ),
        Index(
            "uq_active_admission_assignment",
            "admission_id",
            unique=True,
            sqlite_where=text("is_active = 1"),
            postgresql_where=text("is_active = true"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bed_id: Mapped[int] = mapped_column(Integer, ForeignKey("beds.id"), nullable=False, index=True)
    admission_id: Mapped[int] = mapped_column(Integer, ForeignKey("admissions.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id: Mapped[int] = mapped_column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    assigned_by_user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    release_reason: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PatientProgress(Base):
    __tablename__ = "patient_progress"
    __table_args__ = (
        Index("ix_patient_progress_admission_time", "admission_id", "recorded_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    admission_id: Mapped[int] = mapped_column(Integer, ForeignKey("admissions.id", ondelete="CASCADE"), nullable=False, index=True)
    recorded_by_user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    clinical_stability_score: Mapped[int] = mapped_column(Integer, default=5, nullable=False)  # 1-10
    mobility_status: Mapped[str] = mapped_column(String(40), default="Assisted", nullable=False)
    oxygen_dependency: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    vitals_stable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    comorbidities_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    progress_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    doctor_expected_discharge_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DischargeAssessment(Base):
    __tablename__ = "discharge_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    admission_id: Mapped[int] = mapped_column(Integer, ForeignKey("admissions.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id: Mapped[int] = mapped_column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    assessed_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    readiness_status: Mapped[str] = mapped_column(String(40), default="In Review", nullable=False)  # Not Ready, In Review, Ready for Discharge
    readiness_score: Mapped[int] = mapped_column(Integer, default=5, nullable=False)  # 1-10
    medication_reconciled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    follow_up_arranged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    barriers: Mapped[str | None] = mapped_column(Text, nullable=True)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DischargeRecord(Base):
    __tablename__ = "discharge_records"
    __table_args__ = (
        Index("ix_discharge_records_status_time", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    admission_id: Mapped[int] = mapped_column(Integer, ForeignKey("admissions.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    patient_id: Mapped[int] = mapped_column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    bed_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("beds.id"), nullable=True, index=True)
    initiated_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    approved_by_user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="Pending Approval", nullable=False)  # Pending Approval, Approved, Completed
    predicted_discharge_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_discharge_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    discharge_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    variance_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AdmissionRequest(Base):
    __tablename__ = "admission_requests"
    __table_args__ = (
        Index("ix_admission_requests_status_priority", "status", "priority"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    department_id: Mapped[int] = mapped_column(Integer, ForeignKey("departments.id"), nullable=False, index=True)
    preferred_bed_category: Mapped[str] = mapped_column(String(64), default="Standard", nullable=False)
    # Priority assigned strictly by authorized clinical staff: Emergency, Urgent, Standard, Elective
    priority: Mapped[str] = mapped_column(String(32), default="Standard", nullable=False)
    priority_assigned_by_user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    requested_by_user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="Waiting", nullable=False)  # Waiting, Bed Assigned, Cancelled
    estimated_wait_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    assigned_bed_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("beds.id"), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    fulfilled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
