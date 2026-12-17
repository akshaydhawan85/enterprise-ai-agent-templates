"""Inventory optimization endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_roles
from ..database import get_session
from ..models import DemandHistory, Inventory, Product, UserRole
from ..schemas import InventoryOptRequest, InventoryOptResponse, InventoryOut, UserInfo
from ..services import inventory_optimizer as inv
from ..services.audit_service import log_action

router = APIRouter(prefix="/inventory", tags=["inventory"])


async def _get_demand_series(session: AsyncSession, product_id: str) -> list[float]:
    stmt = (
        select(DemandHistory.quantity)
        .where(DemandHistory.product_id == product_id)
        .order_by(DemandHistory.period_start.asc())
    )
    result = await session.execute(stmt)
    return [row[0] for row in result.all()]


@router.post("/optimize", response_model=InventoryOptResponse)
async def optimize_inventory(
    body: InventoryOptRequest,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(require_roles(UserRole.SUPPLY_PLANNER, UserRole.DEMAND_PLANNER, UserRole.ADMIN)),
):
    """Calculate optimal inventory parameters for a product."""
    product = await session.get(Product, body.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    history = await _get_demand_series(session, body.product_id)
    if len(history) < 2:
        raise HTTPException(status_code=400, detail="Insufficient demand history")

    lead_time = body.lead_time_days or product.lead_time_days
    review_period = body.review_period_days or 7

    # Get or create inventory record
    inv_record = await session.execute(
        select(Inventory).where(Inventory.product_id == body.product_id)
    )
    inv_obj = inv_record.scalar_one_or_none()

    params = inv.optimize(
        demand_history=history,
        lead_time_days=lead_time,
        review_period_days=review_period,
        service_level=body.service_level,
        unit_cost=product.unit_cost,
        on_hand=inv_obj.on_hand if inv_obj else 0,
        in_transit=inv_obj.in_transit if inv_obj else 0,
    )

    # Persist
    if inv_obj:
        inv_obj.safety_stock = params.safety_stock
        inv_obj.reorder_point = params.reorder_point
        inv_obj.reorder_quantity = params.reorder_quantity
        inv_obj.service_level = params.cycle_service_level
        inv_obj.days_of_supply = params.days_of_supply
    else:
        inv_obj = Inventory(
            product_id=body.product_id,
            safety_stock=params.safety_stock,
            reorder_point=params.reorder_point,
            reorder_quantity=params.reorder_quantity,
            service_level=params.cycle_service_level,
            days_of_supply=params.days_of_supply,
        )
        session.add(inv_obj)

    # Update product classification
    product.abc_class = params.abc_class
    product.xyz_class = params.xyz_class

    await session.commit()

    await log_action(session, user=user.username, role=user.role, action="optimize_inventory",
                     resource_type="inventory", resource_id=body.product_id,
                     detail=f"SS={params.safety_stock}, ROP={params.reorder_point}, SL={params.cycle_service_level}")

    return InventoryOptResponse(
        product_id=body.product_id,
        safety_stock=params.safety_stock,
        reorder_point=params.reorder_point,
        reorder_quantity=params.reorder_quantity,
        days_of_supply=params.days_of_supply,
        service_level=params.cycle_service_level,
        fill_rate=params.fill_rate,
        abc_class=params.abc_class,
        xyz_class=params.xyz_class,
        annual_holding_cost=params.annual_holding_cost,
        annual_ordering_cost=params.annual_ordering_cost,
        total_annual_cost=params.total_annual_cost,
    )


@router.get("/{product_id}", response_model=InventoryOut)
async def get_inventory(
    product_id: str,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(get_current_user),
):
    """Get current inventory status for a product."""
    result = await session.execute(
        select(Inventory).where(Inventory.product_id == product_id)
    )
    inv_obj = result.scalar_one_or_none()
    if not inv_obj:
        raise HTTPException(status_code=404, detail="No inventory record found")
    return inv_obj


@router.get("", response_model=list[InventoryOut])
async def list_inventory(
    limit: int = 100,
    offset: int = 0,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(get_current_user),
):
    """List all inventory records."""
    result = await session.execute(
        select(Inventory).offset(offset).limit(limit)
    )
    return list(result.scalars().all())


@router.post("/{product_id}/update-stock")
async def update_stock(
    product_id: str,
    on_hand: float | None = None,
    in_transit: float | None = None,
    on_order: float | None = None,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(require_roles(UserRole.SUPPLY_PLANNER, UserRole.ADMIN)),
):
    """Update physical inventory counts."""
    result = await session.execute(
        select(Inventory).where(Inventory.product_id == product_id)
    )
    inv_obj = result.scalar_one_or_none()
    if not inv_obj:
        raise HTTPException(status_code=404, detail="No inventory record found")

    if on_hand is not None:
        inv_obj.on_hand = on_hand
    if in_transit is not None:
        inv_obj.in_transit = in_transit
    if on_order is not None:
        inv_obj.on_order = on_order

    await session.commit()

    await log_action(session, user=user.username, role=user.role, action="update_stock",
                     resource_type="inventory", resource_id=product_id,
                     detail=f"on_hand={on_hand}, in_transit={in_transit}, on_order={on_order}")

    return {"status": "ok", "product_id": product_id}
