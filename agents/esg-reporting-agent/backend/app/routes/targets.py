"""Target setting and progress tracking routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, get_current_user, require_officer_or_admin
from ..database import get_session
from ..models import AuditAction, ESGCategory, Target, TargetStatus
from ..schemas import TargetCreate, TargetProgressResponse, TargetResponse, TargetUpdate
from ..services.audit_service import AuditService
from ..services.target_tracker import TargetTracker

router = APIRouter(prefix="/targets", tags=["targets"])
audit = AuditService()


@router.post("", response_model=TargetResponse, status_code=status.HTTP_201_CREATED)
async def create_target(
    body: TargetCreate,
    user: CurrentUser = Depends(require_officer_or_admin),
    session: AsyncSession = Depends(get_session),
):
    """Create a new ESG target."""
    tracker = TargetTracker()

    progress = 0.0
    target_status = TargetStatus.ON_TRACK
    if body.current_value is not None:
        progress = tracker.calculate_progress(
            body.base_year, body.base_value, body.target_year,
            body.target_value, body.current_value,
        )

    target = Target(
        id=uuid.uuid4(),
        organization_id=user.org_id,
        name=body.name,
        category=body.category,
        metric_name=body.metric_name,
        base_year=body.base_year,
        base_value=body.base_value,
        target_year=body.target_year,
        target_value=body.target_value,
        current_value=body.current_value,
        unit=body.unit,
        target_type=body.target_type,
        sbti_aligned=body.sbti_aligned,
        pathway=body.pathway,
        status=target_status,
        progress_pct=progress,
        notes=body.notes,
    )
    session.add(target)
    await session.flush()
    await audit.log_action(
        session, AuditAction.CREATE, "target", target.id,
        user.user_id, {"name": body.name},
    )
    return target


@router.get("", response_model=list[TargetResponse])
async def list_targets(
    category: Optional[ESGCategory] = None,
    target_status: Optional[TargetStatus] = None,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List ESG targets with optional filtering."""
    query = select(Target).where(Target.organization_id == user.org_id)
    if category:
        query = query.where(Target.category == category)
    if target_status:
        query = query.where(Target.status == target_status)
    result = await session.execute(query)
    return list(result.scalars().all())


@router.get("/{target_id}", response_model=TargetResponse)
async def get_target(
    target_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get a single target by ID."""
    target = await session.get(Target, target_id)
    if not target or target.organization_id != user.org_id:
        raise HTTPException(status_code=404, detail="Target not found")
    return target


@router.patch("/{target_id}", response_model=TargetResponse)
async def update_target(
    target_id: uuid.UUID,
    body: TargetUpdate,
    user: CurrentUser = Depends(require_officer_or_admin),
    session: AsyncSession = Depends(get_session),
):
    """Update target progress."""
    target = await session.get(Target, target_id)
    if not target or target.organization_id != user.org_id:
        raise HTTPException(status_code=404, detail="Target not found")

    if body.current_value is not None:
        target.current_value = body.current_value
        tracker = TargetTracker()
        target.progress_pct = tracker.calculate_progress(
            target.base_year, target.base_value, target.target_year,
            target.target_value, body.current_value,
        )
    if body.status is not None:
        target.status = body.status
    if body.notes is not None:
        target.notes = body.notes

    target.updated_at = datetime.now(timezone.utc)
    await session.flush()
    await audit.log_action(
        session, AuditAction.UPDATE, "target", target_id, user.user_id,
        {"current_value": body.current_value},
    )
    return target


@router.get("/{target_id}/progress", response_model=TargetProgressResponse)
async def get_target_progress(
    target_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get detailed progress analysis for a target."""
    target = await session.get(Target, target_id)
    if not target or target.organization_id != user.org_id:
        raise HTTPException(status_code=404, detail="Target not found")

    tracker = TargetTracker()
    analysis = tracker.analyze_target(
        target_name=target.name,
        base_year=target.base_year,
        base_value=target.base_value,
        target_year=target.target_year,
        target_value=target.target_value,
        current_value=target.current_value or target.base_value,
        target_type=target.target_type,
        unit=target.unit,
        sbti_aligned=target.sbti_aligned,
        pathway=target.pathway,
    )
    return TargetProgressResponse(
        target_id=target.id,
        name=target.name,
        progress_pct=analysis.progress_pct,
        status=TargetStatus(analysis.status),
        years_remaining=analysis.years_remaining,
        required_annual_reduction=analysis.required_annual_reduction,
        actual_annual_reduction=analysis.actual_annual_reduction,
        on_trajectory=analysis.on_trajectory,
        carbon_budget_remaining=analysis.carbon_budget_remaining,
    )


@router.post("/{target_id}/validate-sbti")
async def validate_sbti_alignment(
    target_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Validate whether a target meets SBTi criteria."""
    target = await session.get(Target, target_id)
    if not target or target.organization_id != user.org_id:
        raise HTTPException(status_code=404, detail="Target not found")

    tracker = TargetTracker()
    validation = tracker.validate_sbti_alignment(
        base_year=target.base_year,
        base_value=target.base_value,
        target_year=target.target_year,
        target_value=target.target_value,
        pathway=target.pathway or "1.5C",
    )
    return validation


@router.delete("/{target_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_target(
    target_id: uuid.UUID,
    user: CurrentUser = Depends(require_officer_or_admin),
    session: AsyncSession = Depends(get_session),
):
    """Delete a target."""
    target = await session.get(Target, target_id)
    if not target or target.organization_id != user.org_id:
        raise HTTPException(status_code=404, detail="Target not found")
    await session.delete(target)
    await audit.log_action(
        session, AuditAction.DELETE, "target", target_id, user.user_id,
    )
