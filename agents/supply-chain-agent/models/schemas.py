"""Pydantic models for the Supply Chain Control Tower."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# ── Enums ────────────────────────────────────────────────────────────

class DisruptionType(str, Enum):
    WEATHER = "weather"
    GEOPOLITICAL = "geopolitical"
    SUPPLIER_FAILURE = "supplier_failure"
    LOGISTICS_DELAY = "logistics_delay"
    QUALITY_ISSUE = "quality_issue"
    DEMAND_SPIKE = "demand_spike"
    PORT_CONGESTION = "port_congestion"
    RAW_MATERIAL_SHORTAGE = "raw_material_shortage"


class Severity(int, Enum):
    MINIMAL = 1
    LOW = 2
    MODERATE = 3
    HIGH = 4
    CRITICAL = 5


class DisruptionStatus(str, Enum):
    REPORTED = "reported"
    ANALYSING = "analysing"
    RESPONSE_PLANNED = "response_planned"
    MITIGATING = "mitigating"
    RESOLVED = "resolved"


class POStatus(str, Enum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    SENT = "sent"
    ACKNOWLEDGED = "acknowledged"
    PARTIALLY_RECEIVED = "partially_received"
    RECEIVED = "received"
    CANCELLED = "cancelled"


class ShipmentStatus(str, Enum):
    BOOKED = "booked"
    PICKED_UP = "picked_up"
    IN_TRANSIT = "in_transit"
    AT_PORT = "at_port"
    CUSTOMS = "customs"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    EXCEPTION = "exception"


class AlertPriority(str, Enum):
    INFO = "info"
    WARNING = "warning"
    URGENT = "urgent"
    CRITICAL = "critical"


# ── Core Models ──────────────────────────────────────────────────────

class Supplier(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    country: str
    region: str
    tier: int = Field(ge=1, le=3, description="Supply tier: 1=direct, 2=sub-tier, 3=raw-material")
    reliability_score: float = Field(ge=0.0, le=1.0)
    lead_time_days: float
    materials: list[str] = Field(default_factory=list)
    contact_email: Optional[str] = None
    is_active: bool = True
    last_assessment: Optional[datetime] = None


class Material(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    material_number: str
    description: str
    unit_of_measure: str = "EA"
    category: str = ""
    critical: bool = False
    suppliers: list[str] = Field(default_factory=list, description="Supplier IDs")
    unit_cost: float = 0.0
    currency: str = "USD"


class InventoryPosition(BaseModel):
    material_id: str
    material_number: str
    description: str
    plant: str
    storage_location: str
    unrestricted_stock: float
    in_quality: float = 0.0
    blocked: float = 0.0
    in_transit: float = 0.0
    on_order: float = 0.0
    safety_stock: float = 0.0
    reorder_point: float = 0.0
    unit_of_measure: str = "EA"
    last_updated: datetime = Field(default_factory=datetime.utcnow)
    days_of_supply: Optional[float] = None


class PurchaseOrderLine(BaseModel):
    line_number: int
    material_number: str
    description: str
    quantity: float
    unit_price: float
    currency: str = "USD"
    delivery_date: datetime
    plant: str
    storage_location: str = ""


class PurchaseOrder(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    po_number: Optional[str] = None
    supplier_id: str
    supplier_name: str
    status: POStatus = POStatus.DRAFT
    lines: list[PurchaseOrderLine] = Field(default_factory=list)
    total_value: float = 0.0
    currency: str = "USD"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    approved_at: Optional[datetime] = None
    approved_by: Optional[str] = None
    notes: str = ""
    disruption_id: Optional[str] = None


class ShipmentEvent(BaseModel):
    timestamp: datetime
    location: str
    status: str
    description: str


class Shipment(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    tracking_number: str
    carrier: str
    carrier_service: str = ""
    status: ShipmentStatus = ShipmentStatus.BOOKED
    origin: str
    destination: str
    estimated_departure: Optional[datetime] = None
    estimated_arrival: Optional[datetime] = None
    actual_departure: Optional[datetime] = None
    actual_arrival: Optional[datetime] = None
    weight_kg: float = 0.0
    events: list[ShipmentEvent] = Field(default_factory=list)
    po_number: Optional[str] = None
    material_numbers: list[str] = Field(default_factory=list)


# ── Disruption ───────────────────────────────────────────────────────

class DisruptionImpact(BaseModel):
    affected_materials: list[str] = Field(default_factory=list)
    affected_suppliers: list[str] = Field(default_factory=list)
    affected_plants: list[str] = Field(default_factory=list)
    estimated_revenue_impact: Optional[float] = None
    estimated_duration_days: Optional[float] = None
    cascading_risks: list[str] = Field(default_factory=list)


class ResponseAction(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    action_type: str
    description: str
    assigned_to: Optional[str] = None
    priority: int = Field(ge=1, le=5)
    status: str = "pending"
    estimated_cost: Optional[float] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ResponsePlan(BaseModel):
    actions: list[ResponseAction] = Field(default_factory=list)
    total_estimated_cost: float = 0.0
    recommended_by: str = ""
    confidence_score: float = 0.0
    created_at: datetime = Field(default_factory=datetime.utcnow)


class DisruptionCreate(BaseModel):
    title: str
    description: str
    disruption_type: DisruptionType
    region: str
    affected_suppliers: list[str] = Field(default_factory=list)
    affected_materials: list[str] = Field(default_factory=list)
    reported_by: str = ""


class Disruption(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str
    disruption_type: DisruptionType
    severity: Severity = Severity.MODERATE
    status: DisruptionStatus = DisruptionStatus.REPORTED
    region: str
    affected_suppliers: list[str] = Field(default_factory=list)
    affected_materials: list[str] = Field(default_factory=list)
    impact: Optional[DisruptionImpact] = None
    response_plan: Optional[ResponsePlan] = None
    reported_at: datetime = Field(default_factory=datetime.utcnow)
    resolved_at: Optional[datetime] = None
    reported_by: str = ""
    analyst_notes: str = ""


# ── Simulation ───────────────────────────────────────────────────────

class SimulationScenario(BaseModel):
    name: str
    description: str = ""
    disruption_type: Optional[DisruptionType] = None
    affected_suppliers: list[str] = Field(default_factory=list)
    affected_materials: list[str] = Field(default_factory=list)
    lead_time_increase_pct: float = 0.0
    demand_change_pct: float = 0.0
    supplier_reliability_override: Optional[float] = None
    duration_days: int = 30
    iterations: int = 1000


class ConfidenceInterval(BaseModel):
    mean: float
    median: float
    std_dev: float
    lower_bound: float
    upper_bound: float
    confidence_level: float = 0.95
    min_value: float
    max_value: float


class SimulationResult(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    scenario: SimulationScenario
    stockout_probability: ConfidenceInterval
    days_of_supply: ConfidenceInterval
    cost_impact: ConfidenceInterval
    delivery_delay_days: ConfidenceInterval
    iterations_run: int
    runtime_seconds: float
    created_at: datetime = Field(default_factory=datetime.utcnow)
    recommendations: list[str] = Field(default_factory=list)


# ── Alerts ───────────────────────────────────────────────────────────

class Alert(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    message: str
    priority: AlertPriority = AlertPriority.INFO
    source: str = ""
    disruption_id: Optional[str] = None
    data: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None


# ── API request / response helpers ───────────────────────────────────

class PurchaseOrderCreate(BaseModel):
    supplier_id: str
    supplier_name: str
    lines: list[PurchaseOrderLine]
    notes: str = ""
    disruption_id: Optional[str] = None
    auto_approve: bool = False


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str
    uptime_seconds: float
    database: str = "unknown"
    redis: str = "unknown"
    kafka: str = "unknown"
