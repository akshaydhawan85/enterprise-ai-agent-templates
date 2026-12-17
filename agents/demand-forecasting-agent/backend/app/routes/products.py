"""Product master data management routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_roles
from ..database import get_session
from ..models import DemandHistory, Product, UserRole
from ..schemas import (
    DemandHistoryCreate,
    DemandHistoryOut,
    ProductCreate,
    ProductOut,
    ProductUpdate,
    UserInfo,
)
from ..services.audit_service import log_action

router = APIRouter(prefix="/products", tags=["products"])


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
async def create_product(
    body: ProductCreate,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(require_roles(UserRole.DEMAND_PLANNER, UserRole.ADMIN)),
):
    """Create a new product."""
    existing = await session.execute(select(Product).where(Product.sku == body.sku))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail=f"SKU '{body.sku}' already exists")

    product = Product(**body.model_dump())
    session.add(product)
    await session.commit()
    await session.refresh(product)

    await log_action(session, user=user.username, role=user.role, action="create",
                     resource_type="product", resource_id=product.id,
                     detail=f"Created product {product.sku}")
    return product


@router.get("", response_model=list[ProductOut])
async def list_products(
    category: str | None = None,
    division: str | None = None,
    active_only: bool = True,
    limit: int = 100,
    offset: int = 0,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(get_current_user),
):
    """List products with optional filters."""
    stmt = select(Product)
    if category:
        stmt = stmt.where(Product.category == category)
    if division:
        stmt = stmt.where(Product.division == division)
    if active_only:
        stmt = stmt.where(Product.is_active == True)
    stmt = stmt.offset(offset).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())


@router.get("/{product_id}", response_model=ProductOut)
async def get_product(
    product_id: str,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(get_current_user),
):
    """Get a product by ID."""
    product = await session.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.patch("/{product_id}", response_model=ProductOut)
async def update_product(
    product_id: str,
    body: ProductUpdate,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(require_roles(UserRole.DEMAND_PLANNER, UserRole.ADMIN)),
):
    """Update product fields."""
    product = await session.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    updates = body.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(product, k, v)
    await session.commit()
    await session.refresh(product)

    await log_action(session, user=user.username, role=user.role, action="update",
                     resource_type="product", resource_id=product.id,
                     detail=f"Updated fields: {list(updates.keys())}")
    return product


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: str,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(require_roles(UserRole.ADMIN)),
):
    """Soft-delete (deactivate) a product."""
    product = await session.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    product.is_active = False
    await session.commit()

    await log_action(session, user=user.username, role=user.role, action="delete",
                     resource_type="product", resource_id=product.id,
                     detail=f"Deactivated product {product.sku}")


# ── Demand History ───────────────────────────────────────────────────────

@router.post("/{product_id}/demand", response_model=DemandHistoryOut, status_code=201)
async def add_demand_record(
    product_id: str,
    body: DemandHistoryCreate,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(require_roles(UserRole.DEMAND_PLANNER, UserRole.ADMIN)),
):
    """Add a demand history record for a product."""
    product = await session.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    record = DemandHistory(product_id=product_id, **body.model_dump(exclude={"product_id"}))
    session.add(record)
    await session.commit()
    await session.refresh(record)
    return record


@router.get("/{product_id}/demand", response_model=list[DemandHistoryOut])
async def get_demand_history(
    product_id: str,
    limit: int = 120,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(get_current_user),
):
    """Retrieve demand history for a product."""
    stmt = (
        select(DemandHistory)
        .where(DemandHistory.product_id == product_id)
        .order_by(DemandHistory.period_start.asc())
        .limit(limit)
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())
