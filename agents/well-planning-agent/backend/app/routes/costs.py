"""AFE and cost tracking routes."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_db
from app.models import CostEstimate, RiskAssessment, User, Well
from app.schemas import (
    CostEstimateCreate,
    CostEstimateResponse,
    RiskAssessmentCreate,
    RiskAssessmentResponse,
)
from app.services.audit_service import AuditService
from app.services.cost_estimator import CostEstimator
from app.services.risk_assessor import RiskAssessor

router = APIRouter(prefix="/wells/{well_id}", tags=["Costs & Risk"])


# ---------------------------------------------------------------------------
# Cost Estimates
# ---------------------------------------------------------------------------


@router.post("/costs", response_model=CostEstimateResponse, status_code=status.HTTP_201_CREATED)
async def create_cost_estimate(
    well_id: uuid.UUID,
    payload: CostEstimateCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CostEstimateResponse:
    """Generate an AFE cost estimate for a well."""
    result = await db.execute(select(Well).where(Well.id == well_id))
    well = result.scalar_one_or_none()
    if well is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Well not found")

    estimator = CostEstimator()
    cost_result = estimator.generate_afe(
        total_depth_ft=well.total_depth_md_ft,
        drilling_days=payload.drilling_days,
        rig_day_rate=payload.rig_day_rate_usd,
        directional_services=payload.directional_services_usd,
        mud_chemicals=payload.mud_chemicals_usd,
        bits=payload.bits_usd,
        logging=payload.logging_usd,
        cementing=payload.cementing_usd,
        casing_tubing=payload.casing_tubing_usd,
        completion=payload.completion_usd,
        stimulation=payload.stimulation_usd,
        facilities=payload.facilities_usd,
        overhead=payload.overhead_usd,
        contingency_percent=payload.contingency_percent,
    )

    prev_result = await db.execute(
        select(CostEstimate).where(CostEstimate.well_id == well_id, CostEstimate.is_active.is_(True))
    )
    prev_estimates = prev_result.scalars().all()
    max_version = 0
    for prev in prev_estimates:
        prev.is_active = False
        max_version = max(max_version, prev.version)

    estimate = CostEstimate(
        well_id=well_id,
        version=max_version + 1,
        afe_number=cost_result["afe_number"],
        drilling_days=payload.drilling_days,
        rig_day_rate_usd=payload.rig_day_rate_usd,
        rig_cost_usd=cost_result["rig_cost_usd"],
        directional_services_usd=payload.directional_services_usd,
        mud_chemicals_usd=payload.mud_chemicals_usd,
        bits_usd=payload.bits_usd,
        logging_usd=payload.logging_usd,
        cementing_usd=payload.cementing_usd,
        casing_tubing_usd=payload.casing_tubing_usd,
        completion_usd=payload.completion_usd,
        stimulation_usd=payload.stimulation_usd,
        facilities_usd=payload.facilities_usd,
        overhead_usd=payload.overhead_usd,
        contingency_percent=payload.contingency_percent,
        contingency_usd=cost_result["contingency_usd"],
        total_estimate_usd=cost_result["total_estimate_usd"],
        cost_per_foot_usd=cost_result["cost_per_foot_usd"],
        time_depth_curve=cost_result["time_depth_curve"],
        cost_breakdown=cost_result["cost_breakdown"],
    )
    db.add(estimate)
    await db.flush()
    await db.refresh(estimate)

    await AuditService.log(
        db, current_user.id, "cost_estimate", estimate.id, "created",
        {"well_id": str(well_id), "total": cost_result["total_estimate_usd"]},
    )
    return CostEstimateResponse.model_validate(estimate)


@router.get("/costs", response_model=list[CostEstimateResponse])
async def list_cost_estimates(
    well_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    active_only: bool = True,
) -> list[CostEstimateResponse]:
    """List cost estimates for a well."""
    query = select(CostEstimate).where(CostEstimate.well_id == well_id)
    if active_only:
        query = query.where(CostEstimate.is_active.is_(True))
    query = query.order_by(CostEstimate.version.desc())
    result = await db.execute(query)
    estimates = result.scalars().all()
    return [CostEstimateResponse.model_validate(e) for e in estimates]


@router.get("/costs/{cost_id}", response_model=CostEstimateResponse)
async def get_cost_estimate(
    well_id: uuid.UUID,
    cost_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CostEstimateResponse:
    """Get a specific cost estimate."""
    result = await db.execute(
        select(CostEstimate).where(CostEstimate.id == cost_id, CostEstimate.well_id == well_id)
    )
    estimate = result.scalar_one_or_none()
    if estimate is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cost estimate not found")
    return CostEstimateResponse.model_validate(estimate)


# ---------------------------------------------------------------------------
# Risk Assessments
# ---------------------------------------------------------------------------


@router.post("/risks", response_model=RiskAssessmentResponse, status_code=status.HTTP_201_CREATED)
async def create_risk_assessment(
    well_id: uuid.UUID,
    payload: RiskAssessmentCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> RiskAssessmentResponse:
    """Create a drilling risk assessment."""
    result = await db.execute(select(Well).where(Well.id == well_id))
    well = result.scalar_one_or_none()
    if well is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Well not found")

    assessor = RiskAssessor()
    risk_details = assessor.analyze_risk(
        category=payload.category.value,
        probability=payload.probability,
        consequence=payload.consequence,
        depth_from=payload.depth_from_ft,
        depth_to=payload.depth_to_ft,
    )

    risk = RiskAssessment(
        well_id=well_id,
        category=payload.category,
        depth_from_ft=payload.depth_from_ft,
        depth_to_ft=payload.depth_to_ft,
        probability=payload.probability,
        consequence=payload.consequence,
        risk_score=payload.probability * payload.consequence,
        description=payload.description,
        mitigation=payload.mitigation,
        contingency_plan=payload.contingency_plan,
        responsible_party=payload.responsible_party,
        risk_details=risk_details,
    )
    db.add(risk)
    await db.flush()
    await db.refresh(risk)

    await AuditService.log(
        db, current_user.id, "risk_assessment", risk.id, "created",
        {"well_id": str(well_id), "category": payload.category.value, "score": risk.risk_score},
    )
    return RiskAssessmentResponse.model_validate(risk)


@router.get("/risks", response_model=list[RiskAssessmentResponse])
async def list_risk_assessments(
    well_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[RiskAssessmentResponse]:
    """List risk assessments for a well, ordered by risk score descending."""
    result = await db.execute(
        select(RiskAssessment)
        .where(RiskAssessment.well_id == well_id, RiskAssessment.is_active.is_(True))
        .order_by(RiskAssessment.risk_score.desc())
    )
    risks = result.scalars().all()
    return [RiskAssessmentResponse.model_validate(r) for r in risks]
