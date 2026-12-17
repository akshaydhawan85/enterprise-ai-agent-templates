"""Campaign management and optimization routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import PermissionChecker, require_campaign, require_any_role
from app.database import get_db
from app.models import (
    AuditAction,
    Campaign,
    CampaignStatus,
    CampaignTarget,
    User,
)
from app.schemas import (
    CampaignCreate,
    CampaignResponse,
    CampaignROIResponse,
    CampaignUpdate,
    PaginatedResponse,
)
from app.services.audit_service import AuditService
from app.services.campaign_optimizer import CampaignOptimizer

router = APIRouter(prefix="/campaigns", tags=["campaigns"])


@router.get("", response_model=PaginatedResponse)
async def list_campaigns(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: str = Query(None),
    channel: str = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """List campaigns with optional status/channel filtering."""
    stmt = select(Campaign)
    if status:
        stmt = stmt.where(Campaign.status == CampaignStatus(status))
    if channel:
        stmt = stmt.where(Campaign.channel == channel)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    count_result = await db.execute(count_stmt)
    total = count_result.scalar() or 0

    offset = (page - 1) * page_size
    stmt = stmt.order_by(Campaign.created_at.desc()).offset(offset).limit(page_size)
    result = await db.execute(stmt)
    campaigns = result.scalars().all()

    return PaginatedResponse(
        items=[CampaignResponse.model_validate(c) for c in campaigns],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, (total + page_size - 1) // page_size),
    )


@router.get("/{campaign_id}", response_model=CampaignResponse)
async def get_campaign(
    campaign_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Get a campaign by ID."""
    result = await db.execute(select(Campaign).where(Campaign.id == campaign_id))
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return CampaignResponse.model_validate(campaign)


@router.post("", response_model=CampaignResponse, status_code=201)
async def create_campaign(
    body: CampaignCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("campaigns", "write")),
):
    """Create a new campaign."""
    campaign = Campaign(
        name=body.name,
        description=body.description,
        channel=body.channel,
        segment_id=body.segment_id,
        budget=body.budget,
        start_date=body.start_date,
        end_date=body.end_date,
        control_pct=body.control_pct,
        offer_type=body.offer_type,
        offer_value=body.offer_value,
        frequency_cap_weekly=body.frequency_cap_weekly,
        config=body.config or {},
    )
    db.add(campaign)
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        action=AuditAction.create,
        resource_type="campaign",
        resource_id=str(campaign.id),
        user_id=str(user.id),
    )
    return CampaignResponse.model_validate(campaign)


@router.patch("/{campaign_id}", response_model=CampaignResponse)
async def update_campaign(
    campaign_id: uuid.UUID,
    body: CampaignUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("campaigns", "write")),
):
    """Update campaign fields."""
    result = await db.execute(select(Campaign).where(Campaign.id == campaign_id))
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    update_data = body.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        if key == "status":
            value = CampaignStatus(value)
        setattr(campaign, key, value)
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        action=AuditAction.update,
        resource_type="campaign",
        resource_id=str(campaign.id),
        user_id=str(user.id),
        details={"updated_fields": list(update_data.keys())},
    )
    return CampaignResponse.model_validate(campaign)


@router.post("/{campaign_id}/launch")
async def launch_campaign(
    campaign_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("campaigns", "write")),
):
    """Launch a campaign (set status to active)."""
    result = await db.execute(select(Campaign).where(Campaign.id == campaign_id))
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    if campaign.status not in (CampaignStatus.draft, CampaignStatus.scheduled):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot launch campaign in '{campaign.status.value}' status",
        )

    campaign.status = CampaignStatus.active
    campaign.start_date = campaign.start_date or datetime.now(timezone.utc)
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        action=AuditAction.campaign_launch,
        resource_type="campaign",
        resource_id=str(campaign.id),
        user_id=str(user.id),
    )
    return {"message": "Campaign launched", "campaign_id": str(campaign.id)}


@router.post("/{campaign_id}/pause")
async def pause_campaign(
    campaign_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("campaigns", "write")),
):
    """Pause an active campaign."""
    result = await db.execute(select(Campaign).where(Campaign.id == campaign_id))
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    if campaign.status != CampaignStatus.active:
        raise HTTPException(status_code=400, detail="Only active campaigns can be paused")

    campaign.status = CampaignStatus.paused
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        action=AuditAction.campaign_pause,
        resource_type="campaign",
        resource_id=str(campaign.id),
        user_id=str(user.id),
    )
    return {"message": "Campaign paused", "campaign_id": str(campaign.id)}


@router.post("/{campaign_id}/build-audience")
async def build_campaign_audience(
    campaign_id: uuid.UUID,
    segment_id: uuid.UUID = Query(None),
    min_clv: float = Query(None),
    max_churn_score: float = Query(None),
    min_churn_score: float = Query(None),
    exclude_recent_purchasers_days: int = Query(0),
    exclude_recent_contacts_days: int = Query(7),
    max_audience_size: int = Query(10000),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("campaigns", "write")),
):
    """Build target audience for a campaign with filtering and suppression."""
    optimizer = CampaignOptimizer(db)
    return await optimizer.build_target_audience(
        campaign_id=campaign_id,
        segment_id=segment_id,
        min_clv=min_clv,
        max_churn_score=max_churn_score,
        min_churn_score=min_churn_score,
        exclude_recent_purchasers_days=exclude_recent_purchasers_days,
        exclude_recent_contacts_days=exclude_recent_contacts_days,
        max_audience_size=max_audience_size,
    )


@router.get("/{campaign_id}/roi")
async def get_campaign_roi(
    campaign_id: uuid.UUID,
    attribution_model: str = Query("last_touch"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Get campaign ROI with attribution model."""
    optimizer = CampaignOptimizer(db)
    return await optimizer.measure_campaign_roi(
        campaign_id=campaign_id, attribution_model=attribution_model
    )


@router.get("/{campaign_id}/uplift")
async def get_campaign_uplift(
    campaign_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Get campaign uplift analysis (treatment vs control)."""
    optimizer = CampaignOptimizer(db)
    return await optimizer.estimate_uplift(campaign_id=campaign_id)


@router.get("/tools/sample-size")
async def calculate_sample_size(
    baseline_rate: float = Query(0.05),
    minimum_detectable_effect: float = Query(0.02),
    confidence_level: float = Query(0.95),
    power: float = Query(0.80),
    user: User = Depends(require_any_role),
):
    """Calculate minimum A/B test sample size."""
    from app.services.campaign_optimizer import CampaignOptimizer

    # CampaignOptimizer.calculate_sample_size is sync
    optimizer_cls = CampaignOptimizer
    return optimizer_cls.calculate_sample_size(
        None,
        baseline_rate=baseline_rate,
        minimum_detectable_effect=minimum_detectable_effect,
        confidence_level=confidence_level,
        power=power,
    )


@router.delete("/{campaign_id}", status_code=204)
async def delete_campaign(
    campaign_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("campaigns", "delete")),
):
    """Cancel a campaign."""
    result = await db.execute(select(Campaign).where(Campaign.id == campaign_id))
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    campaign.status = CampaignStatus.cancelled
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        action=AuditAction.delete,
        resource_type="campaign",
        resource_id=str(campaign.id),
        user_id=str(user.id),
    )
