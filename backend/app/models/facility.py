from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Hospital(Base):
    __tablename__ = "hospitals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    total_licensed_beds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    high_occupancy_threshold_pct: Mapped[float] = mapped_column(Float, default=85.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    departments: Mapped[list["Department"]] = relationship("Department", back_populates="hospital")


class Department(Base):
    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("hospital_id", "code", name="uq_department_hospital_code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hospital_id: Mapped[int] = mapped_column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    floor: Mapped[str | None] = mapped_column(String(32), nullable=True)
    avg_cleaning_minutes: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    hospital: Mapped["Hospital"] = relationship("Hospital", back_populates="departments")
    wards: Mapped[list["Ward"]] = relationship("Ward", back_populates="department")


class Ward(Base):
    __tablename__ = "wards"
    __table_args__ = (
        UniqueConstraint("department_id", "code", name="uq_ward_department_code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    department_id: Mapped[int] = mapped_column(Integer, ForeignKey("departments.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    ward_type: Mapped[str] = mapped_column(String(64), default="General", nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    department: Mapped["Department"] = relationship("Department", back_populates="wards")
    rooms: Mapped[list["Room"]] = relationship("Room", back_populates="ward")


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (
        UniqueConstraint("ward_id", "room_number", name="uq_room_ward_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ward_id: Mapped[int] = mapped_column(Integer, ForeignKey("wards.id", ondelete="CASCADE"), nullable=False, index=True)
    room_number: Mapped[str] = mapped_column(String(32), nullable=False)
    room_type: Mapped[str] = mapped_column(String(64), default="Standard", nullable=False)
    is_isolation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    ward: Mapped["Ward"] = relationship("Ward", back_populates="rooms")
    beds: Mapped[list["Bed"]] = relationship("Bed", back_populates="room")


class Bed(Base):
    __tablename__ = "beds"
    __table_args__ = (
        UniqueConstraint("hospital_id", "bed_code", name="uq_bed_hospital_code"),
        Index("ix_beds_status_dept", "status", "department_id"),
        Index("ix_beds_ward_status", "ward_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bed_code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    hospital_id: Mapped[int] = mapped_column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    department_id: Mapped[int] = mapped_column(Integer, ForeignKey("departments.id"), nullable=False, index=True)
    ward_id: Mapped[int] = mapped_column(Integer, ForeignKey("wards.id"), nullable=False, index=True)
    room_id: Mapped[int] = mapped_column(Integer, ForeignKey("rooms.id"), nullable=False, index=True)
    bed_category: Mapped[str] = mapped_column(String(64), default="Standard", nullable=False)
    # Valid statuses: Available, Occupied, Discharge Pending, Awaiting Cleaning, Cleaning in Progress, Ready for Assignment, Under Maintenance, Reserved
    status: Mapped[str] = mapped_column(String(40), default="Available", nullable=False, index=True)
    cleaning_status: Mapped[str] = mapped_column(String(40), default="Clean", nullable=False)
    maintenance_status: Mapped[str] = mapped_column(String(40), default="Operational", nullable=False)
    last_occupied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_discharge_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    room: Mapped["Room"] = relationship("Room", back_populates="beds")
    department: Mapped["Department"] = relationship("Department")
    ward: Mapped["Ward"] = relationship("Ward")


class BedStatusHistory(Base):
    __tablename__ = "bed_status_history"
    __table_args__ = (
        Index("ix_bed_status_history_bed_time", "bed_id", "changed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bed_id: Mapped[int] = mapped_column(Integer, ForeignKey("beds.id", ondelete="CASCADE"), nullable=False, index=True)
    previous_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    changed_by_user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"
    __table_args__ = (
        Index("ix_maintenance_bed_status", "bed_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bed_id: Mapped[int] = mapped_column(Integer, ForeignKey("beds.id", ondelete="CASCADE"), nullable=False, index=True)
    reported_by_user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    issue_type: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), default="Medium", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="Open", nullable=False)
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
