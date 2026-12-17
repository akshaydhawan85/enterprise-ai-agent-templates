"""SQLAlchemy async models for the Merchandising AI Agent."""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.database import Base


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class UserRole(str, enum.Enum):
    MERCH_DIRECTOR = "merch_director"
    CATEGORY_MANAGER = "category_manager"
    BUYER = "buyer"
    PLANNER = "planner"
    ADMIN = "admin"


class CategoryRole(str, enum.Enum):
    DESTINATION = "destination"
    ROUTINE = "routine"
    SEASONAL = "seasonal"
    CONVENIENCE = "convenience"


class LifecycleStage(str, enum.Enum):
    INTRODUCTION = "introduction"
    GROWTH = "growth"
    MATURITY = "maturity"
    DECLINE = "decline"


class StoreClusterTier(str, enum.Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"


class StoreLocationType(str, enum.Enum):
    URBAN = "urban"
    SUBURBAN = "suburban"
    RURAL = "rural"


class FixtureType(str, enum.Enum):
    GONDOLA = "gondola"
    ENDCAP = "endcap"
    WING = "wing"
    CLIP_STRIP = "clip_strip"
    DUMP_BIN = "dump_bin"


class MarkdownStatus(str, enum.Enum):
    PLANNED = "planned"
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class AuditAction(str, enum.Enum):
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    APPROVE = "approve"
    REJECT = "reject"
    EXECUTE = "execute"
    AGENT_RECOMMENDATION = "agent_recommendation"


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(512), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), nullable=False, default=UserRole.PLANNER)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    audit_entries: Mapped[list["AuditLog"]] = relationship(back_populates="user", lazy="selectin")


# ---------------------------------------------------------------------------
# Category
# ---------------------------------------------------------------------------

class Category(Base):
    __tablename__ = "categories"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    department: Mapped[str] = mapped_column(String(255), nullable=False)
    category_role: Mapped[CategoryRole] = mapped_column(Enum(CategoryRole), nullable=False, default=CategoryRole.ROUTINE)
    target_margin_pct: Mapped[float] = mapped_column(Float, default=30.0)
    target_turns: Mapped[float] = mapped_column(Float, default=12.0)
    fair_share_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    products: Mapped[list["Product"]] = relationship(back_populates="category", lazy="selectin")
    assortment_plans: Mapped[list["AssortmentPlan"]] = relationship(back_populates="category", lazy="selectin")

    __table_args__ = (
        Index("ix_categories_department", "department"),
    )


# ---------------------------------------------------------------------------
# Store & Store Cluster
# ---------------------------------------------------------------------------

class StoreCluster(Base):
    __tablename__ = "store_clusters"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    volume_tier: Mapped[StoreClusterTier] = mapped_column(Enum(StoreClusterTier), nullable=False)
    location_type: Mapped[StoreLocationType] = mapped_column(Enum(StoreLocationType), nullable=False)
    climate_zone: Mapped[str] = mapped_column(String(100), nullable=False, default="temperate")
    income_level: Mapped[str] = mapped_column(String(50), nullable=False, default="medium")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    attributes: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    stores: Mapped[list["Store"]] = relationship(back_populates="cluster", lazy="selectin")
    assortment_plans: Mapped[list["AssortmentPlan"]] = relationship(back_populates="cluster", lazy="selectin")


class Store(Base):
    __tablename__ = "stores"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    store_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    cluster_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("store_clusters.id"), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    zip_code: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    price_zone: Mapped[str] = mapped_column(String(50), default="standard")
    total_shelf_feet: Mapped[float] = mapped_column(Float, default=0.0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    cluster: Mapped[Optional["StoreCluster"]] = relationship(back_populates="stores", lazy="selectin")
    planograms: Mapped[list["Planogram"]] = relationship(back_populates="store", lazy="selectin")

    __table_args__ = (
        Index("ix_stores_cluster", "cluster_id"),
        Index("ix_stores_price_zone", "price_zone"),
    )


# ---------------------------------------------------------------------------
# Product
# ---------------------------------------------------------------------------

class Product(Base):
    __tablename__ = "products"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sku: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    upc: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    brand: Mapped[str] = mapped_column(String(255), nullable=False)
    category_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("categories.id"), nullable=False)
    sub_category: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    segment: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    size: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    unit_cost: Mapped[float] = mapped_column(Float, nullable=False)
    retail_price: Mapped[float] = mapped_column(Float, nullable=False)
    margin_pct: Mapped[float] = mapped_column(Float, nullable=False)
    lifecycle_stage: Mapped[LifecycleStage] = mapped_column(Enum(LifecycleStage), default=LifecycleStage.MATURITY)
    weekly_velocity: Mapped[float] = mapped_column(Float, default=0.0)
    annual_units: Mapped[int] = mapped_column(Integer, default=0)
    annual_revenue: Mapped[float] = mapped_column(Float, default=0.0)
    price_elasticity: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_kvi: Mapped[bool] = mapped_column(Boolean, default=False)
    is_private_label: Mapped[bool] = mapped_column(Boolean, default=False)
    shelf_height_inches: Mapped[float] = mapped_column(Float, default=10.0)
    shelf_width_inches: Mapped[float] = mapped_column(Float, default=3.0)
    shelf_depth_inches: Mapped[float] = mapped_column(Float, default=6.0)
    attributes: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    category: Mapped["Category"] = relationship(back_populates="products", lazy="selectin")
    price_rules: Mapped[list["PriceRule"]] = relationship(back_populates="product", lazy="selectin")
    markdowns: Mapped[list["Markdown"]] = relationship(back_populates="product", lazy="selectin")

    __table_args__ = (
        Index("ix_products_brand", "brand"),
        Index("ix_products_category", "category_id"),
        Index("ix_products_lifecycle", "lifecycle_stage"),
    )


