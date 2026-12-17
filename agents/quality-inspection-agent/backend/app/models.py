"""SQLAlchemy async ORM models for quality inspection domain."""

from __future__ import annotations

import enum
from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    JSON,
)
from sqlalchemy.orm import DeclarativeBase, relationship


def _uuid() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    pass


# ---------- Enumerations ----------

class InspectionType(str, enum.Enum):
    INCOMING = "incoming"
    IN_PROCESS = "in_process"
    FINAL = "final"
    FIRST_ARTICLE = "first_article"
    PERIODIC = "periodic"


class InspectionResult(str, enum.Enum):
    PASS = "pass"
    FAIL = "fail"
    CONDITIONAL = "conditional"
    PENDING = "pending"


class DefectSeverity(str, enum.Enum):
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    OBSERVATION = "observation"


class DefectCategory(str, enum.Enum):
    DIMENSIONAL = "dimensional"
    SURFACE = "surface"
    STRUCTURAL = "structural"
    SOLDER = "solder"
    COMPONENT = "component"
    PCB = "pcb"
    PARTICULATE = "particulate"
    COLOR = "color"
    WEIGHT = "weight"
    DISSOLUTION = "dissolution"
    POTENCY = "potency"
    PAINT = "paint"
    WELD = "weld"
    FIT_FINISH = "fit_finish"
    OTHER = "other"


class ChartType(str, enum.Enum):
    XBAR_R = "xbar_r"
    XBAR_S = "xbar_s"
    I_MR = "i_mr"
    P_CHART = "p_chart"
    NP_CHART = "np_chart"
    C_CHART = "c_chart"
    U_CHART = "u_chart"


class CAPAStatus(str, enum.Enum):
    OPEN = "open"
    D1_TEAM = "d1_team"
    D2_PROBLEM = "d2_problem"
    D3_CONTAINMENT = "d3_containment"
    D4_ROOT_CAUSE = "d4_root_cause"
    D5_CORRECTIVE = "d5_corrective"
    D6_IMPLEMENT = "d6_implement"
    D7_PREVENT = "d7_prevent"
    D8_CLOSE = "d8_close"
    CLOSED = "closed"
    VERIFIED = "verified"


class CAPAPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class SupplierClassification(str, enum.Enum):
    PREFERRED = "preferred"
    APPROVED = "approved"
    CONDITIONAL = "conditional"
    DISQUALIFIED = "disqualified"


class InspectionLevel(str, enum.Enum):
    NORMAL = "normal"
    TIGHTENED = "tightened"
    REDUCED = "reduced"


class UserRole(str, enum.Enum):
    QUALITY_MANAGER = "quality_manager"
    INSPECTOR = "inspector"
    ENGINEER = "engineer"
    SUPPLIER_QUALITY = "supplier_quality"
    ADMIN = "admin"


# ---------- Models ----------

class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=_uuid)
    username = Column(String(100), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), nullable=False, default=UserRole.INSPECTOR)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    inspections = relationship("Inspection", back_populates="inspector")


