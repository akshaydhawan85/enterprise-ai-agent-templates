"""Pydantic schemas for request/response validation."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models import (
    CasingType,
    MudType,
    PermitStatus,
    RiskCategory,
    UserRole,
    WellStatus,
    WellType,
)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: "UserResponse"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    role: UserRole = UserRole.DRILLING_ENGINEER


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Wells
# ---------------------------------------------------------------------------

class WellCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    api_number: Optional[str] = None
    field_name: str = Field(min_length=1, max_length=255)
    basin: Optional[str] = None
    county: Optional[str] = None
    state: str = Field(min_length=1, max_length=100)
    country: str = "USA"
    well_type: WellType
    surface_latitude: float = Field(ge=-90, le=90)
    surface_longitude: float = Field(ge=-180, le=180)
    target_latitude: Optional[float] = None
    target_longitude: Optional[float] = None
    ground_elevation_ft: float = 0.0
    kelly_bushing_ft: float = 0.0
    water_depth_ft: Optional[float] = None
    total_depth_md_ft: float = Field(gt=0)
    total_depth_tvd_ft: float = Field(gt=0)
    spud_date: Optional[datetime] = None
    target_completion_date: Optional[datetime] = None
    operator: str = Field(min_length=1, max_length=255)
    rig_name: Optional[str] = None
    objective: Optional[str] = None


class WellUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[WellStatus] = None
    rig_name: Optional[str] = None
    spud_date: Optional[datetime] = None
    target_completion_date: Optional[datetime] = None
    objective: Optional[str] = None
    total_depth_md_ft: Optional[float] = None
    total_depth_tvd_ft: Optional[float] = None


class WellResponse(BaseModel):
    id: uuid.UUID
    name: str
    api_number: Optional[str]
    field_name: str
    basin: Optional[str]
    county: Optional[str]
    state: str
    country: str
    well_type: WellType
    status: WellStatus
    surface_latitude: float
    surface_longitude: float
    target_latitude: Optional[float]
    target_longitude: Optional[float]
    ground_elevation_ft: float
    kelly_bushing_ft: float
    water_depth_ft: Optional[float]
    total_depth_md_ft: float
    total_depth_tvd_ft: float
    spud_date: Optional[datetime]
    target_completion_date: Optional[datetime]
    operator: str
    rig_name: Optional[str]
    objective: Optional[str]
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class WellListResponse(BaseModel):
    wells: list[WellResponse]
    total: int
    page: int
    page_size: int


# ---------------------------------------------------------------------------
# Trajectory
# ---------------------------------------------------------------------------

class SurveyPoint(BaseModel):
    md_ft: float
    inclination_deg: float
    azimuth_deg: float
    tvd_ft: Optional[float] = None
    northing_ft: Optional[float] = None
    easting_ft: Optional[float] = None
    vertical_section_ft: Optional[float] = None
    dogleg_severity: Optional[float] = None


class TrajectoryCreate(BaseModel):
    kickoff_depth_ft: float = Field(ge=0)
    build_rate_deg_per_100ft: float = Field(ge=0, le=15)
    turn_rate_deg_per_100ft: float = Field(ge=0, le=10)
    drop_rate_deg_per_100ft: float = Field(ge=0, le=10)
    target_inclination_deg: float = Field(ge=0, le=180)
    target_azimuth_deg: float = Field(ge=0, le=360)
    max_dogleg_severity: float = Field(ge=0, le=30, default=5.0)


class TrajectoryResponse(BaseModel):
    id: uuid.UUID
    well_id: uuid.UUID
    version: int
    is_active: bool
    kickoff_depth_ft: float
    build_rate_deg_per_100ft: float
    turn_rate_deg_per_100ft: float
    drop_rate_deg_per_100ft: float
    target_inclination_deg: float
    target_azimuth_deg: float
    max_dogleg_severity: float
    survey_points: list[dict[str, Any]]
    torque_drag_results: dict[str, Any]
    anti_collision_results: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Casing
# ---------------------------------------------------------------------------

class CasingDesignCreate(BaseModel):
    casing_type: CasingType
    outer_diameter_in: float = Field(gt=0)
    weight_lb_per_ft: float = Field(gt=0)
    grade: str
    connection_type: str = "BTC"
    setting_depth_md_ft: float = Field(gt=0)
    setting_depth_tvd_ft: float = Field(gt=0)
    top_depth_md_ft: float = 0.0
    cement_top_md_ft: Optional[float] = None
    cement_slurry_density_ppg: Optional[float] = None

    @field_validator("grade")
    @classmethod
    def validate_grade(cls, v: str) -> str:
        valid_grades = {"H-40", "J-55", "K-55", "N-80", "L-80", "C-90", "C-95", "T-95", "P-110", "Q-125", "V-150"}
        if v not in valid_grades:
            raise ValueError(f"Grade must be one of {valid_grades}")
        return v


class CasingDesignResponse(BaseModel):
    id: uuid.UUID
    well_id: uuid.UUID
    version: int
    is_active: bool
    casing_type: CasingType
    outer_diameter_in: float
    weight_lb_per_ft: float
    grade: str
    connection_type: str
    setting_depth_md_ft: float
    setting_depth_tvd_ft: float
    top_depth_md_ft: float
    burst_rating_psi: float
    collapse_rating_psi: float
    tensile_rating_lbs: float
    burst_safety_factor: float
    collapse_safety_factor: float
    tension_safety_factor: float
    cement_top_md_ft: Optional[float]
    cement_slurry_density_ppg: Optional[float]
    cement_volume_bbl: Optional[float]
    design_details: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Mud Program
# ---------------------------------------------------------------------------

class MudProgramCreate(BaseModel):
    hole_section: str
    depth_from_ft: float = Field(ge=0)
    depth_to_ft: float = Field(gt=0)
    mud_type: MudType
    mud_weight_ppg: float = Field(gt=0, le=22)
    funnel_viscosity_sec: float = 45.0
    plastic_viscosity_cp: float = 15.0
    yield_point_lb_per_100sqft: float = 10.0
    ph: float = Field(ge=6, le=13, default=9.5)
    pore_pressure_ppg: Optional[float] = None
    frac_gradient_ppg: Optional[float] = None


class MudProgramResponse(BaseModel):
    id: uuid.UUID
    well_id: uuid.UUID
    version: int
    is_active: bool
    hole_section: str
    depth_from_ft: float
    depth_to_ft: float
    mud_type: MudType
    mud_weight_ppg: float
    funnel_viscosity_sec: float
    plastic_viscosity_cp: float
    yield_point_lb_per_100sqft: float
    gel_strength_10s: float
    gel_strength_10m: float
    filtrate_loss_ml: float
    ph: float
    chlorides_ppm: float
    ecd_ppg: Optional[float]
    pore_pressure_ppg: Optional[float]
    frac_gradient_ppg: Optional[float]
    additives: dict[str, Any]
    properties: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Cost Estimates
# ---------------------------------------------------------------------------

class CostEstimateCreate(BaseModel):
    drilling_days: float = Field(gt=0)
    rig_day_rate_usd: float = Field(gt=0)
    directional_services_usd: float = 0.0
    mud_chemicals_usd: float = 0.0
    bits_usd: float = 0.0
    logging_usd: float = 0.0
    cementing_usd: float = 0.0
    casing_tubing_usd: float = 0.0
    completion_usd: float = 0.0
    stimulation_usd: float = 0.0
    facilities_usd: float = 0.0
    overhead_usd: float = 0.0
    contingency_percent: float = Field(ge=0, le=50, default=15.0)


class CostEstimateResponse(BaseModel):
    id: uuid.UUID
    well_id: uuid.UUID
    version: int
    is_active: bool
    afe_number: Optional[str]
    drilling_days: float
    rig_day_rate_usd: float
    rig_cost_usd: float
    directional_services_usd: float
    mud_chemicals_usd: float
    bits_usd: float
    logging_usd: float
    cementing_usd: float
    casing_tubing_usd: float
    completion_usd: float
    stimulation_usd: float
    facilities_usd: float
    overhead_usd: float
    contingency_percent: float
    contingency_usd: float
    total_estimate_usd: float
    actual_cost_usd: Optional[float]
    cost_per_foot_usd: Optional[float]
    time_depth_curve: list[dict[str, Any]]
    cost_breakdown: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Risk Assessment
# ---------------------------------------------------------------------------

class RiskAssessmentCreate(BaseModel):
    category: RiskCategory
    depth_from_ft: Optional[float] = None
    depth_to_ft: Optional[float] = None
    probability: int = Field(ge=1, le=5)
    consequence: int = Field(ge=1, le=5)
    description: str = Field(min_length=1)
    mitigation: str = Field(min_length=1)
    contingency_plan: Optional[str] = None
    responsible_party: Optional[str] = None


class RiskAssessmentResponse(BaseModel):
    id: uuid.UUID
    well_id: uuid.UUID
    version: int
    is_active: bool
    category: RiskCategory
    depth_from_ft: Optional[float]
    depth_to_ft: Optional[float]
    probability: int
    consequence: int
    risk_score: int
    description: str
    mitigation: str
    contingency_plan: Optional[str]
    responsible_party: Optional[str]
    risk_details: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Permits
# ---------------------------------------------------------------------------

class PermitCreate(BaseModel):
    permit_type: str
    regulatory_body: str
    notes: Optional[str] = None


class PermitResponse(BaseModel):
    id: uuid.UUID
    well_id: uuid.UUID
    permit_type: str
    regulatory_body: str
    permit_number: Optional[str]
    status: PermitStatus
    submitted_date: Optional[datetime]
    approved_date: Optional[datetime]
    expiry_date: Optional[datetime]
    requirements: dict[str, Any]
    documents: dict[str, Any]
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Formation
# ---------------------------------------------------------------------------

class FormationTopCreate(BaseModel):
    formation_name: str
    top_depth_md_ft: float = Field(gt=0)
    top_depth_tvd_ft: float = Field(gt=0)
    base_depth_md_ft: Optional[float] = None
    base_depth_tvd_ft: Optional[float] = None
    lithology: Optional[str] = None
    pore_pressure_ppg: Optional[float] = None
    fracture_gradient_ppg: Optional[float] = None
    overburden_gradient_ppg: Optional[float] = None
    poisson_ratio: Optional[float] = None


class FormationTopResponse(BaseModel):
    id: uuid.UUID
    well_id: uuid.UUID
    formation_name: str
    top_depth_md_ft: float
    top_depth_tvd_ft: float
    base_depth_md_ft: Optional[float]
    base_depth_tvd_ft: Optional[float]
    lithology: Optional[str]
    pore_pressure_ppg: Optional[float]
    fracture_gradient_ppg: Optional[float]
    overburden_gradient_ppg: Optional[float]
    poisson_ratio: Optional[float]
    properties: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditLogResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    action: str
    changes: dict[str, Any]
    ip_address: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditLogListResponse(BaseModel):
    entries: list[AuditLogResponse]
    total: int
    page: int
    page_size: int


# ---------------------------------------------------------------------------
# Agent Chat
# ---------------------------------------------------------------------------

class AgentChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    well_id: Optional[uuid.UUID] = None
    context: Optional[dict[str, Any]] = None


class AgentChatResponse(BaseModel):
    response: str
    tool_calls: list[dict[str, Any]] = []
    well_id: Optional[uuid.UUID] = None
    recommendations: list[str] = []
