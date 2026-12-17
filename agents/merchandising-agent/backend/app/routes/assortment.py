"""Assortment planning API routes."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_permission
from app.database import get_session
from app.models import AssortmentPlan, AuditAction, Category, Product, User
from app.schemas import (
    AssortmentPlanCreate,
    AssortmentPlanOut,
    AssortmentRecommendation,
    AssortmentRecommendationRequest,
)
from app.services.assortment_planner import generate_assortment_plan
from app.services.audit_service import record_audit

router = APIRouter(prefix="/assortment", tags=["assortment"])


@router.get("/plans", response_model=list[AssortmentPlanOut])
async def list_assortment_plans(
    category_id: uuid.UUID | None = None,
    status_filter: str | None = None,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_permission("assortment:read")),
):
    """List assortment plans with optional category and status filters."""
    query = select(AssortmentPlan)
    if category_id:
        query = query.where(AssortmentPlan.category_id == category_id)
    if status_filter:
        query = query.where(AssortmentPlan.status == status_filter)
    query = query.order_by(AssortmentPlan.created_at.desc())

    result = await session.execute(query)
    return result.scalars().all()


@router.get("/plans/{plan_id}", response_model=AssortmentPlanOut)
async def get_assortment_plan(
    plan_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_permission("assortment:read")),
):
    """Get a specific assortment plan by ID."""
    result = await session.execute(
        select(AssortmentPlan).where(AssortmentPlan.id == plan_id)
    )
    plan = result.scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=404, detail="Assortment plan not found")
    return plan


@router.post("/plans", response_model=AssortmentPlanOut, status_code=status.HTTP_201_CREATED)
async def create_assortment_plan(
    body: AssortmentPlanCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_permission("assortment:write")),
):
    """Create a new assortment plan."""
    # Verify category exists
    cat_result = await session.execute(
        select(Category).where(Category.id == body.category_id)
    )
    if not cat_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Category not found")

    plan = AssortmentPlan(
        name=body.name,
        category_id=body.category_id,
        cluster_id=body.cluster_id,
        effective_date=body.effective_date,
        end_date=body.end_date,
        target_sales=body.target_sales,
        target_margin_pct=body.target_margin_pct,
        localization_notes=body.localization_notes,
        status="draft",
        created_by=user.id,
    )
    session.add(plan)
    await session.flush()

    await record_audit(
        session=session,
        user_id=user.id,
        action=AuditAction.CREATE,
        entity_type="assortment_plan",
        entity_id=str(plan.id),
        details={"name": body.name, "category_id": str(body.category_id)},
    )

    return plan


@router.post("/plans/{plan_id}/approve")
async def approve_assortment_plan(
    plan_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_permission("assortment:approve")),
):
    """Approve an assortment plan (requires category_manager or above)."""
    result = await session.execute(
        select(AssortmentPlan).where(AssortmentPlan.id == plan_id)
    )
    plan = result.scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=404, detail="Assortment plan not found")
    if plan.status != "draft":
        raise HTTPException(status_code=400, detail=f"Cannot approve plan in '{plan.status}' status")

    plan.status = "approved"
    plan.approved_by = user.id

    await record_audit(
        session=session,
        user_id=user.id,
        action=AuditAction.APPROVE,
        entity_type="assortment_plan",
        entity_id=str(plan.id),
        details={"status": "approved"},
    )

    return {"status": "approved", "plan_id": str(plan.id)}


@router.post("/recommend", response_model=AssortmentRecommendation)
async def get_assortment_recommendation(
    body: AssortmentRecommendationRequest,
    user: User = Depends(require_permission("assortment:read")),
):
    """Generate AI-powered assortment recommendations for a category."""
    result = await generate_assortment_plan(
        category_id=str(body.category_id),
        cluster_id=str(body.cluster_id) if body.cluster_id else None,
        max_skus=body.max_skus,
        min_margin_pct=body.min_margin_pct,
        localization_preferences=body.localization_preferences,
    )

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return AssortmentRecommendation(
        recommended_skus=result.get("recommended_skus", []),
        deletions=result.get("deletions", []),
        new_item_candidates=[],
        total_projected_sales=result.get("total_projected_sales", 0),
        projected_margin_pct=result.get("projected_margin_pct", 0),
        breadth=result.get("breadth", 0),
        depth=result.get("depth", 0),
        space_to_sales_index=result.get("space_to_sales_index", 1.0),
        rationale=result.get("rationale", ""),
    )
