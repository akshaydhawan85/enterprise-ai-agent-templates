"""Pydantic schemas for request/response validation."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import (
    ABCClass,
    AuditAction,
    EmploymentType,
    Role,
    ShiftType,
    ShrinkageCause,
    TaskCategory,
    TaskPriority,
    TaskStatus,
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
    expires_in: int
    role: Role
    store_id: Optional[uuid.UUID] = None
    employee_id: uuid.UUID


class RefreshRequest(BaseModel):
    refresh_token: str


# ---------------------------------------------------------------------------
# Store
# ---------------------------------------------------------------------------

class StoreBase(BaseModel):
    store_number: str = Field(..., max_length=20)
    name: str = Field(..., max_length=200)
    address: str = Field(..., max_length=500)
    city: str = Field(..., max_length=100)
    state: str = Field(..., max_length=50)
    zip_code: str = Field(..., max_length=20)
    district: str = Field(..., max_length=100)
    region: str = Field(..., max_length=100)
    banner: str = Field(..., max_length=100)
    square_footage: int = Field(..., gt=0)
    department_count: int = Field(6, ge=1)
    labor_budget_pct: float = Field(12.0, ge=0, le=100)
    shrinkage_target_pct: float = Field(1.4, ge=0, le=100)


class StoreCreate(StoreBase):
    pass


class StoreUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    district: Optional[str] = None
    region: Optional[str] = None
    banner: Optional[str] = None
    square_footage: Optional[int] = None
    department_count: Optional[int] = None
    labor_budget_pct: Optional[float] = None
    shrinkage_target_pct: Optional[float] = None
    is_active: Optional[bool] = None


class StoreResponse(StoreBase):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Employee
# ---------------------------------------------------------------------------

class EmployeeBase(BaseModel):
    employee_number: str = Field(..., max_length=20)
    first_name: str = Field(..., max_length=100)
    last_name: str = Field(..., max_length=100)
    email: EmailStr
    role: Role
    employment_type: EmploymentType
    hourly_rate: float = Field(..., gt=0)
    department: Optional[str] = None
    certifications: Optional[str] = None
    is_minor: bool = False
    max_weekly_hours: int = Field(40, ge=1, le=80)
    hire_date: date


class EmployeeCreate(EmployeeBase):
    store_id: uuid.UUID
    password: str = Field(..., min_length=8)


class EmployeeUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    role: Optional[Role] = None
    employment_type: Optional[EmploymentType] = None
    hourly_rate: Optional[float] = None
    department: Optional[str] = None
    certifications: Optional[str] = None
    max_weekly_hours: Optional[int] = None
    is_active: Optional[bool] = None


class EmployeeResponse(EmployeeBase):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    store_id: uuid.UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Schedule
# ---------------------------------------------------------------------------

class ScheduleBase(BaseModel):
    employee_id: uuid.UUID
    schedule_date: date
    shift_type: ShiftType
    start_time: time
    end_time: time
    department: Optional[str] = None
    break_minutes: int = Field(0, ge=0)
    notes: Optional[str] = None


class ScheduleCreate(ScheduleBase):
    store_id: uuid.UUID


class ScheduleResponse(ScheduleBase):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    store_id: uuid.UUID
    is_published: bool
    created_at: datetime
    updated_at: datetime


class GenerateScheduleRequest(BaseModel):
    store_id: uuid.UUID
    week_start: date
    labor_budget_override: Optional[float] = None


class GenerateScheduleResponse(BaseModel):
    schedules_created: int
    total_hours: float
    labor_cost: float
    labor_pct_of_sales: float
    coverage_summary: Dict[str, Any]
    compliance_warnings: List[str]


# ---------------------------------------------------------------------------
# Inventory
# ---------------------------------------------------------------------------

class InventoryItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    sku: str
    name: str
    department: str
    category: str
    unit_cost: float
    unit_retail: float
    abc_class: ABCClass
    reorder_point: int


class InventoryCountCreate(BaseModel):
    store_id: uuid.UUID
    item_id: uuid.UUID
    system_on_hand: int
    physical_count: int
    is_cycle_count: bool = True
    notes: Optional[str] = None


class InventoryCountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    store_id: uuid.UUID
    item_id: uuid.UUID
    count_date: date
    system_on_hand: int
    physical_count: int
    variance: int
    variance_pct: float
    variance_value: float
    is_cycle_count: bool
    notes: Optional[str]
    created_at: datetime


class InventoryAuditRequest(BaseModel):
    store_id: uuid.UUID
    department: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None


class InventoryAuditResponse(BaseModel):
    total_skus_counted: int
    on_hand_accuracy_pct: float
    total_variance_units: int
    total_variance_value: float
    discrepancies: List[Dict[str, Any]]
    department_breakdown: Dict[str, Any]
    recommendations: List[str]


# ---------------------------------------------------------------------------
# Shrinkage
# ---------------------------------------------------------------------------

class ShrinkageEventCreate(BaseModel):
    store_id: uuid.UUID
    department: str
    cause: ShrinkageCause
    amount: float = Field(..., gt=0)
    unit_count: int = Field(1, ge=1)
    description: str
    item_id: Optional[uuid.UUID] = None
    detected_by: Optional[str] = None


class ShrinkageEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    store_id: uuid.UUID
    event_date: date
    department: str
    cause: ShrinkageCause
    amount: float
    unit_count: int
    description: str
    is_resolved: bool
    created_at: datetime


class ShrinkageAnalysisRequest(BaseModel):
    store_id: uuid.UUID
    date_from: Optional[date] = None
    date_to: Optional[date] = None


class ShrinkageAnalysisResponse(BaseModel):
    total_shrinkage: float
    shrinkage_pct_of_sales: float
    by_cause: Dict[str, float]
    by_department: Dict[str, float]
    trend: List[Dict[str, Any]]
    high_risk_indicators: List[str]
    recommendations: List[str]


# ---------------------------------------------------------------------------
# Performance
# ---------------------------------------------------------------------------

class PerformanceMetricCreate(BaseModel):
    store_id: uuid.UUID
    metric_date: date
    net_sales: float = 0.0
    transaction_count: int = 0
    traffic_count: int = 0
    units_sold: int = 0
    labor_hours: float = 0.0
    labor_cost: float = 0.0
    shrinkage_amount: float = 0.0
    csat_score: Optional[float] = None
    safety_incidents: int = 0
    comp_sales_pct: Optional[float] = None


class PerformanceMetricResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    store_id: uuid.UUID
    metric_date: date
    net_sales: float
    transaction_count: int
    traffic_count: int
    units_sold: int
    labor_hours: float
    labor_cost: float
    shrinkage_amount: float
    csat_score: Optional[float]
    safety_incidents: int
    comp_sales_pct: Optional[float]


class ScorecardRequest(BaseModel):
    store_id: uuid.UUID
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    include_peer_comparison: bool = True


class ScorecardResponse(BaseModel):
    store_id: uuid.UUID
    store_name: str
    period: Dict[str, str]
    kpis: Dict[str, Any]
    composite_score: float
    peer_ranking: Optional[Dict[str, Any]] = None
    recommendations: List[str]


class BenchmarkRequest(BaseModel):
    store_id: uuid.UUID
    comparison_group: str = "district"
    date_from: Optional[date] = None
    date_to: Optional[date] = None


class BenchmarkResponse(BaseModel):
    store_id: uuid.UUID
    comparison_group: str
    metrics: Dict[str, Any]
    percentiles: Dict[str, float]
    strengths: List[str]
    improvement_areas: List[str]


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

class TaskCreate(BaseModel):
    store_id: uuid.UUID
    title: str = Field(..., max_length=300)
    description: str
    category: TaskCategory
    priority: TaskPriority = TaskPriority.MEDIUM
    assigned_to: Optional[uuid.UUID] = None
    due_date: date
    is_recurring: bool = False
    recurrence_pattern: Optional[str] = None
    requires_photo: bool = False
    compliance_required: bool = False


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[TaskPriority] = None
    status: Optional[TaskStatus] = None
    assigned_to: Optional[uuid.UUID] = None
    due_date: Optional[date] = None
    photo_url: Optional[str] = None


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    store_id: uuid.UUID
    title: str
    description: str
    category: TaskCategory
    priority: TaskPriority
    status: TaskStatus
    assigned_to: Optional[uuid.UUID]
    due_date: date
    completed_at: Optional[datetime]
    is_recurring: bool
    requires_photo: bool
    urgency_score: float
    impact_score: float
    compliance_required: bool
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Traffic
# ---------------------------------------------------------------------------

class TrafficRecordCreate(BaseModel):
    store_id: uuid.UUID
    record_date: date
    hour: int = Field(..., ge=0, le=23)
    customer_count: int = Field(..., ge=0)
    transaction_count: int = Field(0, ge=0)
    zone: Optional[str] = None
    weather_condition: Optional[str] = None
    temperature_f: Optional[float] = None


class TrafficRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    store_id: uuid.UUID
    record_date: date
    hour: int
    customer_count: int
    transaction_count: int
    zone: Optional[str]
    weather_condition: Optional[str]
    temperature_f: Optional[float]


class TrafficForecastRequest(BaseModel):
    store_id: uuid.UUID
    forecast_date: date
    include_staffing_overlay: bool = True


class TrafficForecastResponse(BaseModel):
    store_id: uuid.UUID
    forecast_date: date
    hourly_forecast: List[Dict[str, Any]]
    peak_hours: List[int]
    recommended_staffing: Dict[int, int]
    total_predicted_traffic: int


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class AgentRequest(BaseModel):
    message: str
    store_id: Optional[uuid.UUID] = None
    conversation_id: Optional[str] = None


class AgentResponse(BaseModel):
    reply: str
    tool_calls: List[Dict[str, Any]] = []
    conversation_id: str


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    store_id: Optional[uuid.UUID]
    user_id: Optional[uuid.UUID]
    action: AuditAction
    entity_type: str
    entity_id: Optional[str]
    detail: str
    ip_address: Optional[str]
    created_at: datetime


class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    page_size: int
    pages: int
