"""SQLAlchemy async ORM models for the procurement domain."""
from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Optional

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
    func,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    """Base class for all models."""
    pass


# ── Enumerations ────────────────────────────────────────────────────────────

class VendorClassification(str, enum.Enum):
    STRATEGIC = "strategic"
    PREFERRED = "preferred"
    APPROVED = "approved"
    CONDITIONAL = "conditional"
    NOT_APPROVED = "not_approved"


class RFPStatus(str, enum.Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    RESPONSES_RECEIVED = "responses_received"
    EVALUATION = "evaluation"
    AWARDED = "awarded"
    CLOSED = "closed"


class ProposalStatus(str, enum.Enum):
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    SHORTLISTED = "shortlisted"
    AWARDED = "awarded"
    REJECTED = "rejected"


class POStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    SENT = "sent"
    ACKNOWLEDGED = "acknowledged"
    PARTIALLY_RECEIVED = "partially_received"
    RECEIVED = "received"
    INVOICED = "invoiced"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class ContractStatus(str, enum.Enum):
    DRAFT = "draft"
    UNDER_NEGOTIATION = "under_negotiation"
    PENDING_APPROVAL = "pending_approval"
    ACTIVE = "active"
    EXPIRING_SOON = "expiring_soon"
    EXPIRED = "expired"
    TERMINATED = "terminated"


class SpendCategory(str, enum.Enum):
    DIRECT_MATERIALS = "direct_materials"
    INDIRECT_MATERIALS = "indirect_materials"
    IT_HARDWARE = "it_hardware"
    IT_SOFTWARE = "it_software"
    PROFESSIONAL_SERVICES = "professional_services"
    FACILITIES = "facilities"
    LOGISTICS = "logistics"
    MRO = "mro"
    CAPEX = "capex"
    OTHER = "other"


class RiskLevel(str, enum.Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    MINIMAL = "minimal"


class UserRole(str, enum.Enum):
    CPO = "cpo"
    CATEGORY_MANAGER = "category_manager"
    BUYER = "buyer"
    REQUISITIONER = "requisitioner"
    ADMIN = "admin"


def _uuid() -> str:
    return str(uuid.uuid4())


# ── Models ──────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), nullable=False, default=UserRole.REQUISITIONER)
    department = Column(String(128))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class Vendor(Base):
    __tablename__ = "vendors"

    id = Column(String(36), primary_key=True, default=_uuid)
    name = Column(String(255), nullable=False, index=True)
    legal_entity = Column(String(255))
    tax_id = Column(String(64))
    duns_number = Column(String(20))
    country = Column(String(128))
    city = Column(String(128))
    address = Column(Text)
    primary_contact_name = Column(String(255))
    primary_contact_email = Column(String(255))
    primary_contact_phone = Column(String(64))
    website = Column(String(255))
    industry = Column(String(128))
    annual_revenue = Column(Float)
    employee_count = Column(Integer)
    year_established = Column(Integer)

    # Quality metrics
    quality_score = Column(Float, default=0.0)
    defect_rate_ppm = Column(Float, default=0.0)
    returns_rate = Column(Float, default=0.0)
    iso_9001_certified = Column(Boolean, default=False)
    iso_14001_certified = Column(Boolean, default=False)
    as9100_certified = Column(Boolean, default=False)
    iatf_16949_certified = Column(Boolean, default=False)

    # Delivery metrics
    on_time_delivery_rate = Column(Float, default=0.0)
    avg_lead_time_days = Column(Float, default=0.0)
    lead_time_variance = Column(Float, default=0.0)

    # Financial health
    dnd_rating = Column(String(16))
    altman_z_score = Column(Float)
    current_ratio = Column(Float)
    debt_to_equity = Column(Float)

    # ESG
    esg_score = Column(Float, default=0.0)
    carbon_footprint_tons = Column(Float)
    diversity_certified = Column(Boolean, default=False)
    sustainability_report = Column(Boolean, default=False)

    # Classification
    classification = Column(Enum(VendorClassification), default=VendorClassification.CONDITIONAL)
    composite_score = Column(Float, default=0.0)
    risk_level = Column(Enum(RiskLevel), default=RiskLevel.MEDIUM)
    categories = Column(Text)  # JSON list of SpendCategory values

    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    proposals = relationship("Proposal", back_populates="vendor")
    purchase_orders = relationship("PurchaseOrder", back_populates="vendor")
    spend_records = relationship("SpendRecord", back_populates="vendor")
    contracts = relationship("Contract", back_populates="vendor")


class RFP(Base):
    __tablename__ = "rfps"

    id = Column(String(36), primary_key=True, default=_uuid)
    title = Column(String(500), nullable=False)
    description = Column(Text)
    category = Column(Enum(SpendCategory), nullable=False)
    business_unit = Column(String(128))
    budget_min = Column(Float)
    budget_max = Column(Float)
    currency = Column(String(3), default="USD")

    # Requirements stored as JSON text
    mandatory_requirements = Column(Text)  # JSON list
    desirable_requirements = Column(Text)  # JSON list
    evaluation_criteria = Column(Text)  # JSON dict {criterion: weight}
    technical_specifications = Column(Text)

    status = Column(Enum(RFPStatus), default=RFPStatus.DRAFT)
    published_at = Column(DateTime)
    response_deadline = Column(DateTime)
    evaluation_deadline = Column(DateTime)
    award_date = Column(DateTime)

    created_by = Column(String(36), ForeignKey("users.id"))
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    proposals = relationship("Proposal", back_populates="rfp")


class Proposal(Base):
    __tablename__ = "proposals"

    id = Column(String(36), primary_key=True, default=_uuid)
    rfp_id = Column(String(36), ForeignKey("rfps.id"), nullable=False)
    vendor_id = Column(String(36), ForeignKey("vendors.id"), nullable=False)

    # Pricing
    total_price = Column(Float, nullable=False)
    unit_price = Column(Float)
    currency = Column(String(3), default="USD")
    payment_terms = Column(String(128))
    delivery_timeline_days = Column(Integer)
    warranty_months = Column(Integer)
    volume_discounts = Column(Text)  # JSON

    # Scores (populated during evaluation)
    technical_score = Column(Float)
    commercial_score = Column(Float)
    compliance_score = Column(Float)
    overall_score = Column(Float)
    compliance_matrix = Column(Text)  # JSON
    strengths = Column(Text)  # JSON list
    weaknesses = Column(Text)  # JSON list
    ai_recommendation = Column(Text)

    status = Column(Enum(ProposalStatus), default=ProposalStatus.SUBMITTED)
    submitted_at = Column(DateTime, server_default=func.now())
    evaluated_at = Column(DateTime)

    rfp = relationship("RFP", back_populates="proposals")
    vendor = relationship("Vendor", back_populates="proposals")


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id = Column(String(36), primary_key=True, default=_uuid)
    po_number = Column(String(64), unique=True, nullable=False, index=True)
    vendor_id = Column(String(36), ForeignKey("vendors.id"), nullable=False)
    contract_id = Column(String(36), ForeignKey("contracts.id"), nullable=True)

    # Line items stored as JSON
    line_items = Column(Text, nullable=False)  # JSON list of {description, qty, unit_price, total}
    subtotal = Column(Float, nullable=False)
    tax_amount = Column(Float, default=0.0)
    shipping_cost = Column(Float, default=0.0)
    total_amount = Column(Float, nullable=False)
    currency = Column(String(3), default="USD")

    # Terms
    payment_terms = Column(String(128))
    delivery_date = Column(DateTime)
    shipping_method = Column(String(128))
    incoterms = Column(String(16))

    # Status
    status = Column(Enum(POStatus), default=POStatus.DRAFT)
    approved_by = Column(String(36), ForeignKey("users.id"))
    approved_at = Column(DateTime)

    # Categorization
    category = Column(Enum(SpendCategory))
    business_unit = Column(String(128))
    cost_center = Column(String(64))
    project_code = Column(String(64))

    # Optimization flags
    is_blanket_order = Column(Boolean, default=False)
    blanket_order_id = Column(String(36), ForeignKey("purchase_orders.id"), nullable=True)
    consolidation_group = Column(String(64))

    created_by = Column(String(36), ForeignKey("users.id"))
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    vendor = relationship("Vendor", back_populates="purchase_orders")
    contract = relationship("Contract")


class SpendRecord(Base):
    __tablename__ = "spend_records"

    id = Column(String(36), primary_key=True, default=_uuid)
    vendor_id = Column(String(36), ForeignKey("vendors.id"), nullable=False)
    po_id = Column(String(36), ForeignKey("purchase_orders.id"), nullable=True)
    invoice_number = Column(String(128))

    amount = Column(Float, nullable=False)
    currency = Column(String(3), default="USD")
    category = Column(Enum(SpendCategory), nullable=False)
    subcategory = Column(String(128))
    unspsc_code = Column(String(16))  # UNSPSC classification

    business_unit = Column(String(128))
    cost_center = Column(String(64))
    geography = Column(String(128))
    project_code = Column(String(64))

    # Compliance flags
    is_contracted = Column(Boolean, default=False)
    is_preferred_vendor = Column(Boolean, default=False)
    is_maverick = Column(Boolean, default=False)  # Outside contract/preferred
    is_tail_spend = Column(Boolean, default=False)

    transaction_date = Column(DateTime, nullable=False)
    fiscal_year = Column(Integer)
    fiscal_quarter = Column(Integer)
    budget_amount = Column(Float)

    created_at = Column(DateTime, server_default=func.now())

    vendor = relationship("Vendor", back_populates="spend_records")


class Contract(Base):
    __tablename__ = "contracts"

    id = Column(String(36), primary_key=True, default=_uuid)
    contract_number = Column(String(64), unique=True, nullable=False, index=True)
    vendor_id = Column(String(36), ForeignKey("vendors.id"), nullable=False)
    title = Column(String(500), nullable=False)
    description = Column(Text)

    contract_type = Column(String(64))  # Master, blanket, spot, framework
    category = Column(Enum(SpendCategory))
    total_value = Column(Float)
    annual_value = Column(Float)
    currency = Column(String(3), default="USD")

    # Terms
    payment_terms = Column(String(128))
    pricing_terms = Column(Text)  # JSON: fixed, variable, index-linked
    volume_commitments = Column(Text)  # JSON
    sla_terms = Column(Text)  # JSON
    penalty_clauses = Column(Text)

    # Dates
    effective_date = Column(DateTime, nullable=False)
    expiration_date = Column(DateTime, nullable=False)
    renewal_date = Column(DateTime)
    notice_period_days = Column(Integer, default=90)
    auto_renewal = Column(Boolean, default=False)

    status = Column(Enum(ContractStatus), default=ContractStatus.DRAFT)
    created_by = Column(String(36), ForeignKey("users.id"))
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    vendor = relationship("Vendor", back_populates="contracts")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    action = Column(String(64), nullable=False, index=True)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(36))
    details = Column(Text)  # JSON
    ip_address = Column(String(45))
    user_agent = Column(String(500))
    created_at = Column(DateTime, server_default=func.now(), index=True)
