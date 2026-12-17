"""SQLAlchemy async ORM models for the predictive maintenance domain."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class AssetStatus(str, enum.Enum):
    OPERATIONAL = "operational"
    DEGRADED = "degraded"
    WARNING = "warning"
    CRITICAL = "critical"
    DOWN = "down"
    MAINTENANCE = "maintenance"
    DECOMMISSIONED = "decommissioned"


class AssetType(str, enum.Enum):
    PUMP = "pump"
    MOTOR = "motor"
    COMPRESSOR = "compressor"
    CONVEYOR = "conveyor"
    TRANSFORMER = "transformer"
    CNC_MACHINE = "cnc_machine"
    HVAC = "hvac"
    GENERATOR = "generator"
    TURBINE = "turbine"
    HEAT_EXCHANGER = "heat_exchanger"


class SensorType(str, enum.Enum):
    VIBRATION = "vibration"
    TEMPERATURE = "temperature"
    PRESSURE = "pressure"
    CURRENT = "current"
    FLOW_RATE = "flow_rate"
    OIL_LEVEL = "oil_level"
    HUMIDITY = "humidity"
    RPM = "rpm"
    DISSOLVED_GAS = "dissolved_gas"
    NOISE = "noise"


class AnomalySeverity(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    EMERGENCY = "emergency"


class WorkOrderStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING = "pending"
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class WorkOrderPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"
    EMERGENCY = "emergency"


class MaintenanceStrategy(str, enum.Enum):
    REACTIVE = "reactive"
    PREVENTIVE = "preventive"
    PREDICTIVE = "predictive"
    PRESCRIPTIVE = "prescriptive"


class PartCriticality(str, enum.Enum):
    VITAL = "vital"
    ESSENTIAL = "essential"
    DESIRABLE = "desirable"


class UserRole(str, enum.Enum):
    PLANT_MANAGER = "plant_manager"
    MAINTENANCE_ENGINEER = "maintenance_engineer"
    TECHNICIAN = "technician"
    ANALYST = "analyst"
    ADMIN = "admin"


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _uuid() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), nullable=False, default=UserRole.TECHNICIAN)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    work_orders_assigned: Mapped[list["WorkOrder"]] = relationship(
        back_populates="assigned_to_user", foreign_keys="WorkOrder.assigned_to"
    )


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    asset_tag: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    asset_type: Mapped[AssetType] = mapped_column(Enum(AssetType), nullable=False)
    manufacturer: Mapped[str] = mapped_column(String(255), nullable=True)
    model_number: Mapped[str] = mapped_column(String(100), nullable=True)
    serial_number: Mapped[str] = mapped_column(String(100), nullable=True)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    install_date: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    status: Mapped[AssetStatus] = mapped_column(
        Enum(AssetStatus), nullable=False, default=AssetStatus.OPERATIONAL
    )
    criticality: Mapped[int] = mapped_column(Integer, default=3)  # 1-5
    health_index: Mapped[float] = mapped_column(Float, default=100.0)  # 0-100
    operating_hours: Mapped[float] = mapped_column(Float, default=0.0)
    failure_cost_per_hour: Mapped[float] = mapped_column(Float, default=10000.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    sensors: Mapped[list["Sensor"]] = relationship(back_populates="asset", cascade="all, delete-orphan")
    predictions: Mapped[list["Prediction"]] = relationship(back_populates="asset", cascade="all, delete-orphan")
    work_orders: Mapped[list["WorkOrder"]] = relationship(back_populates="asset", cascade="all, delete-orphan")

    __table_args__ = (Index("ix_assets_status", "status"),)


class Sensor(Base):
    __tablename__ = "sensors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("assets.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    sensor_type: Mapped[SensorType] = mapped_column(Enum(SensorType), nullable=False)
    unit: Mapped[str] = mapped_column(String(50), nullable=False)
    min_threshold: Mapped[float] = mapped_column(Float, nullable=True)
    max_threshold: Mapped[float] = mapped_column(Float, nullable=True)
    failure_threshold: Mapped[float] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    asset: Mapped["Asset"] = relationship(back_populates="sensors")
    readings: Mapped[list["SensorReading"]] = relationship(back_populates="sensor", cascade="all, delete-orphan")

    __table_args__ = (Index("ix_sensors_asset_type", "asset_id", "sensor_type"),)


class SensorReading(Base):
    __tablename__ = "sensor_readings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    sensor_id: Mapped[str] = mapped_column(String(36), ForeignKey("sensors.id"), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    quality: Mapped[float] = mapped_column(Float, default=1.0)  # 0-1 data quality indicator
    operating_load: Mapped[float] = mapped_column(Float, nullable=True)  # 0-100% load
    ambient_temp: Mapped[float] = mapped_column(Float, nullable=True)

    sensor: Mapped["Sensor"] = relationship(back_populates="readings")

    __table_args__ = (Index("ix_readings_sensor_time", "sensor_id", "timestamp"),)


class Anomaly(Base):
    __tablename__ = "anomalies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    sensor_id: Mapped[str] = mapped_column(String(36), ForeignKey("sensors.id"), nullable=False)
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("assets.id"), nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    severity: Mapped[AnomalySeverity] = mapped_column(Enum(AnomalySeverity), nullable=False)
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)  # 0-100
    detection_method: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    sensor_value: Mapped[float] = mapped_column(Float, nullable=False)
    expected_value: Mapped[float] = mapped_column(Float, nullable=True)
    is_acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)
    acknowledged_by: Mapped[str] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    __table_args__ = (Index("ix_anomalies_asset_severity", "asset_id", "severity"),)


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("assets.id"), nullable=False)
    predicted_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    rul_days: Mapped[float] = mapped_column(Float, nullable=False)  # remaining useful life
    rul_lower_bound: Mapped[float] = mapped_column(Float, nullable=True)
    rul_upper_bound: Mapped[float] = mapped_column(Float, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)  # 0-1
    failure_probability_7d: Mapped[float] = mapped_column(Float, nullable=True)
    failure_probability_30d: Mapped[float] = mapped_column(Float, nullable=True)
    failure_probability_90d: Mapped[float] = mapped_column(Float, nullable=True)
    health_index: Mapped[float] = mapped_column(Float, nullable=False)
    failure_mode: Mapped[str] = mapped_column(String(255), nullable=True)
    model_version: Mapped[str] = mapped_column(String(50), default="1.0")
    degradation_model: Mapped[str] = mapped_column(String(50), nullable=True)  # weibull, exponential, linear

    asset: Mapped["Asset"] = relationship(back_populates="predictions")

    __table_args__ = (Index("ix_predictions_asset_time", "asset_id", "predicted_at"),)


class WorkOrder(Base):
    __tablename__ = "work_orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("assets.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    status: Mapped[WorkOrderStatus] = mapped_column(
        Enum(WorkOrderStatus), nullable=False, default=WorkOrderStatus.DRAFT
    )
    priority: Mapped[WorkOrderPriority] = mapped_column(
        Enum(WorkOrderPriority), nullable=False, default=WorkOrderPriority.MEDIUM
    )
    maintenance_strategy: Mapped[MaintenanceStrategy] = mapped_column(
        Enum(MaintenanceStrategy), nullable=True
    )
    assigned_to: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    scheduled_start: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    actual_start: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    actual_end: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    estimated_cost: Mapped[float] = mapped_column(Float, nullable=True)
    actual_cost: Mapped[float] = mapped_column(Float, nullable=True)
    estimated_downtime_hours: Mapped[float] = mapped_column(Float, nullable=True)
    actual_downtime_hours: Mapped[float] = mapped_column(Float, nullable=True)
    root_cause: Mapped[str] = mapped_column(Text, nullable=True)
    resolution: Mapped[str] = mapped_column(Text, nullable=True)
    prediction_id: Mapped[str] = mapped_column(String(36), ForeignKey("predictions.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    asset: Mapped["Asset"] = relationship(back_populates="work_orders")
    assigned_to_user: Mapped["User"] = relationship(
        back_populates="work_orders_assigned", foreign_keys=[assigned_to]
    )
    parts_used: Mapped[list["WorkOrderPart"]] = relationship(back_populates="work_order", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_work_orders_status", "status"),
        Index("ix_work_orders_asset", "asset_id"),
    )


class SparePart(Base):
    __tablename__ = "spare_parts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    part_number: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    criticality: Mapped[PartCriticality] = mapped_column(Enum(PartCriticality), nullable=False)
    quantity_on_hand: Mapped[int] = mapped_column(Integer, default=0)
    reorder_point: Mapped[int] = mapped_column(Integer, default=5)
    safety_stock: Mapped[int] = mapped_column(Integer, default=2)
    eoq: Mapped[int] = mapped_column(Integer, nullable=True)
    unit_cost: Mapped[float] = mapped_column(Float, nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, default=7)
    supplier: Mapped[str] = mapped_column(String(255), nullable=True)
    compatible_asset_types: Mapped[str] = mapped_column(Text, nullable=True)  # JSON list
    annual_demand: Mapped[int] = mapped_column(Integer, default=0)
    last_ordered: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class WorkOrderPart(Base):
    __tablename__ = "work_order_parts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    work_order_id: Mapped[str] = mapped_column(String(36), ForeignKey("work_orders.id"), nullable=False)
    part_id: Mapped[str] = mapped_column(String(36), ForeignKey("spare_parts.id"), nullable=False)
    quantity_used: Mapped[int] = mapped_column(Integer, nullable=False)

    work_order: Mapped["WorkOrder"] = relationship(back_populates="parts_used")
    part: Mapped["SparePart"] = relationship()


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(36), nullable=True)
    details: Mapped[str] = mapped_column(Text, nullable=True)
    ip_address: Mapped[str] = mapped_column(String(50), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)

    __table_args__ = (Index("ix_audit_user_action", "user_id", "action"),)
