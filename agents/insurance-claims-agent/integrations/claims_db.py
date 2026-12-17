"""
SQLAlchemy async CRUD operations for claims and related entities.
"""

from __future__ import annotations

import random
import string
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
    select,
    update,
    delete,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID as PG_UUID
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, relationship

from config import get_settings

settings = get_settings()


# ── ORM Base ──────────────────────────────────────────────────


class Base(DeclarativeBase):
    pass


# ── ORM Models ────────────────────────────────────────────────


class PolicyORM(Base):
    __tablename__ = "policies"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    policy_number = Column(String(30), unique=True, nullable=False)
    holder_name = Column(String(200), nullable=False)
    holder_email = Column(String(200))
    holder_phone = Column(String(30))
    policy_type = Column(String(50), nullable=False)
    effective_date = Column(Date, nullable=False)
    expiration_date = Column(Date, nullable=False)
    premium = Column(Numeric(12, 2))
    coverage_limits = Column(JSONB, default={})
    deductibles = Column(JSONB, default={})
    exclusions = Column(ARRAY(Text))
    state = Column(String(2), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    claims = relationship("ClaimORM", back_populates="policy")


class ClaimORM(Base):
    __tablename__ = "claims"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    claim_number = Column(String(20), unique=True, nullable=False)
    policy_id = Column(PG_UUID(as_uuid=True), ForeignKey("policies.id"), nullable=False)
    claim_type = Column(String(50), nullable=False)
    status = Column(String(30), nullable=False, default="fnol")
    date_of_loss = Column(Date, nullable=False)
    date_reported = Column(DateTime(timezone=True), server_default=func.now())
    location = Column(String(500))
    description = Column(Text, nullable=False)
    claimant_name = Column(String(200), nullable=False)
    claimant_phone = Column(String(30))
    claimant_email = Column(String(200))
    assigned_adjuster = Column(String(200))
    fraud_risk = Column(String(20), default="low")
    fraud_score = Column(Numeric(5, 4), default=0.0)
    total_reserve = Column(Numeric(14, 2), default=0.00)
    total_paid = Column(Numeric(14, 2), default=0.00)
    authority_level = Column(String(20), default="auto")
    state = Column(String(2))
    claim_metadata = Column("metadata", JSONB, default={})  # `metadata` is reserved by SQLAlchemy
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    policy = relationship("PolicyORM", back_populates="claims")
    documents = relationship("DocumentORM", back_populates="claim", cascade="all, delete-orphan")
    assessments = relationship("AssessmentORM", back_populates="claim", cascade="all, delete-orphan")
    fraud_indicators = relationship("FraudIndicatorORM", back_populates="claim", cascade="all, delete-orphan")
    reserves = relationship("ReserveORM", back_populates="claim", cascade="all, delete-orphan")
    payments = relationship("PaymentORM", back_populates="claim", cascade="all, delete-orphan")
    settlements = relationship("SettlementORM", back_populates="claim", cascade="all, delete-orphan")
    subrogations = relationship("SubrogationORM", back_populates="claim", cascade="all, delete-orphan")


class DocumentORM(Base):
    __tablename__ = "documents"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    claim_id = Column(PG_UUID(as_uuid=True), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False)
    document_type = Column(String(50), nullable=False)
    file_name = Column(String(500), nullable=False)
    file_path = Column(String(1000), nullable=False)
    file_size = Column(Integer)
    mime_type = Column(String(100))
    extracted_text = Column(Text)
    extracted_data = Column(JSONB, default={})
    classification = Column(JSONB, default={})
    uploaded_by = Column(String(200))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    claim = relationship("ClaimORM", back_populates="documents")


class AssessmentORM(Base):
    __tablename__ = "assessments"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    claim_id = Column(PG_UUID(as_uuid=True), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False)
    assessment_type = Column(String(50), nullable=False)
    vehicle_damage = Column(JSONB, default={})
    property_damage = Column(JSONB, default={})
    bodily_injury = Column(JSONB, default={})
    pain_suffering = Column(JSONB, default={})
    total_estimated = Column(Numeric(14, 2), default=0.00)
    confidence_score = Column(Numeric(5, 4), default=0.0)
    notes = Column(Text)
    assessed_by = Column(String(200))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    claim = relationship("ClaimORM", back_populates="assessments")


class FraudIndicatorORM(Base):
    __tablename__ = "fraud_indicators"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    claim_id = Column(PG_UUID(as_uuid=True), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False)
    indicator_name = Column(String(100), nullable=False)
    indicator_code = Column(String(50), nullable=False)
    score = Column(Numeric(5, 4), nullable=False, default=0.0)
    severity = Column(String(20), nullable=False, default="low")
    description = Column(Text)
    evidence = Column(JSONB, default={})
    flagged = Column(Boolean, default=False)
    reviewed = Column(Boolean, default=False)
    reviewed_by = Column(String(200))
    reviewed_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    claim = relationship("ClaimORM", back_populates="fraud_indicators")


class ReserveORM(Base):
    __tablename__ = "reserves"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    claim_id = Column(PG_UUID(as_uuid=True), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False)
    reserve_type = Column(String(50), nullable=False)
    amount = Column(Numeric(14, 2), nullable=False, default=0.00)
    case_reserve = Column(Numeric(14, 2), default=0.00)
    ibnr_reserve = Column(Numeric(14, 2), default=0.00)
    loss_development = Column(Numeric(8, 4), default=1.0000)
    confidence_level = Column(Numeric(5, 4), default=0.80)
    methodology = Column(String(100))
    notes = Column(Text)
    approved_by = Column(String(200))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    claim = relationship("ClaimORM", back_populates="reserves")


class PaymentORM(Base):
    __tablename__ = "payments"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    claim_id = Column(PG_UUID(as_uuid=True), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False)
    payment_status = Column(String(30), nullable=False, default="pending")
    amount = Column(Numeric(14, 2), nullable=False)
    payment_type = Column(String(50), nullable=False)
    payee_name = Column(String(200), nullable=False)
    payee_address = Column(Text)
    check_number = Column(String(50))
    reference_number = Column(String(100))
    approved_by = Column(String(200))
    approved_at = Column(DateTime(timezone=True))
    issued_at = Column(DateTime(timezone=True))
    cleared_at = Column(DateTime(timezone=True))
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    claim = relationship("ClaimORM", back_populates="payments")


class SettlementORM(Base):
    __tablename__ = "settlements"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    claim_id = Column(PG_UUID(as_uuid=True), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False)
    offer_amount = Column(Numeric(14, 2), nullable=False)
    itemized_breakdown = Column(JSONB, default={})
    demand_amount = Column(Numeric(14, 2))
    counter_offer = Column(Numeric(14, 2))
    final_amount = Column(Numeric(14, 2))
    authority_required = Column(String(20), nullable=False, default="auto")
    approved = Column(Boolean, default=False)
    approved_by = Column(String(200))
    approved_at = Column(DateTime(timezone=True))
    claimant_accepted = Column(Boolean)
    accepted_at = Column(DateTime(timezone=True))
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    claim = relationship("ClaimORM", back_populates="settlements")


class SubrogationORM(Base):
    __tablename__ = "subrogation"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    claim_id = Column(PG_UUID(as_uuid=True), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False)
    liable_party_name = Column(String(200))
    liable_party_insurer = Column(String(200))
    liable_party_policy = Column(String(50))
    liability_percentage = Column(Numeric(5, 2), default=0.00)
    recovery_potential = Column(Numeric(14, 2), default=0.00)
    amount_recovered = Column(Numeric(14, 2), default=0.00)
    status = Column(String(50), default="identified")
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    claim = relationship("ClaimORM", back_populates="subrogations")


class AuditTrailORM(Base):
    __tablename__ = "audit_trail"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    entity_type = Column(String(50), nullable=False)
    entity_id = Column(PG_UUID(as_uuid=True), nullable=False)
    action = Column(String(50), nullable=False)
    actor = Column(String(200), nullable=False)
    old_values = Column(JSONB, default={})
    new_values = Column(JSONB, default={})
    ip_address = Column(String(45))
    user_agent = Column(Text)
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class MedicalCodeORM(Base):
    __tablename__ = "medical_codes"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    code = Column(String(20), nullable=False)
    code_type = Column(String(10), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String(100))
    severity = Column(Integer)
    avg_cost = Column(Numeric(12, 2))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# ── Engine / Session Factory ──────────────────────────────────

engine = create_async_engine(
    settings.database.url,
    pool_size=settings.database.pool_size,
    max_overflow=settings.database.max_overflow,
    echo=settings.database.echo,
)

async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_session() -> AsyncSession:
    """Dependency that yields a database session."""
    async with async_session_factory() as session:
        yield session


# ── Helper: Claim Number Generator ────────────────────────────


def generate_claim_number() -> str:
    """Generate a unique claim number like CLM-2024-A1B2C3."""
    year = datetime.utcnow().year
    suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"CLM-{year}-{suffix}"


# ── CRUD: Claims ──────────────────────────────────────────────


async def create_claim(session: AsyncSession, data: dict[str, Any]) -> ClaimORM:
    claim = ClaimORM(
        id=uuid4(),
        claim_number=generate_claim_number(),
        **data,
    )
    session.add(claim)
    await session.commit()
    await session.refresh(claim)
    return claim


async def get_claim(session: AsyncSession, claim_id: UUID) -> Optional[ClaimORM]:
    result = await session.execute(select(ClaimORM).where(ClaimORM.id == claim_id))
    return result.scalar_one_or_none()


async def get_claim_by_number(session: AsyncSession, claim_number: str) -> Optional[ClaimORM]:
    result = await session.execute(select(ClaimORM).where(ClaimORM.claim_number == claim_number))
    return result.scalar_one_or_none()


async def list_claims(
    session: AsyncSession,
    *,
    status: Optional[str] = None,
    claim_type: Optional[str] = None,
    adjuster: Optional[str] = None,
    fraud_risk: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ClaimORM], int]:
    query = select(ClaimORM)
    count_query = select(func.count(ClaimORM.id))

    if status:
        query = query.where(ClaimORM.status == status)
        count_query = count_query.where(ClaimORM.status == status)
    if claim_type:
        query = query.where(ClaimORM.claim_type == claim_type)
        count_query = count_query.where(ClaimORM.claim_type == claim_type)
    if adjuster:
        query = query.where(ClaimORM.assigned_adjuster == adjuster)
        count_query = count_query.where(ClaimORM.assigned_adjuster == adjuster)
    if fraud_risk:
        query = query.where(ClaimORM.fraud_risk == fraud_risk)
        count_query = count_query.where(ClaimORM.fraud_risk == fraud_risk)

    total_result = await session.execute(count_query)
    total = total_result.scalar()

    query = query.order_by(ClaimORM.date_reported.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await session.execute(query)
    claims = list(result.scalars().all())
    return claims, total


async def update_claim(session: AsyncSession, claim_id: UUID, data: dict[str, Any]) -> Optional[ClaimORM]:
    stmt = update(ClaimORM).where(ClaimORM.id == claim_id).values(**data).returning(ClaimORM)
    result = await session.execute(stmt)
    await session.commit()
    return result.scalar_one_or_none()


# ── CRUD: Documents ───────────────────────────────────────────


async def create_document(session: AsyncSession, data: dict[str, Any]) -> DocumentORM:
    doc = DocumentORM(id=uuid4(), **data)
    session.add(doc)
    await session.commit()
    await session.refresh(doc)
    return doc


async def get_documents_for_claim(session: AsyncSession, claim_id: UUID) -> list[DocumentORM]:
    result = await session.execute(
        select(DocumentORM).where(DocumentORM.claim_id == claim_id).order_by(DocumentORM.created_at.desc())
    )
    return list(result.scalars().all())


# ── CRUD: Assessments ────────────────────────────────────────


async def create_assessment(session: AsyncSession, data: dict[str, Any]) -> AssessmentORM:
    assessment = AssessmentORM(id=uuid4(), **data)
    session.add(assessment)
    await session.commit()
    await session.refresh(assessment)
    return assessment


async def get_assessments_for_claim(session: AsyncSession, claim_id: UUID) -> list[AssessmentORM]:
    result = await session.execute(
        select(AssessmentORM).where(AssessmentORM.claim_id == claim_id).order_by(AssessmentORM.created_at.desc())
    )
    return list(result.scalars().all())


# ── CRUD: Fraud Indicators ───────────────────────────────────


async def create_fraud_indicator(session: AsyncSession, data: dict[str, Any]) -> FraudIndicatorORM:
    indicator = FraudIndicatorORM(id=uuid4(), **data)
    session.add(indicator)
    await session.commit()
    await session.refresh(indicator)
    return indicator


async def get_fraud_indicators_for_claim(session: AsyncSession, claim_id: UUID) -> list[FraudIndicatorORM]:
    result = await session.execute(
        select(FraudIndicatorORM).where(FraudIndicatorORM.claim_id == claim_id).order_by(FraudIndicatorORM.score.desc())
    )
    return list(result.scalars().all())


async def bulk_create_fraud_indicators(session: AsyncSession, indicators: list[dict[str, Any]]) -> list[FraudIndicatorORM]:
    objs = [FraudIndicatorORM(id=uuid4(), **ind) for ind in indicators]
    session.add_all(objs)
    await session.commit()
    for obj in objs:
        await session.refresh(obj)
    return objs


# ── CRUD: Reserves ────────────────────────────────────────────


async def create_reserve(session: AsyncSession, data: dict[str, Any]) -> ReserveORM:
    reserve = ReserveORM(id=uuid4(), **data)
    session.add(reserve)
    await session.commit()
    await session.refresh(reserve)
    return reserve


async def get_reserves_for_claim(session: AsyncSession, claim_id: UUID) -> list[ReserveORM]:
    result = await session.execute(
        select(ReserveORM).where(ReserveORM.claim_id == claim_id).order_by(ReserveORM.created_at.desc())
    )
    return list(result.scalars().all())


async def bulk_create_reserves(session: AsyncSession, reserves: list[dict[str, Any]]) -> list[ReserveORM]:
    objs = [ReserveORM(id=uuid4(), **r) for r in reserves]
    session.add_all(objs)
    await session.commit()
    for obj in objs:
        await session.refresh(obj)
    return objs


# ── CRUD: Payments ────────────────────────────────────────────


async def create_payment(session: AsyncSession, data: dict[str, Any]) -> PaymentORM:
    payment = PaymentORM(id=uuid4(), **data)
    session.add(payment)
    await session.commit()
    await session.refresh(payment)
    return payment


async def get_payments_for_claim(session: AsyncSession, claim_id: UUID) -> list[PaymentORM]:
    result = await session.execute(
        select(PaymentORM).where(PaymentORM.claim_id == claim_id).order_by(PaymentORM.created_at.desc())
    )
    return list(result.scalars().all())


async def update_payment(session: AsyncSession, payment_id: UUID, data: dict[str, Any]) -> Optional[PaymentORM]:
    stmt = update(PaymentORM).where(PaymentORM.id == payment_id).values(**data).returning(PaymentORM)
    result = await session.execute(stmt)
    await session.commit()
    return result.scalar_one_or_none()


# ── CRUD: Settlements ────────────────────────────────────────


async def create_settlement(session: AsyncSession, data: dict[str, Any]) -> SettlementORM:
    settlement = SettlementORM(id=uuid4(), **data)
    session.add(settlement)
    await session.commit()
    await session.refresh(settlement)
    return settlement


async def get_settlements_for_claim(session: AsyncSession, claim_id: UUID) -> list[SettlementORM]:
    result = await session.execute(
        select(SettlementORM).where(SettlementORM.claim_id == claim_id).order_by(SettlementORM.created_at.desc())
    )
    return list(result.scalars().all())


async def update_settlement(session: AsyncSession, settlement_id: UUID, data: dict[str, Any]) -> Optional[SettlementORM]:
    stmt = update(SettlementORM).where(SettlementORM.id == settlement_id).values(**data).returning(SettlementORM)
    result = await session.execute(stmt)
    await session.commit()
    return result.scalar_one_or_none()


# ── CRUD: Subrogation ────────────────────────────────────────


async def create_subrogation(session: AsyncSession, data: dict[str, Any]) -> SubrogationORM:
    sub = SubrogationORM(id=uuid4(), **data)
    session.add(sub)
    await session.commit()
    await session.refresh(sub)
    return sub


async def get_subrogation_for_claim(session: AsyncSession, claim_id: UUID) -> list[SubrogationORM]:
    result = await session.execute(
        select(SubrogationORM).where(SubrogationORM.claim_id == claim_id).order_by(SubrogationORM.created_at.desc())
    )
    return list(result.scalars().all())


# ── CRUD: Audit Trail ────────────────────────────────────────


async def create_audit_entry(session: AsyncSession, data: dict[str, Any]) -> AuditTrailORM:
    entry = AuditTrailORM(id=uuid4(), **data)
    session.add(entry)
    await session.commit()
    await session.refresh(entry)
    return entry


async def get_audit_trail(
    session: AsyncSession,
    entity_type: str,
    entity_id: UUID,
    limit: int = 100,
) -> list[AuditTrailORM]:
    result = await session.execute(
        select(AuditTrailORM)
        .where(AuditTrailORM.entity_type == entity_type, AuditTrailORM.entity_id == entity_id)
        .order_by(AuditTrailORM.created_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())


# ── CRUD: Policies ────────────────────────────────────────────


async def get_policy_by_number(session: AsyncSession, policy_number: str) -> Optional[PolicyORM]:
    result = await session.execute(
        select(PolicyORM).where(PolicyORM.policy_number == policy_number)
    )
    return result.scalar_one_or_none()


# ── CRUD: Medical Codes ──────────────────────────────────────


async def get_medical_codes(
    session: AsyncSession, codes: list[str], code_type: Optional[str] = None
) -> list[MedicalCodeORM]:
    query = select(MedicalCodeORM).where(MedicalCodeORM.code.in_(codes))
    if code_type:
        query = query.where(MedicalCodeORM.code_type == code_type)
    result = await session.execute(query)
    return list(result.scalars().all())


# ── Utility: Count Active Claims ─────────────────────────────


async def count_active_claims(session: AsyncSession) -> int:
    active_statuses = ["fnol", "under_investigation", "evaluation", "negotiation", "approved"]
    result = await session.execute(
        select(func.count(ClaimORM.id)).where(ClaimORM.status.in_(active_statuses))
    )
    return result.scalar() or 0


# ── Database Health Check ─────────────────────────────────────


async def check_db_health() -> str:
    try:
        async with async_session_factory() as session:
            await session.execute(select(func.now()))
            return "connected"
    except Exception as e:
        return f"error: {str(e)}"
