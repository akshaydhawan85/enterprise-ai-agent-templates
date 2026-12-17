"""RFP creation, distribution, and response management routes."""
from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_role
from app.database import get_db
from app.models import RFP, Proposal, ProposalStatus, RFPStatus, User, UserRole
from app.schemas import (
    ProposalCreate,
    ProposalComparisonRequest,
    ProposalComparisonResponse,
    ProposalResponse,
    RFPCreate,
    RFPResponse,
)
from app.services.audit_service import log_action

router = APIRouter(prefix="/rfps", tags=["RFPs"])


@router.get("/", response_model=list[RFPResponse])
async def list_rfps(
    status_filter: str | None = None,
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all RFPs with optional status filter."""
    query = select(RFP)
    if status_filter:
        query = query.where(RFP.status == status_filter)
    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


@router.get("/{rfp_id}", response_model=RFPResponse)
async def get_rfp(
    rfp_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a single RFP by ID."""
    result = await db.execute(select(RFP).where(RFP.id == rfp_id))
    rfp = result.scalar_one_or_none()
    if not rfp:
        raise HTTPException(status_code=404, detail="RFP not found")
    return rfp


@router.post("/", response_model=RFPResponse, status_code=status.HTTP_201_CREATED)
async def create_rfp(
    body: RFPCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.BUYER, UserRole.CATEGORY_MANAGER, UserRole.CPO, UserRole.ADMIN)),
):
    """Create a new RFP."""
    rfp = RFP(
        title=body.title,
        description=body.description,
        category=body.category,
        business_unit=body.business_unit,
        budget_min=body.budget_min,
        budget_max=body.budget_max,
        currency=body.currency,
        mandatory_requirements=json.dumps(body.mandatory_requirements) if body.mandatory_requirements else None,
        desirable_requirements=json.dumps(body.desirable_requirements) if body.desirable_requirements else None,
        evaluation_criteria=json.dumps(body.evaluation_criteria) if body.evaluation_criteria else None,
        technical_specifications=body.technical_specifications,
        response_deadline=body.response_deadline,
        created_by=current_user.id,
    )
    db.add(rfp)
    await db.flush()
    await log_action(db, "create", "rfp", rfp.id, current_user.id, {"title": body.title})
    return rfp


@router.post("/{rfp_id}/publish", response_model=RFPResponse)
async def publish_rfp(
    rfp_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CATEGORY_MANAGER, UserRole.CPO, UserRole.ADMIN)),
):
    """Publish an RFP, changing status to published."""
    result = await db.execute(select(RFP).where(RFP.id == rfp_id))
    rfp = result.scalar_one_or_none()
    if not rfp:
        raise HTTPException(status_code=404, detail="RFP not found")
    if rfp.status != RFPStatus.DRAFT:
        raise HTTPException(status_code=400, detail=f"Cannot publish RFP in status '{rfp.status.value}'")

    rfp.status = RFPStatus.PUBLISHED
    from datetime import datetime, timezone
    rfp.published_at = datetime.now(timezone.utc)
    await db.flush()
    await log_action(db, "publish", "rfp", rfp_id, current_user.id)
    return rfp


@router.post("/{rfp_id}/proposals", response_model=ProposalResponse, status_code=status.HTTP_201_CREATED)
async def submit_proposal(
    rfp_id: str,
    body: ProposalCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Submit a vendor proposal for an RFP."""
    result = await db.execute(select(RFP).where(RFP.id == rfp_id))
    rfp = result.scalar_one_or_none()
    if not rfp:
        raise HTTPException(status_code=404, detail="RFP not found")
    if rfp.status not in (RFPStatus.PUBLISHED, RFPStatus.RESPONSES_RECEIVED):
        raise HTTPException(status_code=400, detail="RFP is not accepting proposals")

    proposal = Proposal(
        rfp_id=rfp_id,
        vendor_id=body.vendor_id,
        total_price=body.total_price,
        unit_price=body.unit_price,
        currency=body.currency,
        payment_terms=body.payment_terms,
        delivery_timeline_days=body.delivery_timeline_days,
        warranty_months=body.warranty_months,
        volume_discounts=json.dumps(body.volume_discounts) if body.volume_discounts else None,
    )
    db.add(proposal)

    rfp.status = RFPStatus.RESPONSES_RECEIVED
    await db.flush()
    await log_action(db, "submit_proposal", "proposal", proposal.id, current_user.id, {
        "rfp_id": rfp_id, "vendor_id": body.vendor_id,
    })
    return proposal


@router.get("/{rfp_id}/proposals", response_model=list[ProposalResponse])
async def list_proposals(
    rfp_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all proposals for an RFP."""
    result = await db.execute(select(Proposal).where(Proposal.rfp_id == rfp_id))
    return list(result.scalars().all())


@router.post("/{rfp_id}/evaluate")
async def evaluate_proposals(
    rfp_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CATEGORY_MANAGER, UserRole.CPO, UserRole.ADMIN)),
):
    """Trigger AI evaluation of all proposals for an RFP."""
    result = await db.execute(select(RFP).where(RFP.id == rfp_id))
    rfp = result.scalar_one_or_none()
    if not rfp:
        raise HTTPException(status_code=404, detail="RFP not found")

    prop_result = await db.execute(select(Proposal).where(Proposal.rfp_id == rfp_id))
    proposals = list(prop_result.scalars().all())
    if not proposals:
        raise HTTPException(status_code=400, detail="No proposals to evaluate")

    rfp.status = RFPStatus.EVALUATION
    await db.flush()
    await log_action(db, "evaluate", "rfp", rfp_id, current_user.id, {"proposal_count": len(proposals)})

    return {"rfp_id": rfp_id, "status": "evaluation_started", "proposal_count": len(proposals)}
