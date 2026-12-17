"""Pydantic schemas for request/response validation."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from .models import (
    AnomalySeverity,
    AssetStatus,
    AssetType,
    MaintenanceStrategy,
    PartCriticality,
    SensorType,
    UserRole,
    WorkOrderPriority,
    WorkOrderStatus,
)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class TokenRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: UserRole
    user_id: str


class UserCreate(BaseModel):
    email: str
    password: str
    full_name: str
    role: UserRole = UserRole.TECHNICIAN


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Asset
# ---------------------------------------------------------------------------

class AssetCreate(BaseModel):
    name: str
    asset_tag: str
    asset_type: AssetType
    manufacturer: Optional[str] = None
    model_number: Optional[str] = None
    serial_number: Optional[str] = None
    location: str
    install_date: Optional[datetime] = None
    criticality: int = Field(3, ge=1, le=5)
    failure_cost_per_hour: float = 10000.0


class AssetUpdate(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    status: Optional[AssetStatus] = None
    criticality: Optional[int] = Field(None, ge=1, le=5)
    health_index: Optional[float] = Field(None, ge=0, le=100)
    operating_hours: Optional[float] = None
    failure_cost_per_hour: Optional[float] = None


class AssetOut(BaseModel):
    id: str
    name: str
    asset_tag: str
    asset_type: AssetType
    manufacturer: Optional[str]
    model_number: Optional[str]
    serial_number: Optional[str]
    location: str
    install_date: Optional[datetime]
    status: AssetStatus
    criticality: int
    health_index: float
    operating_hours: float
    failure_cost_per_hour: float
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Sensor
# ---------------------------------------------------------------------------

class SensorCreate(BaseModel):
    asset_id: str
    name: str
    sensor_type: SensorType
    unit: str
    min_threshold: Optional[float] = None
    max_threshold: Optional[float] = None
    failure_threshold: Optional[float] = None


class SensorOut(BaseModel):
    id: str
    asset_id: str
    name: str
    sensor_type: SensorType
    unit: str
    min_threshold: Optional[float]
    max_threshold: Optional[float]
    failure_threshold: Optional[float]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Sensor Reading
# ---------------------------------------------------------------------------

class SensorReadingCreate(BaseModel):
    sensor_id: str
    timestamp: datetime
    value: float
    quality: float = 1.0
    operating_load: Optional[float] = None
    ambient_temp: Optional[float] = None


class SensorReadingBatch(BaseModel):
    readings: list[SensorReadingCreate]


class SensorReadingOut(BaseModel):
    id: str
    sensor_id: str
    timestamp: datetime
    value: float
    quality: float
    operating_load: Optional[float]
    ambient_temp: Optional[float]

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Anomaly
# ---------------------------------------------------------------------------

class AnomalyOut(BaseModel):
    id: str
    sensor_id: str
    asset_id: str
    detected_at: datetime
    severity: AnomalySeverity
    anomaly_score: float
    detection_method: str
    description: Optional[str]
    sensor_value: float
    expected_value: Optional[float]
    is_acknowledged: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AnomalyAcknowledge(BaseModel):
    acknowledged_by: str


# ---------------------------------------------------------------------------
# Prediction
# ---------------------------------------------------------------------------

class PredictionOut(BaseModel):
    id: str
    asset_id: str
    predicted_at: datetime
    rul_days: float
    rul_lower_bound: Optional[float]
    rul_upper_bound: Optional[float]
    confidence: float
    failure_probability_7d: Optional[float]
    failure_probability_30d: Optional[float]
    failure_probability_90d: Optional[float]
    health_index: float
    failure_mode: Optional[str]
    model_version: str
    degradation_model: Optional[str]

    model_config = {"from_attributes": True}


class PredictionRequest(BaseModel):
    asset_id: str
    sensor_window_hours: int = 168  # 7 days default


# ---------------------------------------------------------------------------
# Work Order
# ---------------------------------------------------------------------------

class WorkOrderCreate(BaseModel):
    asset_id: str
    title: str
    description: Optional[str] = None
    priority: WorkOrderPriority = WorkOrderPriority.MEDIUM
    maintenance_strategy: Optional[MaintenanceStrategy] = None
    assigned_to: Optional[str] = None
    scheduled_start: Optional[datetime] = None
    scheduled_end: Optional[datetime] = None
    estimated_cost: Optional[float] = None
    estimated_downtime_hours: Optional[float] = None
    prediction_id: Optional[str] = None


class WorkOrderUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[WorkOrderStatus] = None
    priority: Optional[WorkOrderPriority] = None
    assigned_to: Optional[str] = None
    scheduled_start: Optional[datetime] = None
    scheduled_end: Optional[datetime] = None
    actual_start: Optional[datetime] = None
    actual_end: Optional[datetime] = None
    estimated_cost: Optional[float] = None
    actual_cost: Optional[float] = None
    actual_downtime_hours: Optional[float] = None
    root_cause: Optional[str] = None
    resolution: Optional[str] = None


class WorkOrderOut(BaseModel):
    id: str
    asset_id: str
    title: str
    description: Optional[str]
    status: WorkOrderStatus
    priority: WorkOrderPriority
    maintenance_strategy: Optional[MaintenanceStrategy]
    assigned_to: Optional[str]
    scheduled_start: Optional[datetime]
    scheduled_end: Optional[datetime]
    actual_start: Optional[datetime]
    actual_end: Optional[datetime]
    estimated_cost: Optional[float]
    actual_cost: Optional[float]
    estimated_downtime_hours: Optional[float]
    actual_downtime_hours: Optional[float]
    root_cause: Optional[str]
    resolution: Optional[str]
    prediction_id: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Spare Parts
# ---------------------------------------------------------------------------

class SparePartCreate(BaseModel):
    part_number: str
    name: str
    description: Optional[str] = None
    criticality: PartCriticality = PartCriticality.ESSENTIAL
    quantity_on_hand: int = 0
    unit_cost: float
    lead_time_days: int = 7
    supplier: Optional[str] = None
    compatible_asset_types: Optional[str] = None
    annual_demand: int = 0


class SparePartUpdate(BaseModel):
    name: Optional[str] = None
    quantity_on_hand: Optional[int] = None
    reorder_point: Optional[int] = None
    safety_stock: Optional[int] = None
    eoq: Optional[int] = None
    unit_cost: Optional[float] = None
    lead_time_days: Optional[int] = None
    supplier: Optional[str] = None
    annual_demand: Optional[int] = None


class SparePartOut(BaseModel):
    id: str
    part_number: str
    name: str
    description: Optional[str]
    criticality: PartCriticality
    quantity_on_hand: int
    reorder_point: int
    safety_stock: int
    eoq: Optional[int]
    unit_cost: float
    lead_time_days: int
    supplier: Optional[str]
    compatible_asset_types: Optional[str]
    annual_demand: int
    last_ordered: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditLogOut(BaseModel):
    id: str
    user_id: Optional[str]
    action: str
    resource_type: str
    resource_id: Optional[str]
    details: Optional[str]
    ip_address: Optional[str]
    timestamp: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Agent / Chat
# ---------------------------------------------------------------------------

class ChatMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    message: str
    asset_id: Optional[str] = None
    conversation_history: list[ChatMessage] = []


class ChatResponse(BaseModel):
    reply: str
    tool_calls: list[dict] = []
    predictions: list[dict] = []
    anomalies: list[dict] = []
    work_orders: list[dict] = []


# ---------------------------------------------------------------------------
# Maintenance Scheduling
# ---------------------------------------------------------------------------

class ScheduleRequest(BaseModel):
    asset_id: str
    maintenance_type: str = "predictive"
    preferred_window_start: Optional[datetime] = None
    preferred_window_end: Optional[datetime] = None
    max_cost: Optional[float] = None


class ScheduleResult(BaseModel):
    optimal_date: datetime
    cost_estimate: float
    risk_score: float
    downtime_hours: float
    strategy: MaintenanceStrategy
    rationale: str


# ---------------------------------------------------------------------------
# Root Cause Analysis
# ---------------------------------------------------------------------------

class RootCauseRequest(BaseModel):
    asset_id: str
    symptoms: list[str]
    anomaly_ids: list[str] = []


class CauseNode(BaseModel):
    cause: str
    probability: float
    evidence: list[str] = []
    children: list["CauseNode"] = []


class RootCauseResult(BaseModel):
    top_causes: list[CauseNode]
    fault_tree: dict
    recommended_actions: list[str]
    confidence: float


# ---------------------------------------------------------------------------
# Downtime Cost
# ---------------------------------------------------------------------------

class DowntimeCostRequest(BaseModel):
    asset_id: str
    downtime_hours: float
    is_planned: bool = True


class DowntimeCostResult(BaseModel):
    direct_cost: float
    indirect_cost: float
    total_cost: float
    cost_per_hour: float
    lost_production_units: float
    comparison_planned_vs_unplanned: Optional[dict] = None
