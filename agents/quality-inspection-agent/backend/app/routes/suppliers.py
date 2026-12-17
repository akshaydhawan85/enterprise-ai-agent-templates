"""Supplier quality scorecard API routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_supplier_quality
from ..database import get_db
from ..models import Supplier, SupplierScoreHistory, User
from ..schemas import SupplierCreate, SupplierOut, SupplierUpdate, SupplierScoreHistoryOut
from ..services.supplier_scorer import calculate_composite_score, classify_supplier
from ..services.audit_service import log_action

router = APIRouter(prefix="/suppliers", tags=["Suppliers"])


@router.post("/", response_model=SupplierOut, status_code=status.HTTP_201_CREATED)
async def create_supplier(
    data: SupplierCreate,
    user: Annotated[User, Depends(require_supplier_quality)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    supplier = Supplier(
        supplier_code=data.supplier_code,
        name=data.name,
        contact_email=data.contact_email,
        contact_phone=data.contact_phone,
    )
    db.add(supplier)
    await db.flush()
    await log_action(db, "create", "supplier", supplier.id, user.id, {"code": data.supplier_code})
    return supplier


@router.get("/", response_model=list[SupplierOut])
async def list_suppliers(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    classification: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
):
    query = select(Supplier).where(Supplier.is_active == True).order_by(Supplier.name)
    if classification:
        query = query.where(Supplier.classification == classification)
    query = query.offset(offset).limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


@router.get("/{supplier_id}", response_model=SupplierOut)
async def get_supplier(
    supplier_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(Supplier).where(Supplier.id == supplier_id))
    supplier = result.scalar_one_or_none()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")
    return supplier


@router.patch("/{supplier_id}", response_model=SupplierOut)
async def update_supplier(
    supplier_id: str,
    data: SupplierUpdate,
    user: Annotated[User, Depends(require_supplier_quality)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(Supplier).where(Supplier.id == supplier_id))
    supplier = result.scalar_one_or_none()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")

    update_data = data.model_dump(exclude_none=True)
    for field, value in update_data.items():
        setattr(supplier, field, value)
    await db.flush()
    await log_action(db, "update", "supplier", supplier_id, user.id, update_data)
    return supplier


@router.post("/{supplier_id}/recalculate-score", response_model=SupplierOut)
async def recalculate_score(
    supplier_id: str,
    user: Annotated[User, Depends(require_supplier_quality)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Recalculate composite score for a supplier based on current metrics."""
    result = await db.execute(select(Supplier).where(Supplier.id == supplier_id))
    supplier = result.scalar_one_or_none()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")

    score_data = calculate_composite_score(
        quality_ppm=supplier.quality_ppm,
        on_time_delivery=supplier.on_time_delivery,
        capa_responsiveness_days=supplier.capa_responsiveness_days,
        audit_score=supplier.audit_score,
    )

    supplier.composite_score = score_data["composite_score"]
    supplier.classification = score_data["classification"]
    await db.flush()
    await log_action(db, "recalculate_score", "supplier", supplier_id, user.id, score_data)
    return supplier


@router.get("/{supplier_id}/history", response_model=list[SupplierScoreHistoryOut])
async def get_score_history(
    supplier_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(
        select(SupplierScoreHistory)
        .where(SupplierScoreHistory.supplier_id == supplier_id)
        .order_by(SupplierScoreHistory.period)
    )
    return list(result.scalars().all())


@router.get("/rankings/all")
async def supplier_rankings(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Get all suppliers ranked by composite score."""
    result = await db.execute(
        select(Supplier)
        .where(Supplier.is_active == True)
        .order_by(Supplier.composite_score.desc())
    )
    suppliers = list(result.scalars().all())

    rankings = []
    for i, s in enumerate(suppliers):
        rankings.append({
            "rank": i + 1,
            "supplier_code": s.supplier_code,
            "name": s.name,
            "composite_score": s.composite_score,
            "classification": s.classification.value if hasattr(s.classification, 'value') else s.classification,
            "quality_ppm": s.quality_ppm,
            "on_time_delivery": s.on_time_delivery,
        })

    return {"rankings": rankings, "total": len(rankings)}
