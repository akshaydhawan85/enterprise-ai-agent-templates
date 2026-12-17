"""SQLAlchemy async ORM models for the demand-forecasting domain."""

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
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .database import Base


# ── Helpers ──────────────────────────────────────────────────────────────
def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.utcnow()


# ── Enums ────────────────────────────────────────────────────────────────
class HierarchyLevel(str, enum.Enum):
    SKU = "sku"
    CATEGORY = "category"
    DIVISION = "division"
    COMPANY = "company"


class ForecastMethod(str, enum.Enum):
    SMA = "sma"
    EMA = "ema"
    HOLT = "holt"
    HOLT_WINTERS_ADD = "holt_winters_additive"
    HOLT_WINTERS_MUL = "holt_winters_multiplicative"
    CROSTON = "croston"
    AUTO = "auto"


class ForecastStatus(str, enum.Enum):
    DRAFT = "draft"
    REVIEWED = "reviewed"
    CONSENSUS = "consensus"
    APPROVED = "approved"
    RELEASED = "released"


class PromotionType(str, enum.Enum):
    PRICE_DISCOUNT = "price_discount"
    BOGO = "bogo"
    DISPLAY = "display"
    FEATURE_AD = "feature_ad"
    BUNDLING = "bundling"


class ABCClass(str, enum.Enum):
    A = "A"
    B = "B"
    C = "C"


class XYZClass(str, enum.Enum):
    X = "X"
    Y = "Y"
    Z = "Z"


class UserRole(str, enum.Enum):
    DEMAND_PLANNER = "demand_planner"
    SUPPLY_PLANNER = "supply_planner"
    SALES = "sales"
    FINANCE = "finance"
    ADMIN = "admin"


# ── Product ──────────────────────────────────────────────────────────────
class Product(Base):
    __tablename__ = "products"

    id: str = Column(String(36), primary_key=True, default=_uuid)
    sku: str = Column(String(64), unique=True, nullable=False, index=True)
    name: str = Column(String(256), nullable=False)
    description: str = Column(Text, default="")
    category: str = Column(String(128), nullable=False, index=True)
    division: str = Column(String(128), nullable=False, index=True)
    unit_cost: float = Column(Float, default=0.0)
    unit_price: float = Column(Float, default=0.0)
    lead_time_days: int = Column(Integer, default=14)
    shelf_life_days: Optional[int] = Column(Integer, nullable=True)
    abc_class: Optional[str] = Column(Enum(ABCClass), nullable=True)
    xyz_class: Optional[str] = Column(Enum(XYZClass), nullable=True)
    is_active: bool = Column(Boolean, default=True)
    created_at: datetime = Column(DateTime, default=_utcnow)
    updated_at: datetime = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    demand_history = relationship("DemandHistory", back_populates="product", cascade="all,delete-orphan")
    forecasts = relationship("Forecast", back_populates="product", cascade="all,delete-orphan")
    inventory = relationship("Inventory", back_populates="product", uselist=False, cascade="all,delete-orphan")
    promotions = relationship("Promotion", back_populates="product", cascade="all,delete-orphan")


# ── Demand History ───────────────────────────────────────────────────────
class DemandHistory(Base):
    __tablename__ = "demand_history"
    __table_args__ = (
        UniqueConstraint("product_id", "period_start", name="uq_demand_product_period"),
        Index("ix_demand_period", "period_start"),
    )

    id: str = Column(String(36), primary_key=True, default=_uuid)
    product_id: str = Column(String(36), ForeignKey("products.id"), nullable=False, index=True)
    period_start: datetime = Column(DateTime, nullable=False)
    quantity: float = Column(Float, nullable=False)
    revenue: float = Column(Float, default=0.0)
    is_promo_period: bool = Column(Boolean, default=False)
    channel: str = Column(String(64), default="all")
    region: str = Column(String(64), default="all")
    created_at: datetime = Column(DateTime, default=_utcnow)

    product = relationship("Product", back_populates="demand_history")


