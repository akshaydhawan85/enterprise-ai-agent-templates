"""SQLAlchemy async models, session factory, and CRUD operations for the compliance database."""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, AsyncGenerator, Sequence

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    JSON,
    Integer,
    String,
    Text,
    Uuid,
    func,
    select,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from config import settings

# JSONB on PostgreSQL (what production uses); plain JSON elsewhere so the tests can run on SQLite.
JSONType = JSON().with_variant(JSONB(), "postgresql")

# ---------------------------------------------------------------------------
# Engine & session
# ---------------------------------------------------------------------------

# SQLite (used by the tests) runs without a connection pool and rejects the pool sizing options.
_pool_options = {} if settings.DATABASE_URL.startswith("sqlite") else {"pool_size": 10, "max_overflow": 20}

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=(settings.LOG_LEVEL == "DEBUG"),
    pool_pre_ping=True,
    **_pool_options,
)

async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields an async database session."""
    async with async_session_factory() as session:
        try:
            yield session
        finally:
            await session.close()


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class AssessmentStatusEnum(str, enum.Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class ActionItemPriorityEnum(str, enum.Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ActionItemStatusEnum(str, enum.Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


# ---------------------------------------------------------------------------
# Base
# ---------------------------------------------------------------------------

class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# ORM Models
# ---------------------------------------------------------------------------

class Regulation(Base):
    __tablename__ = "regulations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    authority: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    jurisdiction: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    effective_date: Mapped[date | None] = mapped_column(nullable=True)
    full_text_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    sections: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    assessments: Mapped[list["Assessment"]] = relationship(back_populates="regulation", cascade="all, delete-orphan")


class Assessment(Base):
    __tablename__ = "assessments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    regulation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("regulations.id"), nullable=False, index=True
    )
    business_area: Mapped[str] = mapped_column(String(200), nullable=False)
    impact_score: Mapped[int] = mapped_column(Integer, nullable=False)
    reasoning_chain: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    status: Mapped[AssessmentStatusEnum] = mapped_column(
        Enum(AssessmentStatusEnum, name="assessment_status", create_constraint=True),
        default=AssessmentStatusEnum.DRAFT,
        nullable=False,
    )
    created_by: Mapped[str] = mapped_column(String(100), nullable=False)
    reviewed_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    regulation: Mapped["Regulation"] = relationship(back_populates="assessments")
    action_items: Mapped[list["ActionItem"]] = relationship(back_populates="assessment", cascade="all, delete-orphan")


class ActionItem(Base):
    __tablename__ = "action_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("assessments.id"), nullable=False, index=True
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    owner: Mapped[str] = mapped_column(String(100), nullable=False)
    deadline: Mapped[date] = mapped_column(nullable=False)
    priority: Mapped[ActionItemPriorityEnum] = mapped_column(
        Enum(ActionItemPriorityEnum, name="action_item_priority", create_constraint=True),
        nullable=False,
    )
    status: Mapped[ActionItemStatusEnum] = mapped_column(
        Enum(ActionItemStatusEnum, name="action_item_status", create_constraint=True),
        default=ActionItemStatusEnum.OPEN,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    assessment: Mapped["Assessment"] = relationship(back_populates="action_items")


class AuditEntry(Base):
    __tablename__ = "audit_entries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    actor: Mapped[str] = mapped_column(String(100), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    previous_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    current_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)


# ---------------------------------------------------------------------------
# CRUD helpers
# ---------------------------------------------------------------------------

async def create_regulation(session: AsyncSession, **kwargs: Any) -> Regulation:
    reg = Regulation(**kwargs)
    session.add(reg)
    await session.commit()
    await session.refresh(reg)
    return reg


async def get_regulation(session: AsyncSession, regulation_id: uuid.UUID) -> Regulation | None:
    return await session.get(Regulation, regulation_id)


async def search_regulations(
    session: AsyncSession,
    *,
    jurisdiction: str | None = None,
    authority: str | None = None,
    topic: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = 50,
    offset: int = 0,
) -> Sequence[Regulation]:
    stmt = select(Regulation)
    if jurisdiction:
        stmt = stmt.where(Regulation.jurisdiction == jurisdiction)
    if authority:
        stmt = stmt.where(Regulation.authority == authority)
    if topic:
        stmt = stmt.where(Regulation.title.ilike(f"%{topic}%"))
    if date_from:
        stmt = stmt.where(Regulation.effective_date >= date_from)
    if date_to:
        stmt = stmt.where(Regulation.effective_date <= date_to)
    stmt = stmt.order_by(Regulation.created_at.desc()).limit(limit).offset(offset)
    result = await session.execute(stmt)
    return result.scalars().all()


async def create_assessment(session: AsyncSession, **kwargs: Any) -> Assessment:
    assessment = Assessment(**kwargs)
    session.add(assessment)
    await session.commit()
    await session.refresh(assessment)
    return assessment


async def get_assessment(session: AsyncSession, assessment_id: uuid.UUID) -> Assessment | None:
    return await session.get(Assessment, assessment_id)


async def list_assessments(
    session: AsyncSession, *, limit: int = 50, offset: int = 0
) -> tuple[Sequence[Assessment], int]:
    count_stmt = select(func.count()).select_from(Assessment)
    count_result = await session.execute(count_stmt)
    total = count_result.scalar_one()

    stmt = (
        select(Assessment)
        .order_by(Assessment.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    result = await session.execute(stmt)
    return result.scalars().all(), total


async def update_assessment_status(
    session: AsyncSession,
    assessment_id: uuid.UUID,
    status: AssessmentStatusEnum,
    reviewed_by: str | None = None,
) -> Assessment | None:
    assessment = await session.get(Assessment, assessment_id)
    if assessment is None:
        return None
    assessment.status = status
    if reviewed_by:
        assessment.reviewed_by = reviewed_by
    await session.commit()
    await session.refresh(assessment)
    return assessment


async def create_action_item(session: AsyncSession, **kwargs: Any) -> ActionItem:
    item = ActionItem(**kwargs)
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return item


async def get_action_items_for_assessment(
    session: AsyncSession, assessment_id: uuid.UUID
) -> Sequence[ActionItem]:
    stmt = select(ActionItem).where(ActionItem.assessment_id == assessment_id)
    result = await session.execute(stmt)
    return result.scalars().all()


async def get_compliance_status_by_jurisdiction(session: AsyncSession) -> list[dict[str, Any]]:
    """Aggregate action-item stats grouped by jurisdiction."""
    stmt = (
        select(
            Regulation.jurisdiction,
            func.count(ActionItem.id).label("total_actions"),
            func.count(ActionItem.id).filter(ActionItem.status == ActionItemStatusEnum.OPEN).label("open_actions"),
            func.count(ActionItem.id)
            .filter(
                ActionItem.status == ActionItemStatusEnum.OPEN,
                ActionItem.deadline < func.current_date(),
            )
            .label("overdue_actions"),
            func.count(ActionItem.id)
            .filter(ActionItem.priority == ActionItemPriorityEnum.CRITICAL)
            .label("critical_actions"),
        )
        .join(Assessment, Assessment.regulation_id == Regulation.id)
        .join(ActionItem, ActionItem.assessment_id == Assessment.id)
        .group_by(Regulation.jurisdiction)
    )
    result = await session.execute(stmt)
    rows = result.all()
    return [
        {
            "jurisdiction": row.jurisdiction,
            "total_actions": row.total_actions,
            "open_actions": row.open_actions,
            "overdue_actions": row.overdue_actions,
            "critical_actions": row.critical_actions,
        }
        for row in rows
    ]


async def get_regulatory_timeline(session: AsyncSession, days_ahead: int = 180) -> Sequence[Regulation]:
    """Return regulations with upcoming effective dates."""
    today = date.today()
    stmt = (
        select(Regulation)
        .where(
            Regulation.effective_date.isnot(None),
            Regulation.effective_date >= today,
            Regulation.effective_date <= today + timedelta(days=days_ahead),
        )
        .order_by(Regulation.effective_date.asc())
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def create_audit_entry(session: AsyncSession, **kwargs: Any) -> AuditEntry:
    entry = AuditEntry(**kwargs)
    session.add(entry)
    await session.commit()
    await session.refresh(entry)
    return entry


async def get_audit_entries(
    session: AsyncSession,
    entity_type: str,
    entity_id: uuid.UUID,
) -> Sequence[AuditEntry]:
    stmt = (
        select(AuditEntry)
        .where(AuditEntry.entity_type == entity_type, AuditEntry.entity_id == entity_id)
        .order_by(AuditEntry.timestamp.asc())
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def get_last_audit_entry(session: AsyncSession) -> AuditEntry | None:
    stmt = select(AuditEntry).order_by(AuditEntry.timestamp.desc()).limit(1)
    result = await session.execute(stmt)
    return result.scalars().first()


async def init_db() -> None:
    """Create all tables — useful for development; production uses migrations."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    await engine.dispose()
