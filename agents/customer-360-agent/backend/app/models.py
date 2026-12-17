"""SQLAlchemy async models for the Customer 360 domain."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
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
# Enums
# ---------------------------------------------------------------------------
class Gender(str, enum.Enum):
    male = "male"
    female = "female"
    non_binary = "non_binary"
    prefer_not_to_say = "prefer_not_to_say"


class ChannelType(str, enum.Enum):
    email = "email"
    sms = "sms"
    push = "push"
    direct_mail = "direct_mail"
    in_app = "in_app"
    social = "social"
    phone = "phone"


class InteractionType(str, enum.Enum):
    purchase = "purchase"
    return_item = "return"
    support_ticket = "support_ticket"
    email_open = "email_open"
    email_click = "email_click"
    website_visit = "website_visit"
    app_session = "app_session"
    review = "review"
    survey_response = "survey_response"
    social_mention = "social_mention"


class SegmentType(str, enum.Enum):
    rfm = "rfm"
    behavioral = "behavioral"
    value_tier = "value_tier"
    lifecycle = "lifecycle"
    custom = "custom"


class CampaignStatus(str, enum.Enum):
    draft = "draft"
    scheduled = "scheduled"
    active = "active"
    paused = "paused"
    completed = "completed"
    cancelled = "cancelled"


class PredictionType(str, enum.Enum):
    clv = "clv"
    churn = "churn"
    next_purchase = "next_purchase"
    category_affinity = "category_affinity"
    channel_preference = "channel_preference"


class AuditAction(str, enum.Enum):
    create = "create"
    update = "update"
    delete = "delete"
    predict = "predict"
    segment = "segment"
    campaign_launch = "campaign_launch"
    campaign_pause = "campaign_pause"
    agent_query = "agent_query"


# ---------------------------------------------------------------------------
# Helper mixin
# ---------------------------------------------------------------------------
class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


# ---------------------------------------------------------------------------
# Customer
# ---------------------------------------------------------------------------
class Customer(TimestampMixin, Base):
    __tablename__ = "customers"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    external_id: Mapped[Optional[str]] = mapped_column(
        String(128), unique=True, index=True
    )
    email: Mapped[str] = mapped_column(String(256), unique=True, index=True)
    first_name: Mapped[str] = mapped_column(String(128))
    last_name: Mapped[str] = mapped_column(String(128))
    phone: Mapped[Optional[str]] = mapped_column(String(32))
    gender: Mapped[Optional[Gender]] = mapped_column(Enum(Gender))
    date_of_birth: Mapped[Optional[datetime]] = mapped_column(DateTime)
    city: Mapped[Optional[str]] = mapped_column(String(128))
    state: Mapped[Optional[str]] = mapped_column(String(64))
    country: Mapped[Optional[str]] = mapped_column(String(64), default="US")
    postal_code: Mapped[Optional[str]] = mapped_column(String(20))
    acquisition_channel: Mapped[Optional[str]] = mapped_column(String(64))
    acquisition_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    metadata_: Mapped[Optional[dict]] = mapped_column("metadata", JSONB, default=dict)

    # Relationships
    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    interactions: Mapped[list["Interaction"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    segment_memberships: Mapped[list["SegmentMembership"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    predictions: Mapped[list["Prediction"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    campaign_targets: Mapped[list["CampaignTarget"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_customers_city_state", "city", "state"),
        Index("ix_customers_acquisition", "acquisition_channel", "acquisition_date"),
    )


# ---------------------------------------------------------------------------
# Transaction
# ---------------------------------------------------------------------------
class Transaction(TimestampMixin, Base):
    __tablename__ = "transactions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), index=True
    )
    transaction_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True
    )
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    items_count: Mapped[int] = mapped_column(Integer, default=1)
    category: Mapped[Optional[str]] = mapped_column(String(128))
    subcategory: Mapped[Optional[str]] = mapped_column(String(128))
    channel: Mapped[Optional[ChannelType]] = mapped_column(Enum(ChannelType))
    store_id: Mapped[Optional[str]] = mapped_column(String(64))
    discount_amount: Mapped[float] = mapped_column(Float, default=0.0)
    is_return: Mapped[bool] = mapped_column(Boolean, default=False)
    metadata_: Mapped[Optional[dict]] = mapped_column("metadata", JSONB, default=dict)

    customer: Mapped["Customer"] = relationship(back_populates="transactions")

    __table_args__ = (
        Index("ix_transactions_customer_date", "customer_id", "transaction_date"),
    )


# ---------------------------------------------------------------------------
# Interaction (non-purchase touchpoints)
# ---------------------------------------------------------------------------
class Interaction(TimestampMixin, Base):
    __tablename__ = "interactions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), index=True
    )
    interaction_type: Mapped[InteractionType] = mapped_column(Enum(InteractionType))
    channel: Mapped[Optional[ChannelType]] = mapped_column(Enum(ChannelType))
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer)
    sentiment_score: Mapped[Optional[float]] = mapped_column(Float)
    content: Mapped[Optional[str]] = mapped_column(Text)
    metadata_: Mapped[Optional[dict]] = mapped_column("metadata", JSONB, default=dict)

    customer: Mapped["Customer"] = relationship(back_populates="interactions")

    __table_args__ = (
        Index("ix_interactions_customer_type", "customer_id", "interaction_type"),
    )


# ---------------------------------------------------------------------------
# Segment
# ---------------------------------------------------------------------------
class Segment(TimestampMixin, Base):
    __tablename__ = "segments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(256), unique=True)
    segment_type: Mapped[SegmentType] = mapped_column(Enum(SegmentType))
    description: Mapped[Optional[str]] = mapped_column(Text)
    criteria: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    customer_count: Mapped[int] = mapped_column(Integer, default=0)
    avg_clv: Mapped[Optional[float]] = mapped_column(Float)
    avg_churn_risk: Mapped[Optional[float]] = mapped_column(Float)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    memberships: Mapped[list["SegmentMembership"]] = relationship(
        back_populates="segment", cascade="all, delete-orphan"
    )


class SegmentMembership(Base):
    __tablename__ = "segment_memberships"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE")
    )
    segment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("segments.id", ondelete="CASCADE")
    )
    score: Mapped[Optional[float]] = mapped_column(Float)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    customer: Mapped["Customer"] = relationship(back_populates="segment_memberships")
    segment: Mapped["Segment"] = relationship(back_populates="memberships")

    __table_args__ = (
        Index("ix_segment_memberships_unique", "customer_id", "segment_id", unique=True),
    )


# ---------------------------------------------------------------------------
# Campaign
# ---------------------------------------------------------------------------
class Campaign(TimestampMixin, Base):
    __tablename__ = "campaigns"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(256))
    description: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[CampaignStatus] = mapped_column(
        Enum(CampaignStatus), default=CampaignStatus.draft
    )
    channel: Mapped[ChannelType] = mapped_column(Enum(ChannelType))
    segment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("segments.id", ondelete="SET NULL")
    )
    budget: Mapped[float] = mapped_column(Float, default=0.0)
    spent: Mapped[float] = mapped_column(Float, default=0.0)
    start_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    end_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    target_count: Mapped[int] = mapped_column(Integer, default=0)
    control_pct: Mapped[float] = mapped_column(Float, default=0.1)
    offer_type: Mapped[Optional[str]] = mapped_column(String(128))
    offer_value: Mapped[Optional[float]] = mapped_column(Float)
    frequency_cap_weekly: Mapped[int] = mapped_column(Integer, default=3)
    config: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    targets: Mapped[list["CampaignTarget"]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_campaigns_status_dates", "status", "start_date", "end_date"),
    )


class CampaignTarget(Base):
    __tablename__ = "campaign_targets"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("campaigns.id", ondelete="CASCADE")
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE")
    )
    is_control: Mapped[bool] = mapped_column(Boolean, default=False)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    opened_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    clicked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    converted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    conversion_value: Mapped[Optional[float]] = mapped_column(Float)

    campaign: Mapped["Campaign"] = relationship(back_populates="targets")
    customer: Mapped["Customer"] = relationship(back_populates="campaign_targets")

    __table_args__ = (
        Index("ix_campaign_targets_unique", "campaign_id", "customer_id", unique=True),
    )


# ---------------------------------------------------------------------------
# Prediction
# ---------------------------------------------------------------------------
class Prediction(TimestampMixin, Base):
    __tablename__ = "predictions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), index=True
    )
    prediction_type: Mapped[PredictionType] = mapped_column(Enum(PredictionType))
    score: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[Optional[float]] = mapped_column(Float)
    horizon_days: Mapped[int] = mapped_column(Integer, default=365)
    model_version: Mapped[str] = mapped_column(String(64), default="v1")
    details: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    customer: Mapped["Customer"] = relationship(back_populates="predictions")

    __table_args__ = (
        Index(
            "ix_predictions_customer_type",
            "customer_id",
            "prediction_type",
            "created_at",
        ),
    )


# ---------------------------------------------------------------------------
# Audit Log
# ---------------------------------------------------------------------------
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[Optional[str]] = mapped_column(String(128))
    action: Mapped[AuditAction] = mapped_column(Enum(AuditAction))
    resource_type: Mapped[str] = mapped_column(String(64))
    resource_id: Mapped[Optional[str]] = mapped_column(String(128))
    details: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    __table_args__ = (
        Index("ix_audit_logs_user_action", "user_id", "action"),
    )


# ---------------------------------------------------------------------------
# User (for auth)
# ---------------------------------------------------------------------------
class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(256), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(512))
    full_name: Mapped[str] = mapped_column(String(256))
    role: Mapped[str] = mapped_column(String(32), default="analyst")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