# ── Forecast ─────────────────────────────────────────────────────────────
class Forecast(Base):
    __tablename__ = "forecasts"
    __table_args__ = (
        Index("ix_forecast_product_period", "product_id", "period_start"),
    )

    id: str = Column(String(36), primary_key=True, default=_uuid)
    product_id: str = Column(String(36), ForeignKey("products.id"), nullable=False, index=True)
    period_start: datetime = Column(DateTime, nullable=False)
    quantity: float = Column(Float, nullable=False)
    lower_bound: float = Column(Float, nullable=True)
    upper_bound: float = Column(Float, nullable=True)
    method: str = Column(Enum(ForecastMethod), nullable=False)
    status: str = Column(Enum(ForecastStatus), default=ForecastStatus.DRAFT)
    hierarchy_level: str = Column(Enum(HierarchyLevel), default=HierarchyLevel.SKU)
    version: int = Column(Integer, default=1)
    override_quantity: Optional[float] = Column(Float, nullable=True)
    override_reason: Optional[str] = Column(Text, nullable=True)
    created_by: Optional[str] = Column(String(128), nullable=True)
    created_at: datetime = Column(DateTime, default=_utcnow)

    product = relationship("Product", back_populates="forecasts")


# ── Inventory ────────────────────────────────────────────────────────────
class Inventory(Base):
    __tablename__ = "inventory"

    id: str = Column(String(36), primary_key=True, default=_uuid)
    product_id: str = Column(String(36), ForeignKey("products.id"), unique=True, nullable=False)
    on_hand: float = Column(Float, default=0.0)
    in_transit: float = Column(Float, default=0.0)
    on_order: float = Column(Float, default=0.0)
    safety_stock: float = Column(Float, default=0.0)
    reorder_point: float = Column(Float, default=0.0)
    reorder_quantity: float = Column(Float, default=0.0)
    service_level: float = Column(Float, default=0.95)
    days_of_supply: float = Column(Float, default=0.0)
    last_calculated: datetime = Column(DateTime, default=_utcnow)
    updated_at: datetime = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    product = relationship("Product", back_populates="inventory")


# ── Promotion ────────────────────────────────────────────────────────────
class Promotion(Base):
    __tablename__ = "promotions"

    id: str = Column(String(36), primary_key=True, default=_uuid)
    product_id: str = Column(String(36), ForeignKey("products.id"), nullable=False, index=True)
    name: str = Column(String(256), nullable=False)
    promotion_type: str = Column(Enum(PromotionType), nullable=False)
    start_date: datetime = Column(DateTime, nullable=False)
    end_date: datetime = Column(DateTime, nullable=False)
    discount_pct: float = Column(Float, default=0.0)
    estimated_lift_pct: float = Column(Float, default=0.0)
    actual_lift_pct: Optional[float] = Column(Float, nullable=True)
    cannibalization_pct: float = Column(Float, default=0.0)
    halo_pct: float = Column(Float, default=0.0)
    post_promo_dip_pct: float = Column(Float, default=0.0)
    is_active: bool = Column(Boolean, default=True)
    created_at: datetime = Column(DateTime, default=_utcnow)

    product = relationship("Product", back_populates="promotions")


# ── Audit Log ────────────────────────────────────────────────────────────
class AuditLog(Base):
    __tablename__ = "audit_log"

    id: str = Column(String(36), primary_key=True, default=_uuid)
    timestamp: datetime = Column(DateTime, default=_utcnow, index=True)
    user: str = Column(String(128), nullable=False)
    role: str = Column(String(64), nullable=True)
    action: str = Column(String(64), nullable=False)
    resource_type: str = Column(String(64), nullable=False)
    resource_id: str = Column(String(36), nullable=True)
    detail: str = Column(Text, default="")
    ip_address: str = Column(String(45), default="")
    tool_name: Optional[str] = Column(String(128), nullable=True)
    input_summary: str = Column(Text, default="")
    output_summary: str = Column(Text, default="")
