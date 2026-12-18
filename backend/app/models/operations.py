from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class HousekeepingTask(Base):
    __tablename__ = "housekeeping_tasks"
    __table_args__ = (
        Index("ix_housekeeping_status_bed", "status", "bed_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bed_id: Mapped[int] = mapped_column(Integer, ForeignKey("beds.id", ondelete="CASCADE"), nullable=False, index=True)
    department_id: Mapped[int] = mapped_column(Integer, ForeignKey("departments.id"), nullable=False, index=True)
    ward_id: Mapped[int] = mapped_column(Integer, ForeignKey("wards.id"), nullable=False)
    discharge_record_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("discharge_records.id"), nullable=True)
    assigned_to_user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    cleaning_type: Mapped[str] = mapped_column(String(40), default="Standard Sanitization", nullable=False)
    # Pending, In Progress, Completed, Maintenance Hold
    status: Mapped[str] = mapped_column(String(40), default="Pending", nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(32), default="Normal", nullable=False)
    estimated_duration_minutes: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    actual_duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    discharge_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class PredictionModelVersion(Base):
    __tablename__ = "prediction_model_versions"
    __table_args__ = (
        Index("ix_model_versions_type_active", "model_type", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_tag: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    model_type: Mapped[str] = mapped_column(String(40), nullable=False)  # discharge_duration | cleaning_duration
    algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    artifact_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    training_records_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mae_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    rmse_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    r2_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    metrics_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_synthetic_trained: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    trained_by_user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PredictionRecord(Base):
    __tablename__ = "prediction_records"
    __table_args__ = (
        Index("ix_predictions_admission_created", "admission_id", "generated_at"),
        Index("ix_predictions_bed_ready", "predicted_bed_ready_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    admission_id: Mapped[int] = mapped_column(Integer, ForeignKey("admissions.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id: Mapped[int] = mapped_column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    bed_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("beds.id"), nullable=True, index=True)
    department_id: Mapped[int] = mapped_column(Integer, ForeignKey("departments.id"), nullable=False, index=True)
    discharge_model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    cleaning_model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    predicted_remaining_stay_hours: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_discharge_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    predicted_cleaning_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    operational_delay_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    predicted_bed_ready_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    confidence_lower_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    confidence_upper_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.75, nullable=False)
    is_baseline_fallback: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demonstration: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    contributing_factors: Mapped[list | None] = mapped_column(JSON, nullable=True)
    actual_discharge_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_bed_ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_role_read", "target_role", "is_read", "created_at"),
        Index("ix_notifications_user_read", "target_user_id", "is_read"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    target_role: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    target_user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="info", nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    dedup_key: Mapped[str | None] = mapped_column(String(160), unique=True, nullable=True)
    entity_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_entity_time", "entity_type", "entity_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    user_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