# ---------------------------------------------------------------------------
# Assortment Plan
# ---------------------------------------------------------------------------

class AssortmentPlan(Base):
    __tablename__ = "assortment_plans"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("categories.id"), nullable=False)
    cluster_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("store_clusters.id"), nullable=True)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    total_skus: Mapped[int] = mapped_column(Integer, default=0)
    breadth: Mapped[int] = mapped_column(Integer, default=0)
    depth: Mapped[float] = mapped_column(Float, default=0.0)
    target_sales: Mapped[float] = mapped_column(Float, default=0.0)
    target_margin_pct: Mapped[float] = mapped_column(Float, default=0.0)
    sku_list: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    new_items: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    deletions: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    localization_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="draft")
    approved_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    category: Mapped["Category"] = relationship(back_populates="assortment_plans", lazy="selectin")
    cluster: Mapped[Optional["StoreCluster"]] = relationship(back_populates="assortment_plans", lazy="selectin")

    __table_args__ = (
        Index("ix_assortment_category_cluster", "category_id", "cluster_id"),
        Index("ix_assortment_status", "status"),
    )


# ---------------------------------------------------------------------------
# Price Rules
# ---------------------------------------------------------------------------

class PriceRule(Base):
    __tablename__ = "price_rules"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("products.id"), nullable=False)
    price_zone: Mapped[str] = mapped_column(String(50), default="standard")
    base_price: Mapped[float] = mapped_column(Float, nullable=False)
    optimized_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    competitive_index: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    price_tier: Mapped[str] = mapped_column(String(20), default="better")
    promo_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    promo_start: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    promo_end: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    elasticity_estimate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cross_elasticities: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    recommendation_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    product: Mapped["Product"] = relationship(back_populates="price_rules", lazy="selectin")

    __table_args__ = (
        UniqueConstraint("product_id", "price_zone", name="uq_price_product_zone"),
        Index("ix_price_rules_zone", "price_zone"),
    )


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------

class Markdown(Base):
    __tablename__ = "markdowns"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("products.id"), nullable=False)
    original_price: Mapped[float] = mapped_column(Float, nullable=False)
    current_price: Mapped[float] = mapped_column(Float, nullable=False)
    markdown_pct: Mapped[float] = mapped_column(Float, nullable=False)
    markdown_number: Mapped[int] = mapped_column(Integer, default=1)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    season_exit_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    current_inventory_units: Mapped[int] = mapped_column(Integer, default=0)
    sell_through_pct: Mapped[float] = mapped_column(Float, default=0.0)
    target_sell_through_pct: Mapped[float] = mapped_column(Float, default=80.0)
    weeks_of_supply: Mapped[float] = mapped_column(Float, default=0.0)
    gmroi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status: Mapped[MarkdownStatus] = mapped_column(Enum(MarkdownStatus), default=MarkdownStatus.PLANNED)
    schedule_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    aging_analysis: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    product: Mapped["Product"] = relationship(back_populates="markdowns", lazy="selectin")

    __table_args__ = (
        Index("ix_markdowns_product", "product_id"),
        Index("ix_markdowns_status", "status"),
        Index("ix_markdowns_dates", "start_date", "end_date"),
    )


# ---------------------------------------------------------------------------
# Planogram
# ---------------------------------------------------------------------------

class Planogram(Base):
    __tablename__ = "planograms"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    store_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("stores.id"), nullable=False)
    category_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("categories.id"), nullable=False)
    fixture_type: Mapped[FixtureType] = mapped_column(Enum(FixtureType), default=FixtureType.GONDOLA)
    total_linear_feet: Mapped[float] = mapped_column(Float, default=4.0)
    num_shelves: Mapped[int] = mapped_column(Integer, default=5)
    shelf_height_inches: Mapped[float] = mapped_column(Float, default=12.0)
    shelf_depth_inches: Mapped[float] = mapped_column(Float, default=18.0)
    product_placements: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    adjacency_rules: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    blocking_strategy: Mapped[str] = mapped_column(String(50), default="vertical")
    sales_per_linear_foot: Mapped[float] = mapped_column(Float, default=0.0)
    profit_per_cubic_foot: Mapped[float] = mapped_column(Float, default=0.0)
    space_to_sales_index: Mapped[float] = mapped_column(Float, default=1.0)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="draft")
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    store: Mapped["Store"] = relationship(back_populates="planograms", lazy="selectin")

    __table_args__ = (
        Index("ix_planograms_store_category", "store_id", "category_id"),
        Index("ix_planograms_status", "status"),
    )


# ---------------------------------------------------------------------------
# Audit Log
# ---------------------------------------------------------------------------

class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    action: Mapped[AuditAction] = mapped_column(Enum(AuditAction), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(100), nullable=False)
    details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="audit_entries", lazy="selectin")

    __table_args__ = (
        Index("ix_audit_user", "user_id"),
        Index("ix_audit_entity", "entity_type", "entity_id"),
        Index("ix_audit_created", "created_at"),
    )
