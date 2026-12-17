"""Vendor management and qualification routes."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_role
from app.database import get_db
from app.models import User, UserRole, Vendor, VendorClassification
from app.schemas import (
    VendorCreate,
    VendorEvaluationRequest,
    VendorEvaluationResponse,
    VendorResponse,
    VendorUpdate,
)
from app.services.audit_service import log_action
from app.services.vendor_evaluator import (
    EvaluationWeights,
    VendorMetrics,
    evaluate_vendor,
)

router = APIRouter(prefix="/vendors", tags=["Vendors"])


@router.get("/", response_model=list[VendorResponse])
async def list_vendors(
    active_only: bool = True,
    classification: str | None = None,
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all vendors with optional filters."""
    query = select(Vendor)
    if active_only:
        query = query.where(Vendor.is_active == True)
    if classification:
        query = query.where(Vendor.classification == classification)
    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


@router.get("/{vendor_id}", response_model=VendorResponse)
async def get_vendor(
    vendor_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a single vendor by ID."""
    result = await db.execute(select(Vendor).where(Vendor.id == vendor_id))
    vendor = result.scalar_one_or_none()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")
    return vendor


@router.post("/", response_model=VendorResponse, status_code=status.HTTP_201_CREATED)
async def create_vendor(
    body: VendorCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.BUYER, UserRole.CATEGORY_MANAGER, UserRole.CPO, UserRole.ADMIN)),
):
    """Create a new vendor."""
    vendor = Vendor(**body.model_dump())
    db.add(vendor)
    await db.flush()
    await log_action(db, "create", "vendor", vendor.id, current_user.id, {"name": vendor.name})
    return vendor


@router.patch("/{vendor_id}", response_model=VendorResponse)
async def update_vendor(
    vendor_id: str,
    body: VendorUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.BUYER, UserRole.CATEGORY_MANAGER, UserRole.CPO, UserRole.ADMIN)),
):
    """Update vendor fields."""
    result = await db.execute(select(Vendor).where(Vendor.id == vendor_id))
    vendor = result.scalar_one_or_none()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    update_data = body.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(vendor, field, value)

    await db.flush()
    await log_action(db, "update", "vendor", vendor_id, current_user.id, update_data)
    return vendor


@router.post("/{vendor_id}/evaluate", response_model=VendorEvaluationResponse)
async def evaluate_vendor_endpoint(
    vendor_id: str,
    body: VendorEvaluationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CATEGORY_MANAGER, UserRole.CPO, UserRole.ADMIN)),
):
    """Run multi-criteria evaluation on a vendor."""
    result = await db.execute(select(Vendor).where(Vendor.id == vendor_id))
    vendor = result.scalar_one_or_none()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    metrics = VendorMetrics(
        defect_rate_ppm=vendor.defect_rate_ppm or 0.0,
        returns_rate=vendor.returns_rate or 0.0,
        quality_certifications=[
            cert for cert, has in [
                ("iso_9001", vendor.iso_9001_certified),
                ("iso_14001", vendor.iso_14001_certified),
                ("as9100", vendor.as9100_certified),
                ("iatf_16949", vendor.iatf_16949_certified),
            ] if has
        ],
        audit_score=vendor.quality_score or 0.0,
        on_time_delivery_rate=vendor.on_time_delivery_rate or 0.0,
        avg_lead_time_days=vendor.avg_lead_time_days or 0.0,
        lead_time_variance=vendor.lead_time_variance or 0.0,
        altman_z_score=vendor.altman_z_score,
        has_bcp=True,
        esg_audit_score=vendor.esg_score or 0.0,
        diversity_certified=vendor.diversity_certified or False,
        sustainability_report=vendor.sustainability_report or False,
    )

    weights = EvaluationWeights(
        quality=body.quality_weight,
        cost=body.cost_weight,
        delivery=body.delivery_weight,
        risk=body.risk_weight,
        esg=body.esg_weight,
    )

    eval_result = evaluate_vendor(metrics, weights)

    # Update vendor record
    vendor.composite_score = eval_result.composite_score
    vendor.classification = VendorClassification(eval_result.classification)
    await db.flush()

    await log_action(db, "evaluate", "vendor", vendor_id, current_user.id, {
        "composite_score": eval_result.composite_score,
        "classification": eval_result.classification,
    })

    return VendorEvaluationResponse(
        vendor_id=vendor_id,
        vendor_name=vendor.name,
        quality_score=eval_result.quality_score,
        cost_score=eval_result.cost_score,
        delivery_score=eval_result.delivery_score,
        risk_score=eval_result.risk_score,
        esg_score=eval_result.esg_score,
        composite_score=eval_result.composite_score,
        classification=VendorClassification(eval_result.classification),
        strengths=eval_result.strengths,
        improvement_areas=eval_result.improvement_areas,
        recommendation=f"Vendor classified as {eval_result.classification} (score: {eval_result.composite_score})",
    )


@router.delete("/{vendor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_vendor(
    vendor_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CPO, UserRole.ADMIN)),
):
    """Soft-delete (deactivate) a vendor."""
    result = await db.execute(select(Vendor).where(Vendor.id == vendor_id))
    vendor = result.scalar_one_or_none()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    vendor.is_active = False
    await db.flush()
    await log_action(db, "deactivate", "vendor", vendor_id, current_user.id)
