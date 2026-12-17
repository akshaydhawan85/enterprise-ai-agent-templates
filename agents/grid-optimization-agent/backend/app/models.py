"""SQLAlchemy async ORM models for the grid optimization domain."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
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
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    """Declarative base for all models."""
    pass


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class FuelType(str, enum.Enum):
    NUCLEAR = "nuclear"
    COAL = "coal"
    GAS_CC = "gas_cc"        # Combined cycle
    GAS_CT = "gas_ct"        # Combustion turbine
    OIL = "oil"
    HYDRO = "hydro"
    SOLAR = "solar"
    WIND = "wind"
    BATTERY = "battery"


class GeneratorStatus(str, enum.Enum):
    ONLINE = "online"
    OFFLINE = "offline"
    STARTING = "starting"
    STOPPING = "stopping"
    MAINTENANCE = "maintenance"
    FORCED_OUTAGE = "forced_outage"


class AlertSeverity(str, enum.Enum):
    NORMAL = "normal"
    WATCH = "watch"
    WARNING = "warning"
    EMERGENCY = "emergency"
    RESTORATIVE = "restorative"


class DRProgramType(str, enum.Enum):
    DIRECT_LOAD_CONTROL = "direct_load_control"
    INTERRUPTIBLE = "interruptible"
    ECONOMIC = "economic"
    EMERGENCY = "emergency"


class DREventStatus(str, enum.Enum):
    PENDING = "pending"
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    SETTLED = "settled"


class UserRole(str, enum.Enum):
    GRID_OPERATOR = "grid_operator"
    DISPATCHER = "dispatcher"
    ANALYST = "analyst"
    ENGINEER = "engineer"
    ADMIN = "admin"


class ForecastType(str, enum.Enum):
    LOAD = "load"
    SOLAR = "solar"
    WIND = "wind"
    NET_LOAD = "net_load"


class DispatchStatus(str, enum.Enum):
    DRAFT = "draft"
    APPROVED = "approved"
    ACTIVE = "active"
    COMPLETED = "completed"
    SUPERSEDED = "superseded"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username = Column(String(128), unique=True, nullable=False, index=True)
    email = Column(String(256), unique=True, nullable=False)
    hashed_password = Column(String(512), nullable=False)
    role = Column(Enum(UserRole), nullable=False, default=UserRole.ANALYST)
    full_name = Column(String(256))
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Generator(Base):
    __tablename__ = "generators"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(256), nullable=False)
    fuel_type = Column(Enum(FuelType), nullable=False, index=True)
    capacity_mw = Column(Float, nullable=False)
    min_output_mw = Column(Float, nullable=False, default=0.0)
    ramp_rate_mw_per_min = Column(Float, nullable=False, default=5.0)
    heat_rate_btu_per_kwh = Column(Float)  # Thermal efficiency
    marginal_cost_per_mwh = Column(Float, nullable=False)
    startup_cost = Column(Float, nullable=False, default=0.0)
    no_load_cost_per_hr = Column(Float, nullable=False, default=0.0)
    min_run_time_hrs = Column(Float, nullable=False, default=1.0)
    min_down_time_hrs = Column(Float, nullable=False, default=1.0)
    vom_per_mwh = Column(Float, nullable=False, default=2.0)  # Variable O&M
    status = Column(Enum(GeneratorStatus), nullable=False, default=GeneratorStatus.OFFLINE)
    latitude = Column(Float)
    longitude = Column(Float)
    zone_id = Column(UUID(as_uuid=True), ForeignKey("load_zones.id"), nullable=True)
    must_run = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    zone = relationship("LoadZone", back_populates="generators")

    __table_args__ = (
        Index("ix_generators_fuel_status", "fuel_type", "status"),
    )


class LoadZone(Base):
    __tablename__ = "load_zones"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(128), unique=True, nullable=False)
    peak_load_mw = Column(Float, nullable=False)
    base_load_mw = Column(Float, nullable=False)
    latitude = Column(Float)
    longitude = Column(Float)
    transmission_capacity_mw = Column(Float, nullable=False, default=10000.0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    generators = relationship("Generator", back_populates="zone")
    forecasts = relationship("Forecast", back_populates="zone")


class Forecast(Base):
    __tablename__ = "forecasts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    zone_id = Column(UUID(as_uuid=True), ForeignKey("load_zones.id"), nullable=False)
    forecast_type = Column(Enum(ForecastType), nullable=False)
    target_datetime = Column(DateTime(timezone=True), nullable=False)
    horizon_hours = Column(Integer, nullable=False)
    value_mw = Column(Float, nullable=False)
    confidence_lower_mw = Column(Float)
    confidence_upper_mw = Column(Float)
    temperature_f = Column(Float)
    weather_data = Column(JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    zone = relationship("LoadZone", back_populates="forecasts")

    __table_args__ = (
        Index("ix_forecasts_zone_type_dt", "zone_id", "forecast_type", "target_datetime"),
    )


class DispatchPlan(Base):
    __tablename__ = "dispatch_plans"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(256), nullable=False)
    status = Column(Enum(DispatchStatus), nullable=False, default=DispatchStatus.DRAFT)
    period_start = Column(DateTime(timezone=True), nullable=False)
    period_end = Column(DateTime(timezone=True), nullable=False)
    total_load_mw = Column(Float, nullable=False)
    total_generation_mw = Column(Float, nullable=False)
    total_cost = Column(Float, nullable=False)
    reserve_margin_pct = Column(Float)
    schedule = Column(JSONB, nullable=False)  # {generator_id: [{hour, mw, status}]}
    constraints_satisfied = Column(Boolean, default=True)
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    approved_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime(timezone=True))

    __table_args__ = (
        Index("ix_dispatch_plans_period", "period_start", "period_end"),
    )


class DemandResponseProgram(Base):
    __tablename__ = "demand_response_programs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(256), nullable=False)
    program_type = Column(Enum(DRProgramType), nullable=False)
    total_capacity_mw = Column(Float, nullable=False)
    enrolled_customers = Column(Integer, nullable=False, default=0)
    price_per_mwh = Column(Float, nullable=False)
    notification_lead_time_min = Column(Integer, nullable=False, default=30)
    max_event_duration_hrs = Column(Float, nullable=False, default=4.0)
    max_events_per_season = Column(Integer, nullable=False, default=20)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    events = relationship("DemandResponseEvent", back_populates="program")


class DemandResponseEvent(Base):
    __tablename__ = "demand_response_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    program_id = Column(UUID(as_uuid=True), ForeignKey("demand_response_programs.id"), nullable=False)
    status = Column(Enum(DREventStatus), nullable=False, default=DREventStatus.PENDING)
    event_start = Column(DateTime(timezone=True), nullable=False)
    event_end = Column(DateTime(timezone=True), nullable=False)
    requested_mw = Column(Float, nullable=False)
    delivered_mw = Column(Float)
    baseline_mw = Column(Float)
    settlement_amount = Column(Float)
    trigger_reason = Column(Text)
    weather_conditions = Column(JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    settled_at = Column(DateTime(timezone=True))

    program = relationship("DemandResponseProgram", back_populates="events")

    __table_args__ = (
        Index("ix_dr_events_status_start", "status", "event_start"),
    )


class GridAlert(Base):
    __tablename__ = "grid_alerts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    severity = Column(Enum(AlertSeverity), nullable=False)
    category = Column(String(64), nullable=False)  # frequency, voltage, reserve, congestion
    message = Column(Text, nullable=False)
    metric_name = Column(String(128))
    metric_value = Column(Float)
    threshold_value = Column(Float)
    zone_id = Column(UUID(as_uuid=True), ForeignKey("load_zones.id"), nullable=True)
    is_active = Column(Boolean, default=True)
    acknowledged_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True))
    resolved_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("ix_grid_alerts_severity_active", "severity", "is_active"),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    action = Column(String(64), nullable=False)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(128))
    detail = Column(JSONB)
    ip_address = Column(String(45))
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    __table_args__ = (
        Index("ix_audit_user_action", "user_id", "action"),
    )


class TransmissionLine(Base):
    __tablename__ = "transmission_lines"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(256), nullable=False)
    from_zone_id = Column(UUID(as_uuid=True), ForeignKey("load_zones.id"), nullable=False)
    to_zone_id = Column(UUID(as_uuid=True), ForeignKey("load_zones.id"), nullable=False)
    capacity_mw = Column(Float, nullable=False)
    impedance_pu = Column(Float, nullable=False, default=0.01)
    current_flow_mw = Column(Float, nullable=False, default=0.0)
    is_in_service = Column(Boolean, default=True)
    voltage_kv = Column(Float, nullable=False, default=345.0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("ix_transmission_zones", "from_zone_id", "to_zone_id"),
    )
