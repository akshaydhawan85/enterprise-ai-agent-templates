"""Segmentation management routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import PermissionChecker, require_any_role, require_marketing
from app.database import get_db
from app.models import (
    AuditAction,
    Customer,
    Segment,
    SegmentMembership,
    User,
)
from app.schemas import (
    PaginatedResponse,
    SegmentCreate,
    SegmentResponse,
    SegmentationRequest,
    SegmentationResponse,
)
from app.services.audit_service import AuditService
from app.services.segmentation_engine import SegmentationEngine

router = APIRouter(prefix="/segments", tags=["segments"])


@router.get("", response_model=PaginatedResponse)
async def list_segments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    segment_type: str = Query(None),
    is_active: bool = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """List all segments with optional type filtering."""
    stmt = select(Segment)
    if segment_type:
        stmt = stmt.where(Segment.segment_type == segment_type)
    if is_active is not None:
        stmt = stmt.where(Segment.is_active == is_active)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    count_result = await db.execute(count_stmt)
    total = count_result.scalar() or 0

    offset = (page - 1) * page_size
    stmt = stmt.order_by(Segment.customer_count.desc()).offset(offset).limit(page_size)
    result = await db.execute(stmt)
    segments = result.scalars().all()

    return PaginatedResponse(
        items=[SegmentResponse.model_validate(s) for s in segments],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, (total + page_size - 1) // page_size),
    )


@router.get("/{segment_id}", response_model=SegmentResponse)
async def get_segment(
    segment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Get a segment by ID."""
    result = await db.execute(select(Segment).where(Segment.id == segment_id))
    segment = result.scalar_one_or_none()
    if not segment:
        raise HTTPException(status_code=404, detail="Segment not found")
    return SegmentResponse.model_validate(segment)


@router.get("/{segment_id}/customers", response_model=PaginatedResponse)
async def get_segment_customers(
    segment_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """List customers in a segment."""
    from app.schemas import CustomerResponse

    stmt = (
        select(Customer)
        .join(SegmentMembership, Customer.id == SegmentMembership.customer_id)
        .where(SegmentMembership.segment_id == segment_id)
    )

    count_stmt = select(func.count()).select_from(stmt.subquery())
    count_result = await db.execute(count_stmt)
    total = count_result.scalar() or 0

    offset = (page - 1) * page_size
    result = await db.execute(stmt.offset(offset).limit(page_size))
    customers = result.scalars().all()

    return PaginatedResponse(
        items=[CustomerResponse.model_validate(c) for c in customers],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, (total + page_size - 1) // page_size),
    )


@router.post("", response_model=SegmentResponse, status_code=201)
async def create_segment(
    body: SegmentCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("segments", "write")),
):
    """Create a custom segment."""
    segment = Segment(
        name=body.name,
        segment_type=body.segment_type,
        description=body.description,
        criteria=body.criteria or {},
    )
    db.add(segment)
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        action=AuditAction.create,
        resource_type="segment",
        resource_id=str(segment.id),
        user_id=str(user.id),
    )
    return SegmentResponse.model_validate(segment)


@router.post("/run", response_model=SegmentationResponse)
async def run_segmentation(
    body: SegmentationRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("segments", "write")),
):
    """Run automated segmentation (RFM, value_tier, behavioral, cohort)."""
    engine = SegmentationEngine(db)

    if body.segment_type == "rfm":
        result = await engine.run_rfm_segmentation(
            lookback_days=body.lookback_days, num_quantiles=body.num_quantiles
        )
    elif body.segment_type == "value_tier":
        result = await engine.run_value_tier_segmentation(
            lookback_days=body.lookback_days
        )
    elif body.segment_type == "behavioral":
        result = await engine.run_behavioral_segmentation(
            lookback_days=body.lookback_days
        )
    else:
        raise HTTPException(
            status_code=400, detail=f"Unsupported segment type: {body.segment_type}"
        )

    audit = AuditService(db)
    await audit.log(
        action=AuditAction.segment,
        resource_type="segmentation_run",
        user_id=str(user.id),
        details={"segment_type": body.segment_type, "lookback_days": body.lookback_days},
    )

    return SegmentationResponse(
        segments_created=result["segments_created"],
        customers_assigned=result["customers_assigned"],
        segment_summary=result["segment_summary"],
        run_at=datetime.now(timezone.utc),
    )


@router.delete("/{segment_id}", status_code=204)
async def delete_segment(
    segment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("segments", "delete")),
):
    """Deactivate a segment."""
    result = await db.execute(select(Segment).where(Segment.id == segment_id))
    segment = result.scalar_one_or_none()
    if not segment:
        raise HTTPException(status_code=404, detail="Segment not found")

    segment.is_active = False
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        action=AuditAction.delete,
        resource_type="segment",
        resource_id=str(segment.id),
        user_id=str(user.id),
    )
