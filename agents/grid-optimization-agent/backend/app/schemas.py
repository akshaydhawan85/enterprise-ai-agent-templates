"""Pydantic schemas for request/response validation."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from .models import (
    AlertSeverity,
    DispatchStatus,
    DREventStatus,
    DRProgramType,
    ForecastType,
    FuelType,
    GeneratorStatus,
    UserRole,
)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class TokenRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    expires_in: int


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=128)
    email: str
    password: str = Field(..., min_length=8)
    role: UserRole = UserRole.ANALYST
    full_name: Optional[str] = None


class UserOut(BaseModel):
    id: uuid.UUID
    username: str
    email: str
    role: UserRole
    full_name: Optional[str]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------

class GeneratorCreate(BaseModel):
    name: str
    fuel_type: FuelType
    capacity_mw: float = Field(..., gt=0)
    min_output_mw: float = Field(0.0, ge=0)
    ramp_rate_mw_per_min: float = Field(5.0, gt=0)
    heat_rate_btu_per_kwh: Optional[float] = None
    marginal_cost_per_mwh: float = Field(..., ge=0)
    startup_cost: float = Field(0.0, ge=0)
    no_load_cost_per_hr: float = Field(0.0, ge=0)
    min_run_time_hrs: float = Field(1.0, gt=0)
    min_down_time_hrs: float = Field(1.0, gt=0)
    vom_per_mwh: float = Field(2.0, ge=0)
    status: GeneratorStatus = GeneratorStatus.OFFLINE
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    zone_id: Optional[uuid.UUID] = None
    must_run: bool = False


class GeneratorOut(BaseModel):
    id: uuid.UUID
    name: str
    fuel_type: FuelType
    capacity_mw: float
    min_output_mw: float
    ramp_rate_mw_per_min: float
    heat_rate_btu_per_kwh: Optional[float]
    marginal_cost_per_mwh: float
    startup_cost: float
    no_load_cost_per_hr: float
    min_run_time_hrs: float
    min_down_time_hrs: float
    vom_per_mwh: float
    status: GeneratorStatus
    latitude: Optional[float]
    longitude: Optional[float]
    zone_id: Optional[uuid.UUID]
    must_run: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class GeneratorUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[GeneratorStatus] = None
    capacity_mw: Optional[float] = None
    marginal_cost_per_mwh: Optional[float] = None


# ---------------------------------------------------------------------------
# Load Zone
# ---------------------------------------------------------------------------

class LoadZoneCreate(BaseModel):
    name: str
    peak_load_mw: float = Field(..., gt=0)
    base_load_mw: float = Field(..., gt=0)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    transmission_capacity_mw: float = Field(10000.0, gt=0)


class LoadZoneOut(BaseModel):
    id: uuid.UUID
    name: str
    peak_load_mw: float
    base_load_mw: float
    latitude: Optional[float]
    longitude: Optional[float]
    transmission_capacity_mw: float
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Forecast
# ---------------------------------------------------------------------------

class ForecastRequest(BaseModel):
    zone_id: uuid.UUID
    forecast_type: ForecastType
    target_datetime: datetime
    horizon_hours: int = Field(24, ge=1, le=8760)
    temperature_f: Optional[float] = None
    weather_data: Optional[dict[str, Any]] = None


class ForecastOut(BaseModel):
    id: uuid.UUID
    zone_id: uuid.UUID
    forecast_type: ForecastType
    target_datetime: datetime
    horizon_hours: int
    value_mw: float
    confidence_lower_mw: Optional[float]
    confidence_upper_mw: Optional[float]
    temperature_f: Optional[float]
    weather_data: Optional[dict[str, Any]]
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Dispatch Plan
# ---------------------------------------------------------------------------

class DispatchRequest(BaseModel):
    period_start: datetime
    period_end: datetime
    total_load_mw: float = Field(..., gt=0)
    reserve_margin_pct: float = Field(15.0, ge=0, le=100)


class DispatchPlanOut(BaseModel):
    id: uuid.UUID
    name: str
    status: DispatchStatus
    period_start: datetime
    period_end: datetime
    total_load_mw: float
    total_generation_mw: float
    total_cost: float
    reserve_margin_pct: Optional[float]
    schedule: dict[str, Any]
    constraints_satisfied: bool
    notes: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class DispatchApproval(BaseModel):
    approved: bool
    notes: Optional[str] = None


# ---------------------------------------------------------------------------
# Demand Response
# ---------------------------------------------------------------------------

class DRProgramCreate(BaseModel):
    name: str
    program_type: DRProgramType
    total_capacity_mw: float = Field(..., gt=0)
    enrolled_customers: int = Field(0, ge=0)
    price_per_mwh: float = Field(..., gt=0)
    notification_lead_time_min: int = Field(30, ge=0)
    max_event_duration_hrs: float = Field(4.0, gt=0)
    max_events_per_season: int = Field(20, gt=0)


class DRProgramOut(BaseModel):
    id: uuid.UUID
    name: str
    program_type: DRProgramType
    total_capacity_mw: float
    enrolled_customers: int
    price_per_mwh: float
    notification_lead_time_min: int
    max_event_duration_hrs: float
    max_events_per_season: int
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class DREventCreate(BaseModel):
    program_id: uuid.UUID
    event_start: datetime
    event_end: datetime
    requested_mw: float = Field(..., gt=0)
    trigger_reason: Optional[str] = None
    weather_conditions: Optional[dict[str, Any]] = None


class DREventOut(BaseModel):
    id: uuid.UUID
    program_id: uuid.UUID
    status: DREventStatus
    event_start: datetime
    event_end: datetime
    requested_mw: float
    delivered_mw: Optional[float]
    baseline_mw: Optional[float]
    settlement_amount: Optional[float]
    trigger_reason: Optional[str]
    weather_conditions: Optional[dict[str, Any]]
    created_at: datetime
    settled_at: Optional[datetime]

    model_config = {"from_attributes": True}


class DRSettlement(BaseModel):
    delivered_mw: float = Field(..., ge=0)
    baseline_mw: float = Field(..., gt=0)


# ---------------------------------------------------------------------------
# Grid Alert
# ---------------------------------------------------------------------------

class GridAlertOut(BaseModel):
    id: uuid.UUID
    severity: AlertSeverity
    category: str
    message: str
    metric_name: Optional[str]
    metric_value: Optional[float]
    threshold_value: Optional[float]
    zone_id: Optional[uuid.UUID]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Stability
# ---------------------------------------------------------------------------

class StabilitySnapshot(BaseModel):
    frequency_hz: float
    voltage_pu: float
    reserve_margin_pct: float
    spinning_reserve_mw: float
    non_spinning_reserve_mw: float
    total_load_mw: float
    total_generation_mw: float
    renewable_pct: float
    alert_level: AlertSeverity
    alerts: list[str]
    timestamp: datetime


# ---------------------------------------------------------------------------
# Congestion
# ---------------------------------------------------------------------------

class CongestionResult(BaseModel):
    line_id: uuid.UUID
    line_name: str
    from_zone: str
    to_zone: str
    flow_mw: float
    capacity_mw: float
    utilization_pct: float
    congestion_cost_per_mwh: float
    lmp_source: float
    lmp_sink: float
    is_congested: bool


class LMPResult(BaseModel):
    zone_id: uuid.UUID
    zone_name: str
    lmp_total: float
    energy_component: float
    congestion_component: float
    loss_component: float
    timestamp: datetime


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class AgentMessage(BaseModel):
    message: str
    context: Optional[dict[str, Any]] = None


class AgentResponse(BaseModel):
    response: str
    tool_calls: list[dict[str, Any]] = []
    recommendations: list[str] = []
    alerts: list[str] = []


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditLogOut(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    detail: Optional[dict[str, Any]] = None
    ip_address: Optional[str] = None
    timestamp: datetime

    model_config = {"from_attributes": True}