class Inspection(Base):
    __tablename__ = "inspections"

    id = Column(String, primary_key=True, default=_uuid)
    inspection_number = Column(String(50), unique=True, nullable=False, index=True)
    inspection_type = Column(Enum(InspectionType), nullable=False)
    result = Column(Enum(InspectionResult), default=InspectionResult.PENDING)
    part_number = Column(String(100), nullable=False, index=True)
    part_name = Column(String(255), nullable=False)
    lot_number = Column(String(100), nullable=True)
    lot_size = Column(Integer, nullable=True)
    sample_size = Column(Integer, nullable=True)
    work_order = Column(String(100), nullable=True)
    supplier_id = Column(String, ForeignKey("suppliers.id"), nullable=True)
    inspector_id = Column(String, ForeignKey("users.id"), nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    inspector = relationship("User", back_populates="inspections")
    supplier = relationship("Supplier", back_populates="inspections")
    defects = relationship("Defect", back_populates="inspection", cascade="all, delete-orphan")
    measurements = relationship("Measurement", back_populates="inspection", cascade="all, delete-orphan")


class Defect(Base):
    __tablename__ = "defects"

    id = Column(String, primary_key=True, default=_uuid)
    inspection_id = Column(String, ForeignKey("inspections.id"), nullable=False)
    defect_code = Column(String(50), nullable=False, index=True)
    category = Column(Enum(DefectCategory), nullable=False)
    severity = Column(Enum(DefectSeverity), nullable=False)
    description = Column(Text, nullable=False)
    location = Column(String(255), nullable=True)
    root_cause_category = Column(String(100), nullable=True)
    quantity = Column(Integer, default=1)
    photo_urls = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    inspection = relationship("Inspection", back_populates="defects")
    capa = relationship("CAPA", back_populates="defect", uselist=False)


class Measurement(Base):
    __tablename__ = "measurements"

    id = Column(String, primary_key=True, default=_uuid)
    inspection_id = Column(String, ForeignKey("inspections.id"), nullable=False)
    characteristic = Column(String(255), nullable=False)
    nominal = Column(Float, nullable=False)
    usl = Column(Float, nullable=False)
    lsl = Column(Float, nullable=False)
    actual = Column(Float, nullable=False)
    unit = Column(String(50), default="mm")
    in_spec = Column(Boolean, nullable=False)
    subgroup_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    inspection = relationship("Inspection", back_populates="measurements")


class SPCDataPoint(Base):
    __tablename__ = "spc_data_points"

    id = Column(String, primary_key=True, default=_uuid)
    chart_config_id = Column(String, ForeignKey("spc_chart_configs.id"), nullable=False)
    subgroup_number = Column(Integer, nullable=False)
    values = Column(JSON, nullable=False)  # list of measurement values in subgroup
    subgroup_mean = Column(Float, nullable=True)
    subgroup_range = Column(Float, nullable=True)
    subgroup_std = Column(Float, nullable=True)
    defective_count = Column(Integer, nullable=True)
    defect_count = Column(Integer, nullable=True)
    sample_size = Column(Integer, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)

    chart_config = relationship("SPCChartConfig", back_populates="data_points")


class SPCChartConfig(Base):
    __tablename__ = "spc_chart_configs"

    id = Column(String, primary_key=True, default=_uuid)
    name = Column(String(255), nullable=False)
    chart_type = Column(Enum(ChartType), nullable=False)
    part_number = Column(String(100), nullable=False, index=True)
    characteristic = Column(String(255), nullable=False)
    usl = Column(Float, nullable=True)
    lsl = Column(Float, nullable=True)
    target = Column(Float, nullable=True)
    subgroup_size = Column(Integer, default=5)
    center_line = Column(Float, nullable=True)
    ucl = Column(Float, nullable=True)
    lcl = Column(Float, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    data_points = relationship("SPCDataPoint", back_populates="chart_config", cascade="all, delete-orphan")


class CAPA(Base):
    __tablename__ = "capas"

    id = Column(String, primary_key=True, default=_uuid)
    capa_number = Column(String(50), unique=True, nullable=False, index=True)
    title = Column(String(500), nullable=False)
    defect_id = Column(String, ForeignKey("defects.id"), nullable=True)
    status = Column(Enum(CAPAStatus), default=CAPAStatus.OPEN)
    priority = Column(Enum(CAPAPriority), default=CAPAPriority.MEDIUM)
    owner_id = Column(String, ForeignKey("users.id"), nullable=False)
    supplier_id = Column(String, ForeignKey("suppliers.id"), nullable=True)

    # 8D fields
    d1_team = Column(JSON, nullable=True)
    d2_problem_description = Column(Text, nullable=True)
    d2_5w2h = Column(JSON, nullable=True)
    d3_containment_actions = Column(JSON, nullable=True)
    d4_root_cause = Column(Text, nullable=True)
    d4_five_why = Column(JSON, nullable=True)
    d4_ishikawa = Column(JSON, nullable=True)
    d5_corrective_actions = Column(JSON, nullable=True)
    d6_implementation = Column(JSON, nullable=True)
    d7_preventive_actions = Column(JSON, nullable=True)
    d8_closure_notes = Column(Text, nullable=True)

    effectiveness_verified = Column(Boolean, default=False)
    effectiveness_data = Column(JSON, nullable=True)
    due_date = Column(DateTime, nullable=True)
    closed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    defect = relationship("Defect", back_populates="capa")
    owner = relationship("User", foreign_keys=[owner_id])
    supplier = relationship("Supplier", back_populates="capas")


class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(String, primary_key=True, default=_uuid)
    supplier_code = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    contact_email = Column(String(255), nullable=True)
    contact_phone = Column(String(50), nullable=True)
    classification = Column(Enum(SupplierClassification), default=SupplierClassification.APPROVED)
    composite_score = Column(Float, default=0.0)
    quality_ppm = Column(Float, default=0.0)
    on_time_delivery = Column(Float, default=100.0)
    capa_responsiveness_days = Column(Float, default=0.0)
    audit_score = Column(Float, default=0.0)
    total_parts_delivered = Column(Integer, default=0)
    total_defects = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    last_audit_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    inspections = relationship("Inspection", back_populates="supplier")
    capas = relationship("CAPA", back_populates="supplier")
    score_history = relationship("SupplierScoreHistory", back_populates="supplier", cascade="all, delete-orphan")


class SupplierScoreHistory(Base):
    __tablename__ = "supplier_score_history"

    id = Column(String, primary_key=True, default=_uuid)
    supplier_id = Column(String, ForeignKey("suppliers.id"), nullable=False)
    period = Column(String(20), nullable=False)  # "2024-01", "2024-Q1"
    quality_ppm = Column(Float, default=0.0)
    on_time_delivery = Column(Float, default=100.0)
    capa_responsiveness_days = Column(Float, default=0.0)
    audit_score = Column(Float, default=0.0)
    composite_score = Column(Float, default=0.0)
    parts_delivered = Column(Integer, default=0)
    defects_found = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    supplier = relationship("Supplier", back_populates="score_history")


class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(String, primary_key=True, default=_uuid)
    user_id = Column(String, ForeignKey("users.id"), nullable=True)
    action = Column(String(100), nullable=False, index=True)
    entity_type = Column(String(100), nullable=False)
    entity_id = Column(String, nullable=False)
    details = Column(JSON, nullable=True)
    ip_address = Column(String(45), nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    user = relationship("User")
