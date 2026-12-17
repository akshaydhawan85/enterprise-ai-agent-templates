"""SQLAlchemy async ORM models for the store operations domain."""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime, time
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.database import Base


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class Role(str, enum.Enum):
    DISTRICT_MANAGER = "district_manager"
    STORE_MANAGER = "store_manager"
    ASSISTANT_MANAGER = "assistant_manager"
    ASSOCIATE = "associate"
    ADMIN = "admin"


class EmploymentType(str, enum.Enum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    SEASONAL = "seasonal"


class ShiftType(str, enum.Enum):
    OPENING = "opening"
    MID = "mid"
    CLOSING = "closing"
    SPLIT = "split"


class ShrinkageCause(str, enum.Enum):
    EXTERNAL_THEFT = "external_theft"
    INTERNAL_THEFT = "internal_theft"
    ADMIN_ERROR = "admin_error"
    VENDOR_FRAUD = "vendor_fraud"
    DAMAGE = "damage"
    UNKNOWN = "unknown"


class TaskCategory(str, enum.Enum):
    OPENING = "opening"
    MERCHANDISING = "merchandising"
    OPERATIONS = "operations"
    CLOSING = "closing"
    SAFETY = "safety"
    COMPLIANCE = "compliance"


class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    OVERDUE = "overdue"
    CANCELLED = "cancelled"


class TaskPriority(str, enum.Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ABCClass(str, enum.Enum):
    A = "A"
    B = "B"
    C = "C"


class AuditAction(str, enum.Enum):
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    SCHEDULE_GENERATED = "schedule_generated"
    INVENTORY_COUNT = "inventory_count"
    SHRINKAGE_RECORDED = "shrinkage_recorded"
    TASK_COMPLETED = "task_completed"
    SCORECARD_CALCULATED = "scorecard_calculated"
    AGENT_INVOCATION = "agent_invocation"


# ---------------------------------------------------------------------------
# Helper mixin
# ---------------------------------------------------------------------------

class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class Store(TimestampMixin, Base):
    __tablename__ = "stores"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    store_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    address: Mapped[str] = mapped_column(String(500), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(50), nullable=False)
    zip_code: Mapped[str] = mapped_column(String(20), nullable=False)
    district: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    banner: Mapped[str] = mapped_column(String(100), nullable=False)
    square_footage: Mapped[int] = mapped_column(Integer, nullable=False)
    department_count: Mapped[int] = mapped_column(Integer, nullable=False, default=6)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    labor_budget_pct: Mapped[float] = mapped_column(Float, default=12.0, nullable=False)
    shrinkage_target_pct: Mapped[float] = mapped_column(Float, default=1.4, nullable=False)

    employees: Mapped[List["Employee"]] = relationship(back_populates="store", cascade="all, delete-orphan")
    schedules: Mapped[List["Schedule"]] = relationship(back_populates="store", cascade="all, delete-orphan")
    inventory_counts: Mapped[List["InventoryCount"]] = relationship(back_populates="store", cascade="all, delete-orphan")
    shrinkage_events: Mapped[List["ShrinkageEvent"]] = relationship(back_populates="store", cascade="all, delete-orphan")
    tasks: Mapped[List["Task"]] = relationship(back_populates="store", cascade="all, delete-orphan")
    performance_metrics: Mapped[List["PerformanceMetric"]] = relationship(back_populates="store", cascade="all, delete-orphan")
    traffic_records: Mapped[List["TrafficRecord"]] = relationship(back_populates="store", cascade="all, delete-orphan")


class Employee(TimestampMixin, Base):
    __tablename__ = "employees"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("stores.id"), nullable=False, index=True)
    employee_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    role: Mapped[Role] = mapped_column(Enum(Role), nullable=False)
    employment_type: Mapped[EmploymentType] = mapped_column(Enum(EmploymentType), nullable=False)
    hourly_rate: Mapped[float] = mapped_column(Float, nullable=False)
    department: Mapped[str] = mapped_column(String(100), nullable=True)
    certifications: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_minor: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    max_weekly_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=40)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    hire_date: Mapped[date] = mapped_column(Date, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)

    store: Mapped["Store"] = relationship(back_populates="employees")
    schedules: Mapped[List["Schedule"]] = relationship(back_populates="employee", cascade="all, delete-orphan")
    assigned_tasks: Mapped[List["Task"]] = relationship(back_populates="assigned_to_employee", foreign_keys="Task.assigned_to")

    __table_args__ = (
        CheckConstraint("hourly_rate > 0", name="ck_employee_hourly_rate_positive"),
        Index("ix_employees_store_role", "store_id", "role"),
    )


