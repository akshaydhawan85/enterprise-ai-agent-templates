"""Purchase order lifecycle routes."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_role
from app.database import get_db
from app.models import PurchaseOrder, POStatus, User, UserRole
from app.schemas import POCreate, POResponse
from app.services.audit_service import log_action

router = APIRouter(prefix="/orders", tags=["Purchase Orders"])


def _generate_po_number() -> str:
    return f"PO-{uuid.uuid4().hex[:8].upper()}"


@router.get("/", response_model=list[POResponse])
async def list_orders(
    status_filter: str | None = None,
    vendor_id: str | None = None,
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List purchase orders."""
    query = select(PurchaseOrder)
    if status_filter:
        query = query.where(PurchaseOrder.status == status_filter)
    if vendor_id:
        query = query.where(PurchaseOrder.vendor_id == vendor_id)
    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


@router.get("/{po_id}", response_model=POResponse)
async def get_order(
    po_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a purchase order by ID."""
    result = await db.execute(select(PurchaseOrder).where(PurchaseOrder.id == po_id))
    po = result.scalar_one_or_none()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    return po


@router.post("/", response_model=POResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    body: POCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.BUYER, UserRole.CATEGORY_MANAGER, UserRole.CPO, UserRole.ADMIN)),
):
    """Create a new purchase order."""
    line_items_json = json.dumps([item.model_dump() for item in body.line_items])
    subtotal = sum(item.total for item in body.line_items)
    tax = subtotal * 0.0  # Tax calculation would be configurable
    total = subtotal + tax

    po = PurchaseOrder(
        po_number=_generate_po_number(),
        vendor_id=body.vendor_id,
        contract_id=body.contract_id,
        line_items=line_items_json,
        subtotal=subtotal,
        tax_amount=tax,
        shipping_cost=0.0,
        total_amount=total,
        currency=body.currency,
        payment_terms=body.payment_terms,
        delivery_date=body.delivery_date,
        shipping_method=body.shipping_method,
        incoterms=body.incoterms,
        category=body.category,
        business_unit=body.business_unit,
        cost_center=body.cost_center,
        project_code=body.project_code,
        created_by=current_user.id,
    )
    db.add(po)
    await db.flush()
    await log_action(db, "create", "purchase_order", po.id, current_user.id, {
        "po_number": po.po_number, "total": total,
    })
    return po


@router.post("/{po_id}/approve", response_model=POResponse)
async def approve_order(
    po_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CATEGORY_MANAGER, UserRole.CPO, UserRole.ADMIN)),
):
    """Approve a purchase order."""
    result = await db.execute(select(PurchaseOrder).where(PurchaseOrder.id == po_id))
    po = result.scalar_one_or_none()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    if po.status not in (POStatus.DRAFT, POStatus.PENDING_APPROVAL):
        raise HTTPException(status_code=400, detail=f"Cannot approve PO in status '{po.status.value}'")

    po.status = POStatus.APPROVED
    po.approved_by = current_user.id
    po.approved_at = datetime.now(timezone.utc)
    await db.flush()
    await log_action(db, "approve", "purchase_order", po_id, current_user.id)
    return po


@router.post("/{po_id}/send", response_model=POResponse)
async def send_order(
    po_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.BUYER, UserRole.CATEGORY_MANAGER, UserRole.CPO, UserRole.ADMIN)),
):
    """Send an approved PO to the vendor."""
    result = await db.execute(select(PurchaseOrder).where(PurchaseOrder.id == po_id))
    po = result.scalar_one_or_none()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    if po.status != POStatus.APPROVED:
        raise HTTPException(status_code=400, detail="PO must be approved before sending")

    po.status = POStatus.SENT
    await db.flush()
    await log_action(db, "send", "purchase_order", po_id, current_user.id)
    return po


@router.post("/{po_id}/receive", response_model=POResponse)
async def receive_order(
    po_id: str,
    partial: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.BUYER, UserRole.REQUISITIONER, UserRole.CATEGORY_MANAGER, UserRole.CPO, UserRole.ADMIN)),
):
    """Mark a PO as received (full or partial)."""
    result = await db.execute(select(PurchaseOrder).where(PurchaseOrder.id == po_id))
    po = result.scalar_one_or_none()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    if po.status not in (POStatus.SENT, POStatus.ACKNOWLEDGED, POStatus.PARTIALLY_RECEIVED):
        raise HTTPException(status_code=400, detail=f"Cannot receive PO in status '{po.status.value}'")

    po.status = POStatus.PARTIALLY_RECEIVED if partial else POStatus.RECEIVED
    await db.flush()
    await log_action(db, "receive", "purchase_order", po_id, current_user.id, {"partial": partial})
    return po


@router.post("/{po_id}/cancel", response_model=POResponse)
async def cancel_order(
    po_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CATEGORY_MANAGER, UserRole.CPO, UserRole.ADMIN)),
):
    """Cancel a purchase order."""
    result = await db.execute(select(PurchaseOrder).where(PurchaseOrder.id == po_id))
    po = result.scalar_one_or_none()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    if po.status in (POStatus.RECEIVED, POStatus.CLOSED):
        raise HTTPException(status_code=400, detail=f"Cannot cancel PO in status '{po.status.value}'")

    po.status = POStatus.CANCELLED
    await db.flush()
    await log_action(db, "cancel", "purchase_order", po_id, current_user.id)
    return po
