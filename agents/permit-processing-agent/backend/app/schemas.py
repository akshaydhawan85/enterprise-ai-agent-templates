"""Pydantic schemas for request/response validation."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, EmailStr, Field, ConfigDict

from .models import (
    ApplicationStatus,
    AuditAction,
    BuildingSubtype,
    ConstructionType,
    EnvironmentalCategory,
    FeeStatus,
    InspectionResult,
    InspectionType,
    OccupancyGroup,
    PermitType,
    ReviewDiscipline,
    ReviewStatus,
    UserRole,
    ZoningDistrict,
)


# ── Auth ───────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str
    role: UserRole
    department: Optional[str] = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    department: Optional[str]
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# ── Applications ───────────────────────────────────────────────────────

class ApplicationCreate(BaseModel):
    permit_type: PermitType
    building_subtype: Optional[BuildingSubtype] = None
    property_address: str
    parcel_number: Optional[str] = None
    zoning_district: Optional[ZoningDistrict] = None
    lot_area_sqft: Optional[float] = None
    project_description: str
    project_valuation: float = 0.0
    building_area_sqft: Optional[float] = None
    number_of_stories: Optional[int] = None
    occupancy_group: Optional[OccupancyGroup] = None
    construction_type: Optional[ConstructionType] = None
    number_of_units: Optional[int] = None
    proposed_use: Optional[str] = None
    building_height_ft: Optional[float] = None
    front_setback_ft: Optional[float] = None
    side_setback_ft: Optional[float] = None
    rear_setback_ft: Optional[float] = None
    lot_coverage_pct: Optional[float] = None
    far: Optional[float] = None
    parking_spaces: Optional[int] = None
    submitted_documents: Optional[dict] = None


class ApplicationUpdate(BaseModel):
    status: Optional[ApplicationStatus] = None
    project_description: Optional[str] = None
    project_valuation: Optional[float] = None
    building_area_sqft: Optional[float] = None
    number_of_stories: Optional[int] = None
    submitted_documents: Optional[dict] = None
    building_height_ft: Optional[float] = None
    front_setback_ft: Optional[float] = None
    side_setback_ft: Optional[float] = None
    rear_setback_ft: Optional[float] = None
    lot_coverage_pct: Optional[float] = None
    far: Optional[float] = None
    parking_spaces: Optional[int] = None


class ApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    application_number: str
    permit_type: PermitType
    building_subtype: Optional[BuildingSubtype]
    status: ApplicationStatus
    is_otc: bool
    applicant_id: uuid.UUID
    property_address: str
    parcel_number: Optional[str]
    zoning_district: Optional[ZoningDistrict]
    lot_area_sqft: Optional[float]
    project_description: str
    project_valuation: float
    building_area_sqft: Optional[float]
    number_of_stories: Optional[int]
    occupancy_group: Optional[OccupancyGroup]
    construction_type: Optional[ConstructionType]
    number_of_units: Optional[int]
    proposed_use: Optional[str]
    building_height_ft: Optional[float]
    front_setback_ft: Optional[float]
    side_setback_ft: Optional[float]
    rear_setback_ft: Optional[float]
    lot_coverage_pct: Optional[float]
    far: Optional[float]
    parking_spaces: Optional[int]
    submitted_documents: Optional[dict]
    missing_documents: Optional[list]
    ai_analysis: Optional[dict]
    completeness_score: Optional[float]
    complexity_score: Optional[float]
    estimated_review_days: Optional[int]
    submitted_at: Optional[datetime]
    approved_at: Optional[datetime]
    issued_at: Optional[datetime]
    expires_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class ApplicationListResponse(BaseModel):
    items: list[ApplicationResponse]
    total: int
    page: int
    page_size: int


# ── Reviews ────────────────────────────────────────────────────────────

class ReviewCreate(BaseModel):
    application_id: uuid.UUID
    discipline: ReviewDiscipline
    reviewer_id: Optional[uuid.UUID] = None


class ReviewUpdate(BaseModel):
    status: Optional[ReviewStatus] = None
    comments: Optional[str] = None
    correction_items: Optional[list] = None
    code_references: Optional[list] = None


class ReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    application_id: uuid.UUID
    discipline: ReviewDiscipline
    reviewer_id: Optional[uuid.UUID]
    status: ReviewStatus
    cycle_number: int
    comments: Optional[str]
    correction_items: Optional[list]
    code_references: Optional[list]
    ai_analysis: Optional[dict]
    assigned_at: Optional[datetime]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime


# ── Inspections ────────────────────────────────────────────────────────

class InspectionCreate(BaseModel):
    application_id: uuid.UUID
    inspection_type: InspectionType
    inspector_id: Optional[uuid.UUID] = None
    scheduled_date: Optional[date] = None
    scheduled_time_slot: Optional[str] = None


class InspectionUpdate(BaseModel):
    result: Optional[InspectionResult] = None
    notes: Optional[str] = None
    correction_items: Optional[list] = None
    scheduled_date: Optional[date] = None
    scheduled_time_slot: Optional[str] = None


class InspectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    application_id: uuid.UUID
    inspection_type: InspectionType
    inspector_id: Optional[uuid.UUID]
    scheduled_date: Optional[date]
    scheduled_time_slot: Optional[str]
    result: Optional[InspectionResult]
    is_reinspection: bool
    attempt_number: int
    notes: Optional[str]
    correction_items: Optional[list]
    completed_at: Optional[datetime]
    created_at: datetime


# ── Fees ───────────────────────────────────────────────────────────────

class FeeEstimateRequest(BaseModel):
    permit_type: PermitType
    building_subtype: Optional[BuildingSubtype] = None
    project_valuation: float = 0.0
    building_area_sqft: Optional[float] = None
    is_government: bool = False
    is_affordable_housing: bool = False
    is_solar: bool = False


class FeeBreakdownResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    application_id: uuid.UUID
    status: FeeStatus
    building_permit_fee: float
    plan_check_fee: float
    electrical_fee: float
    plumbing_fee: float
    mechanical_fee: float
    grading_fee: float
    technology_surcharge: float
    other_fees: float
    total_fees: float
    is_waived: bool
    waiver_reason: Optional[str]
    discount_pct: float
    paid_amount: float
    paid_at: Optional[datetime]
    refund_amount: float
    fee_details: Optional[dict]
    created_at: datetime


class FeeEstimateResponse(BaseModel):
    building_permit_fee: float
    plan_check_fee: float
    electrical_fee: float
    plumbing_fee: float
    mechanical_fee: float
    grading_fee: float
    technology_surcharge: float
    other_fees: float
    total_fees: float
    is_waived: bool
    waiver_reason: Optional[str]
    details: Optional[dict] = None


# ── Zoning ─────────────────────────────────────────────────────────────

class ZoningCheckResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    application_id: uuid.UUID
    zoning_district: ZoningDistrict
    is_compliant: bool
    use_permitted: Optional[bool]
    use_type: Optional[str]
    setback_compliant: Optional[bool]
    height_compliant: Optional[bool]
    far_compliant: Optional[bool]
    lot_coverage_compliant: Optional[bool]
    parking_compliant: Optional[bool]
    variance_required: bool
    variance_items: Optional[list]
    details: Optional[dict]
    created_at: datetime


# ── Environmental ──────────────────────────────────────────────────────

class EnvironmentalReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    application_id: uuid.UUID
    category: EnvironmentalCategory
    is_compliant: bool
    wetlands_present: bool
    endangered_species: bool
    historical_site: bool
    stormwater_required: bool
    flood_zone: Optional[str]
    findings: Optional[dict]
    mitigation_measures: Optional[list]
    required_permits: Optional[list]
    reviewed_at: Optional[datetime]
    created_at: datetime


# ── Audit ──────────────────────────────────────────────────────────────

class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    action: AuditAction
    entity_type: str
    entity_id: str
    user_id: Optional[uuid.UUID]
    user_email: Optional[str]
    details: Optional[dict]
    ip_address: Optional[str]
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogResponse]
    total: int
    page: int
    page_size: int


# ── Agent ──────────────────────────────────────────────────────────────

class AgentRequest(BaseModel):
    message: str
    application_id: Optional[uuid.UUID] = None
    context: Optional[dict] = None


class AgentResponse(BaseModel):
    response: str
    tool_calls: list[dict[str, Any]] = []
    application_id: Optional[uuid.UUID] = None
    analysis: Optional[dict] = None


# ── Timeline ───────────────────────────────────────────────────────────

class TimelineEstimate(BaseModel):
    total_business_days: int
    intake_days: int
    plan_review_days: int
    correction_days: int
    approval_days: int
    complexity_score: float
    factors: list[str]
    estimated_completion: Optional[date] = None