class Schedule(TimestampMixin, Base):
    __tablename__ = "schedules"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("stores.id"), nullable=False, index=True)
    employee_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True)
    schedule_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    shift_type: Mapped[ShiftType] = mapped_column(Enum(ShiftType), nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    department: Mapped[str] = mapped_column(String(100), nullable=True)
    break_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    store: Mapped["Store"] = relationship(back_populates="schedules")
    employee: Mapped["Employee"] = relationship(back_populates="schedules")

    __table_args__ = (
        UniqueConstraint("employee_id", "schedule_date", "shift_type", name="uq_employee_date_shift"),
        Index("ix_schedules_store_date", "store_id", "schedule_date"),
    )


class InventoryItem(TimestampMixin, Base):
    __tablename__ = "inventory_items"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sku: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    department: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    unit_cost: Mapped[float] = mapped_column(Float, nullable=False)
    unit_retail: Mapped[float] = mapped_column(Float, nullable=False)
    abc_class: Mapped[ABCClass] = mapped_column(Enum(ABCClass), nullable=False, default=ABCClass.C)
    reorder_point: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class InventoryCount(TimestampMixin, Base):
    __tablename__ = "inventory_counts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("stores.id"), nullable=False, index=True)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inventory_items.id"), nullable=False, index=True)
    count_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    system_on_hand: Mapped[int] = mapped_column(Integer, nullable=False)
    physical_count: Mapped[int] = mapped_column(Integer, nullable=False)
    variance: Mapped[int] = mapped_column(Integer, nullable=False)
    variance_pct: Mapped[float] = mapped_column(Float, nullable=False)
    variance_value: Mapped[float] = mapped_column(Float, nullable=False)
    is_cycle_count: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    counted_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    store: Mapped["Store"] = relationship(back_populates="inventory_counts")
    item: Mapped["InventoryItem"] = relationship()

    __table_args__ = (
        Index("ix_inv_counts_store_date", "store_id", "count_date"),
    )


class ShrinkageEvent(TimestampMixin, Base):
    __tablename__ = "shrinkage_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("stores.id"), nullable=False, index=True)
    event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    department: Mapped[str] = mapped_column(String(100), nullable=False)
    cause: Mapped[ShrinkageCause] = mapped_column(Enum(ShrinkageCause), nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    unit_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    item_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inventory_items.id"), nullable=True)
    detected_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    store: Mapped["Store"] = relationship(back_populates="shrinkage_events")

    __table_args__ = (
        Index("ix_shrinkage_store_date_cause", "store_id", "event_date", "cause"),
    )


class Task(TimestampMixin, Base):
    __tablename__ = "tasks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("stores.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[TaskCategory] = mapped_column(Enum(TaskCategory), nullable=False)
    priority: Mapped[TaskPriority] = mapped_column(Enum(TaskPriority), nullable=False, default=TaskPriority.MEDIUM)
    status: Mapped[TaskStatus] = mapped_column(Enum(TaskStatus), nullable=False, default=TaskStatus.PENDING, index=True)
    assigned_to: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=True)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_recurring: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    recurrence_pattern: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    requires_photo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    photo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    urgency_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    impact_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    compliance_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    store: Mapped["Store"] = relationship(back_populates="tasks")
    assigned_to_employee: Mapped[Optional["Employee"]] = relationship(back_populates="assigned_tasks", foreign_keys=[assigned_to])

    __table_args__ = (
        Index("ix_tasks_store_status", "store_id", "status"),
        Index("ix_tasks_store_due", "store_id", "due_date"),
    )


class PerformanceMetric(TimestampMixin, Base):
    __tablename__ = "performance_metrics"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("stores.id"), nullable=False, index=True)
    metric_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    net_sales: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    transaction_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    traffic_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    units_sold: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    labor_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    labor_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    shrinkage_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    csat_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    safety_incidents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comp_sales_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    store: Mapped["Store"] = relationship(back_populates="performance_metrics")

    __table_args__ = (
        UniqueConstraint("store_id", "metric_date", name="uq_performance_store_date"),
        Index("ix_perf_store_date", "store_id", "metric_date"),
    )


class TrafficRecord(TimestampMixin, Base):
    __tablename__ = "traffic_records"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("stores.id"), nullable=False, index=True)
    record_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    hour: Mapped[int] = mapped_column(Integer, nullable=False)
    customer_count: Mapped[int] = mapped_column(Integer, nullable=False)
    transaction_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    zone: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    weather_condition: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    temperature_f: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    store: Mapped["Store"] = relationship(back_populates="traffic_records")

    __table_args__ = (
        CheckConstraint("hour >= 0 AND hour <= 23", name="ck_traffic_hour_valid"),
        UniqueConstraint("store_id", "record_date", "hour", "zone", name="uq_traffic_store_date_hour_zone"),
        Index("ix_traffic_store_date_hour", "store_id", "record_date", "hour"),
    )


class AuditLog(TimestampMixin, Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    store_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("stores.id"), nullable=True, index=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=True)
    action: Mapped[AuditAction] = mapped_column(Enum(AuditAction), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    detail: Mapped[str] = mapped_column(Text, nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    __table_args__ = (
        Index("ix_audit_store_action", "store_id", "action"),
        Index("ix_audit_created", "created_at"),
    )
