"""SQLAlchemy async ORM models for Well Planning Agent."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

import enum


class WellType(str, enum.Enum):
    VERTICAL = "vertical"
    DEVIATED_S = "deviated_s"
    DEVIATED_J = "deviated_j"
    HORIZONTAL = "horizontal"
    EXTENDED_REACH = "extended_reach"
    MULTILATERAL = "multilateral"


class WellStatus(str, enum.Enum):
    PLANNING = "planning"
    APPROVED = "approved"
    DRILLING = "drilling"
    COMPLETING = "completing"
    PRODUCING = "producing"
    SUSPENDED = "suspended"
    PLUGGED = "plugged"


class CasingType(str, enum.Enum):
    CONDUCTOR = "conductor"
    SURFACE = "surface"
    INTERMEDIATE = "intermediate"
    PRODUCTION = "production"
    LINER = "liner"


class MudType(str, enum.Enum):
    WBM = "wbm"
    OBM = "obm"
    SBM = "sbm"


class RiskCategory(str, enum.Enum):
    LOST_CIRCULATION = "lost_circulation"
    STUCK_PIPE = "stuck_pipe"
    KICK = "kick"
    WELLBORE_INSTABILITY = "wellbore_instability"
    EQUIPMENT_FAILURE = "equipment_failure"
    H2S_EXPOSURE = "h2s_exposure"
    SHALLOW_WATER_FLOW = "shallow_water_flow"
    ENVIRONMENTAL = "environmental"


class PermitStatus(str, enum.Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    DENIED = "denied"
    EXPIRED = "expired"


class UserRole(str, enum.Enum):
    DRILLING_ENGINEER = "drilling_engineer"
    GEOLOGIST = "geologist"
    RESERVOIR_ENGINEER = "reservoir_engineer"
    HSE_MANAGER = "hse_manager"
    ADMIN = "admin"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(SAEnum(UserRole), nullable=False, default=UserRole.DRILLING_ENGINEER)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    wells: Mapped[list["Well"]] = relationship(back_populates="created_by_user", lazy="selectin")
    audit_entries: Mapped[list["AuditLog"]] = relationship(back_populates="user", lazy="selectin")


class Well(Base):
    __tablename__ = "wells"
    __table_args__ = (
        Index("ix_wells_field_name", "field_name"),
        Index("ix_wells_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    api_number: Mapped[Optional[str]] = mapped_column(String(20), unique=True, nullable=True)
    field_name: Mapped[str] = mapped_column(String(255), nullable=False)
    basin: Mapped[Optional[str]] = mapped_column(String(255))
    county: Mapped[Optional[str]] = mapped_column(String(255))
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    country: Mapped[str] = mapped_column(String(100), default="USA")

    well_type: Mapped[WellType] = mapped_column(SAEnum(WellType), nullable=False)
    status: Mapped[WellStatus] = mapped_column(SAEnum(WellStatus), default=WellStatus.PLANNING)

    surface_latitude: Mapped[float] = mapped_column(Float, nullable=False)
    surface_longitude: Mapped[float] = mapped_column(Float, nullable=False)
    target_latitude: Mapped[Optional[float]] = mapped_column(Float)
    target_longitude: Mapped[Optional[float]] = mapped_column(Float)

    ground_elevation_ft: Mapped[float] = mapped_column(Float, default=0.0)
    kelly_bushing_ft: Mapped[float] = mapped_column(Float, default=0.0)
    water_depth_ft: Mapped[Optional[float]] = mapped_column(Float)
    total_depth_md_ft: Mapped[float] = mapped_column(Float, nullable=False)
    total_depth_tvd_ft: Mapped[float] = mapped_column(Float, nullable=False)

    spud_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    target_completion_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    operator: Mapped[str] = mapped_column(String(255), nullable=False)
    rig_name: Mapped[Optional[str]] = mapped_column(String(255))
    objective: Mapped[Optional[str]] = mapped_column(Text)

    metadata_json: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    created_by_user: Mapped["User"] = relationship(back_populates="wells", lazy="selectin")
    trajectories: Mapped[list["Trajectory"]] = relationship(back_populates="well", lazy="selectin", cascade="all, delete-orphan")
    casing_designs: Mapped[list["CasingDesign"]] = relationship(back_populates="well", lazy="selectin", cascade="all, delete-orphan")
    mud_programs: Mapped[list["MudProgram"]] = relationship(back_populates="well", lazy="selectin", cascade="all, delete-orphan")
    cost_estimates: Mapped[list["CostEstimate"]] = relationship(back_populates="well", lazy="selectin", cascade="all, delete-orphan")
    risk_assessments: Mapped[list["RiskAssessment"]] = relationship(back_populates="well", lazy="selectin", cascade="all, delete-orphan")
    permits: Mapped[list["Permit"]] = relationship(back_populates="well", lazy="selectin", cascade="all, delete-orphan")
    formation_tops: Mapped[list["FormationTop"]] = relationship(back_populates="well", lazy="selectin", cascade="all, delete-orphan")


class Trajectory(Base):
    __tablename__ = "trajectories"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    well_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("wells.id", ondelete="CASCADE"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    kickoff_depth_ft: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    build_rate_deg_per_100ft: Mapped[float] = mapped_column(Float, default=2.0)
    turn_rate_deg_per_100ft: Mapped[float] = mapped_column(Float, default=0.0)
    drop_rate_deg_per_100ft: Mapped[float] = mapped_column(Float, default=0.0)
    target_inclination_deg: Mapped[float] = mapped_column(Float, default=0.0)
    target_azimuth_deg: Mapped[float] = mapped_column(Float, default=0.0)
    max_dogleg_severity: Mapped[float] = mapped_column(Float, default=5.0)

    survey_points: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    torque_drag_results: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    anti_collision_results: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    well: Mapped["Well"] = relationship(back_populates="trajectories", lazy="selectin")


class CasingDesign(Base):
    __tablename__ = "casing_designs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    well_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("wells.id", ondelete="CASCADE"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    casing_type: Mapped[CasingType] = mapped_column(SAEnum(CasingType), nullable=False)
    outer_diameter_in: Mapped[float] = mapped_column(Float, nullable=False)
    weight_lb_per_ft: Mapped[float] = mapped_column(Float, nullable=False)
    grade: Mapped[str] = mapped_column(String(20), nullable=False)
    connection_type: Mapped[str] = mapped_column(String(100), default="BTC")

    setting_depth_md_ft: Mapped[float] = mapped_column(Float, nullable=False)
    setting_depth_tvd_ft: Mapped[float] = mapped_column(Float, nullable=False)
    top_depth_md_ft: Mapped[float] = mapped_column(Float, default=0.0)

    burst_rating_psi: Mapped[float] = mapped_column(Float, nullable=False)
    collapse_rating_psi: Mapped[float] = mapped_column(Float, nullable=False)
    tensile_rating_lbs: Mapped[float] = mapped_column(Float, nullable=False)

    burst_safety_factor: Mapped[float] = mapped_column(Float, default=1.10)
    collapse_safety_factor: Mapped[float] = mapped_column(Float, default=1.00)
    tension_safety_factor: Mapped[float] = mapped_column(Float, default=1.60)

    cement_top_md_ft: Mapped[Optional[float]] = mapped_column(Float)
    cement_slurry_density_ppg: Mapped[Optional[float]] = mapped_column(Float)
    cement_volume_bbl: Mapped[Optional[float]] = mapped_column(Float)

    design_details: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    well: Mapped["Well"] = relationship(back_populates="casing_designs", lazy="selectin")


class MudProgram(Base):
    __tablename__ = "mud_programs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    well_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("wells.id", ondelete="CASCADE"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    hole_section: Mapped[str] = mapped_column(String(100), nullable=False)
    depth_from_ft: Mapped[float] = mapped_column(Float, nullable=False)
    depth_to_ft: Mapped[float] = mapped_column(Float, nullable=False)

    mud_type: Mapped[MudType] = mapped_column(SAEnum(MudType), nullable=False)
    mud_weight_ppg: Mapped[float] = mapped_column(Float, nullable=False)
    funnel_viscosity_sec: Mapped[float] = mapped_column(Float, default=45.0)
    plastic_viscosity_cp: Mapped[float] = mapped_column(Float, default=15.0)
    yield_point_lb_per_100sqft: Mapped[float] = mapped_column(Float, default=10.0)
    gel_strength_10s: Mapped[float] = mapped_column(Float, default=5.0)
    gel_strength_10m: Mapped[float] = mapped_column(Float, default=12.0)
    filtrate_loss_ml: Mapped[float] = mapped_column(Float, default=5.0)
    ph: Mapped[float] = mapped_column(Float, default=9.5)
    chlorides_ppm: Mapped[float] = mapped_column(Float, default=500.0)

    ecd_ppg: Mapped[Optional[float]] = mapped_column(Float)
    pore_pressure_ppg: Mapped[Optional[float]] = mapped_column(Float)
    frac_gradient_ppg: Mapped[Optional[float]] = mapped_column(Float)

    additives: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    properties: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    well: Mapped["Well"] = relationship(back_populates="mud_programs", lazy="selectin")


class CostEstimate(Base):
    __tablename__ = "cost_estimates"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    well_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("wells.id", ondelete="CASCADE"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    afe_number: Mapped[Optional[str]] = mapped_column(String(50), unique=True)

    drilling_days: Mapped[float] = mapped_column(Float, nullable=False)
    rig_day_rate_usd: Mapped[float] = mapped_column(Float, nullable=False)
    rig_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)

    directional_services_usd: Mapped[float] = mapped_column(Float, default=0.0)
    mud_chemicals_usd: Mapped[float] = mapped_column(Float, default=0.0)
    bits_usd: Mapped[float] = mapped_column(Float, default=0.0)
    logging_usd: Mapped[float] = mapped_column(Float, default=0.0)
    cementing_usd: Mapped[float] = mapped_column(Float, default=0.0)
    casing_tubing_usd: Mapped[float] = mapped_column(Float, default=0.0)
    completion_usd: Mapped[float] = mapped_column(Float, default=0.0)
    stimulation_usd: Mapped[float] = mapped_column(Float, default=0.0)
    facilities_usd: Mapped[float] = mapped_column(Float, default=0.0)
    overhead_usd: Mapped[float] = mapped_column(Float, default=0.0)
    contingency_percent: Mapped[float] = mapped_column(Float, default=15.0)
    contingency_usd: Mapped[float] = mapped_column(Float, default=0.0)

    total_estimate_usd: Mapped[float] = mapped_column(Float, nullable=False)
    actual_cost_usd: Mapped[Optional[float]] = mapped_column(Float)
    cost_per_foot_usd: Mapped[Optional[float]] = mapped_column(Float)

    time_depth_curve: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    cost_breakdown: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    well: Mapped["Well"] = relationship(back_populates="cost_estimates", lazy="selectin")


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    well_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("wells.id", ondelete="CASCADE"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    category: Mapped[RiskCategory] = mapped_column(SAEnum(RiskCategory), nullable=False)
    depth_from_ft: Mapped[Optional[float]] = mapped_column(Float)
    depth_to_ft: Mapped[Optional[float]] = mapped_column(Float)

    probability: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-5
    consequence: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-5
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False)  # probability x consequence

    description: Mapped[str] = mapped_column(Text, nullable=False)
    mitigation: Mapped[str] = mapped_column(Text, nullable=False)
    contingency_plan: Mapped[Optional[str]] = mapped_column(Text)
    responsible_party: Mapped[Optional[str]] = mapped_column(String(255))

    risk_details: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    well: Mapped["Well"] = relationship(back_populates="risk_assessments", lazy="selectin")


class Permit(Base):
    __tablename__ = "permits"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    well_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("wells.id", ondelete="CASCADE"), nullable=False)

    permit_type: Mapped[str] = mapped_column(String(100), nullable=False)
    regulatory_body: Mapped[str] = mapped_column(String(255), nullable=False)
    permit_number: Mapped[Optional[str]] = mapped_column(String(100))
    status: Mapped[PermitStatus] = mapped_column(SAEnum(PermitStatus), default=PermitStatus.DRAFT)

    submitted_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    approved_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    expiry_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    requirements: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    documents: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    notes: Mapped[Optional[str]] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    well: Mapped["Well"] = relationship(back_populates="permits", lazy="selectin")


class FormationTop(Base):
    __tablename__ = "formation_tops"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    well_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("wells.id", ondelete="CASCADE"), nullable=False)

    formation_name: Mapped[str] = mapped_column(String(255), nullable=False)
    top_depth_md_ft: Mapped[float] = mapped_column(Float, nullable=False)
    top_depth_tvd_ft: Mapped[float] = mapped_column(Float, nullable=False)
    base_depth_md_ft: Mapped[Optional[float]] = mapped_column(Float)
    base_depth_tvd_ft: Mapped[Optional[float]] = mapped_column(Float)

    lithology: Mapped[Optional[str]] = mapped_column(String(100))
    pore_pressure_ppg: Mapped[Optional[float]] = mapped_column(Float)
    fracture_gradient_ppg: Mapped[Optional[float]] = mapped_column(Float)
    overburden_gradient_ppg: Mapped[Optional[float]] = mapped_column(Float)
    poisson_ratio: Mapped[Optional[float]] = mapped_column(Float)

    properties: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    well: Mapped["Well"] = relationship(back_populates="formation_tops", lazy="selectin")


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (
        Index("ix_audit_log_entity", "entity_type", "entity_id"),
        Index("ix_audit_log_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    changes: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))
    user_agent: Mapped[Optional[str]] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="audit_entries", lazy="selectin")
