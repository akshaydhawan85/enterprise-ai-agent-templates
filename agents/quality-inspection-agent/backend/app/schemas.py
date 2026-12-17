"""Pydantic schemas for request/response validation."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from .models import (
    CAPAPriority,
    CAPAStatus,
    ChartType,
    DefectCategory,
    DefectSeverity,
    InspectionLevel,
    InspectionResult,
    InspectionType,
    SupplierClassification,
    UserRole,
)


# ---------- Auth ----------

class TokenRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    email: str
    password: str = Field(min_length=8)
    full_name: str
    role: UserRole = UserRole.INSPECTOR


class UserOut(BaseModel):
    id: str
    username: str
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- Inspection ----------

class InspectionCreate(BaseModel):
    inspection_type: InspectionType
    part_number: str
    part_name: str
    lot_number: Optional[str] = None
    lot_size: Optional[int] = None
    sample_size: Optional[int] = None
    work_order: Optional[str] = None
    supplier_id: Optional[str] = None
    notes: Optional[str] = None


class InspectionUpdate(BaseModel):
    result: Optional[InspectionResult] = None
    notes: Optional[str] = None


class InspectionOut(BaseModel):
    id: str
    inspection_number: str
    inspection_type: InspectionType
    result: InspectionResult
    part_number: str
    part_name: str
    lot_number: Optional[str]
    lot_size: Optional[int]
    sample_size: Optional[int]
    work_order: Optional[str]
    supplier_id: Optional[str]
    inspector_id: str
    notes: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]

    model_config = {"from_attributes": True}


# ---------- Defect ----------

class DefectCreate(BaseModel):
    inspection_id: str
    defect_code: str
    category: DefectCategory
    severity: DefectSeverity
    description: str
    location: Optional[str] = None
    root_cause_category: Optional[str] = None
    quantity: int = 1
    photo_urls: Optional[list[str]] = None


class DefectOut(BaseModel):
    id: str
    inspection_id: str
    defect_code: str
    category: DefectCategory
    severity: DefectSeverity
    description: str
    location: Optional[str]
    root_cause_category: Optional[str]
    quantity: int
    photo_urls: Optional[list[str]]
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- Measurement ----------

class MeasurementCreate(BaseModel):
    inspection_id: str
    characteristic: str
    nominal: float
    usl: float
    lsl: float
    actual: float
    unit: str = "mm"
    subgroup_id: Optional[int] = None


class MeasurementOut(BaseModel):
    id: str
    inspection_id: str
    characteristic: str
    nominal: float
    usl: float
    lsl: float
    actual: float
    unit: str
    in_spec: bool
    subgroup_id: Optional[int]
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- SPC ----------

class SPCChartConfigCreate(BaseModel):
    name: str
    chart_type: ChartType
    part_number: str
    characteristic: str
    usl: Optional[float] = None
    lsl: Optional[float] = None
    target: Optional[float] = None
    subgroup_size: int = 5


class SPCChartConfigOut(BaseModel):
    id: str
    name: str
    chart_type: ChartType
    part_number: str
    characteristic: str
    usl: Optional[float]
    lsl: Optional[float]
    target: Optional[float]
    subgroup_size: int
    center_line: Optional[float]
    ucl: Optional[float]
    lcl: Optional[float]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class SPCDataPointCreate(BaseModel):
    chart_config_id: str
    subgroup_number: int
    values: list[float]
    defective_count: Optional[int] = None
    defect_count: Optional[int] = None
    sample_size: Optional[int] = None


class SPCDataPointOut(BaseModel):
    id: str
    chart_config_id: str
    subgroup_number: int
    values: list[float]
    subgroup_mean: Optional[float]
    subgroup_range: Optional[float]
    subgroup_std: Optional[float]
    defective_count: Optional[int]
    defect_count: Optional[int]
    sample_size: Optional[int]
    timestamp: datetime

    model_config = {"from_attributes": True}


class SPCAnalysisResult(BaseModel):
    chart_type: ChartType
    center_line: float
    ucl: float
    lcl: float
    data_points: list[dict[str, Any]]
    violations: list[dict[str, Any]]
    is_in_control: bool
    recommendations: list[str]


# ---------- Capability ----------

class CapabilityRequest(BaseModel):
    measurements: list[float]
    usl: float
    lsl: float
    target: Optional[float] = None
    subgroup_size: int = 5


class CapabilityResult(BaseModel):
    cp: float
    cpk: float
    pp: float
    ppk: float
    sigma_level: float
    dpmo: float
    mean: float
    std_dev: float
    within_std_dev: float
    overall_std_dev: float
    is_normal: bool
    normality_p_value: float
    benchmark: str
    sample_size: int


# ---------- CAPA ----------

class CAPACreate(BaseModel):
    title: str
    defect_id: Optional[str] = None
    priority: CAPAPriority = CAPAPriority.MEDIUM
    owner_id: str
    supplier_id: Optional[str] = None
    due_date: Optional[datetime] = None


class CAPAUpdate(BaseModel):
    status: Optional[CAPAStatus] = None
    priority: Optional[CAPAPriority] = None
    d1_team: Optional[list[dict[str, str]]] = None
    d2_problem_description: Optional[str] = None
    d2_5w2h: Optional[dict[str, str]] = None
    d3_containment_actions: Optional[list[dict[str, Any]]] = None
    d4_root_cause: Optional[str] = None
    d4_five_why: Optional[list[str]] = None
    d4_ishikawa: Optional[dict[str, list[str]]] = None
    d5_corrective_actions: Optional[list[dict[str, Any]]] = None
    d6_implementation: Optional[list[dict[str, Any]]] = None
    d7_preventive_actions: Optional[list[dict[str, Any]]] = None
    d8_closure_notes: Optional[str] = None
    effectiveness_verified: Optional[bool] = None
    effectiveness_data: Optional[dict[str, Any]] = None
    due_date: Optional[datetime] = None


class CAPAOut(BaseModel):
    id: str
    capa_number: str
    title: str
    defect_id: Optional[str]
    status: CAPAStatus
    priority: CAPAPriority
    owner_id: str
    supplier_id: Optional[str]
    d1_team: Optional[list[dict[str, str]]]
    d2_problem_description: Optional[str]
    d2_5w2h: Optional[dict[str, str]]
    d3_containment_actions: Optional[list[dict[str, Any]]]
    d4_root_cause: Optional[str]
    d4_five_why: Optional[list[str]]
    d4_ishikawa: Optional[dict[str, list[str]]]
    d5_corrective_actions: Optional[list[dict[str, Any]]]
    d6_implementation: Optional[list[dict[str, Any]]]
    d7_preventive_actions: Optional[list[dict[str, Any]]]
    d8_closure_notes: Optional[str]
    effectiveness_verified: bool
    effectiveness_data: Optional[dict[str, Any]]
    due_date: Optional[datetime]
    closed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------- Supplier ----------

class SupplierCreate(BaseModel):
    supplier_code: str
    name: str
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None


class SupplierUpdate(BaseModel):
    name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    classification: Optional[SupplierClassification] = None


class SupplierOut(BaseModel):
    id: str
    supplier_code: str
    name: str
    contact_email: Optional[str]
    contact_phone: Optional[str]
    classification: SupplierClassification
    composite_score: float
    quality_ppm: float
    on_time_delivery: float
    capa_responsiveness_days: float
    audit_score: float
    total_parts_delivered: int
    total_defects: int
    is_active: bool
    last_audit_date: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class SupplierScoreHistoryOut(BaseModel):
    id: str
    supplier_id: str
    period: str
    quality_ppm: float
    on_time_delivery: float
    capa_responsiveness_days: float
    audit_score: float
    composite_score: float
    parts_delivered: int
    defects_found: int
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- Sampling ----------

class SamplingRequest(BaseModel):
    lot_size: int
    aql: float = 1.0
    inspection_level: InspectionLevel = InspectionLevel.NORMAL
    general_level: int = 2  # I, II, III


class SamplingResult(BaseModel):
    lot_size: int
    aql: float
    inspection_level: str
    code_letter: str
    sample_size: int
    accept_number: int
    reject_number: int
    plan_type: str
    switching_recommendation: Optional[str]


# ---------- Pareto ----------

class ParetoRequest(BaseModel):
    defect_counts: dict[str, int]
    threshold: float = 80.0


class ParetoResult(BaseModel):
    categories: list[str]
    counts: list[int]
    cumulative_percentages: list[float]
    vital_few: list[str]
    trivial_many: list[str]
    vital_few_percentage: float


# ---------- Agent ----------

class AgentChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    context: Optional[dict[str, Any]] = None


class AgentChatResponse(BaseModel):
    response: str
    conversation_id: str
    tool_calls: list[dict[str, Any]] = []


# ---------- Audit ----------

class AuditLogOut(BaseModel):
    id: str
    user_id: Optional[str]
    action: str
    entity_type: str
    entity_id: str
    details: Optional[dict[str, Any]]
    ip_address: Optional[str]
    timestamp: datetime

    model_config = {"from_attributes": True}


# ---------- Specification Check ----------

class SpecCheckRequest(BaseModel):
    measurements: list[float]
    nominal: float
    usl: float
    lsl: float
    unit: str = "mm"


class SpecCheckResult(BaseModel):
    total_measurements: int
    in_spec_count: int
    out_of_spec_count: int
    conformance_rate: float
    measurements_detail: list[dict[str, Any]]
    worst_deviation: float
    worst_measurement: float
    mean: float
    std_dev: float
