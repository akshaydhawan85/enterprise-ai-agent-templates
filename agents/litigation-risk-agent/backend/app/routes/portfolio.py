"""Portfolio-level analytics and reporting endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_permission
from app.database import get_db
from app.models import LitigationCase, RiskAssessment, DamagesAnalysis, LitigationReserve
from app.schemas import PortfolioSummary, PortfolioConcentration, ReserveRequest, ReserveResponse
from app.services.portfolio_analyzer import (
    CaseSnapshot,
    compute_full_portfolio_analysis,
    compute_concentration_analysis,
)
from app.services.reserve_calculator import compute_full_reserve
from app.services.audit_service import create_audit_entry

router = APIRouter(prefix="/portfolio", tags=["Portfolio"])


async def build_case_snapshots(db: AsyncSession) -> list[CaseSnapshot]:
    """Build CaseSnapshot list from database."""
    result = await db.execute(select(LitigationCase))
    cases = list(result.scalars().all())

    snapshots = []
    for case in cases:
        # Get latest risk assessment
        risk_q = await db.execute(
            select(RiskAssessment).where(RiskAssessment.case_id == case.id)
            .order_by(RiskAssessment.created_at.desc()).limit(1)
        )
        risk = risk_q.scalar_one_or_none()

        # Get latest damages analysis
        dmg_q = await db.execute(
            select(DamagesAnalysis).where(DamagesAnalysis.case_id == case.id)
            .order_by(DamagesAnalysis.created_at.desc()).limit(1)
        )
        damages = dmg_q.scalar_one_or_none()

        # Get latest reserve
        res_q = await db.execute(
            select(LitigationReserve).where(LitigationReserve.case_id == case.id)
            .order_by(LitigationReserve.created_at.desc()).limit(1)
        )
        reserve = res_q.scalar_one_or_none()

        snapshots.append(CaseSnapshot(
            id=str(case.id),
            case_number=case.case_number,
            title=case.title,
            case_type=case.case_type.value,
            status=case.status.value,
            jurisdiction_state=case.jurisdiction_state,
            business_unit=case.business_unit,
            outside_counsel=case.outside_counsel,
            claimed_damages=case.claimed_damages or 0,
            expected_exposure=damages.expected_value if damages else (case.claimed_damages or 0) * 0.3,
            reserve_amount=reserve.accrued_amount if reserve else 0,
            risk_score=risk.overall_score if risk else 50.0,
            risk_level=risk.risk_level.value if risk else "moderate",
            filing_date=case.filing_date,
            created_at=case.created_at or datetime.now(timezone.utc),
            closed_at=case.closed_at,
        ))

    return snapshots


@router.get("/summary", response_model=PortfolioSummary)
async def get_portfolio_summary(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("portfolio:read")),
):
    """Get comprehensive portfolio summary with all analytics."""
    snapshots = await build_case_snapshots(db)
    analysis = compute_full_portfolio_analysis(snapshots)

    return PortfolioSummary(
        total_cases=analysis["total_cases"],
        active_cases=analysis["active_cases"],
        total_claimed_damages=analysis["total_claimed_damages"],
        total_expected_exposure=analysis["total_expected_exposure"],
        total_reserves=analysis["total_reserves"],
        reserve_adequacy_ratio=analysis["reserve_adequacy_ratio"],
        by_type=analysis["by_type"],
        by_status=analysis["by_status"],
        by_risk_level=analysis.get("by_risk_level", {}),
        by_jurisdiction=analysis.get("by_jurisdiction", {}),
        top_exposures=analysis.get("top_exposures", []),
        trends=analysis.get("trends", {}),
    )


@router.get("/concentration", response_model=PortfolioConcentration)
async def get_concentration(
    dimension: str = Query("case_type", description="Grouping dimension"),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("portfolio:read")),
):
    """Get concentration analysis along a specific dimension."""
    snapshots = await build_case_snapshots(db)
    result = compute_concentration_analysis(snapshots, dimension)
    return PortfolioConcentration(**result)


@router.post("/reserves", response_model=ReserveResponse)
async def create_reserve(
    request: ReserveRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("reserves:write")),
):
    """Calculate and record litigation reserve for a case."""
    case_q = await db.execute(select(LitigationCase).where(LitigationCase.id == request.case_id))
    case = case_q.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Get latest damages for reserve calculation
    dmg_q = await db.execute(
        select(DamagesAnalysis).where(DamagesAnalysis.case_id == case.id)
        .order_by(DamagesAnalysis.created_at.desc()).limit(1)
    )
    damages = dmg_q.scalar_one_or_none()
    if not damages:
        raise HTTPException(status_code=400, detail="No damages analysis available. Run damages estimation first.")

    # Get prior reserve
    prior_q = await db.execute(
        select(LitigationReserve).where(LitigationReserve.case_id == case.id)
        .order_by(LitigationReserve.created_at.desc()).limit(1)
    )
    prior = prior_q.scalar_one_or_none()
    prior_amount = prior.accrued_amount if prior else 0

    prob = request.probability_of_loss or damages.liability_probability or 0.5

    result = compute_full_reserve(
        case_title=case.title,
        case_type=case.case_type.value,
        damages_low=damages.total_low,
        damages_mid=damages.total_mid,
        damages_high=damages.total_high,
        remaining_defense_costs=200_000,
        probability_of_loss=prob,
        quarter=request.quarter,
        prior_reserve=prior_amount,
        standard=request.accounting_standard,
    )

    from app.models import LitigationReserve as ResModel, ReserveStatus
    status_map = {"probable": ReserveStatus.PROBABLE, "reasonably_possible": ReserveStatus.REASONABLY_POSSIBLE,
                  "possible": ReserveStatus.REASONABLY_POSSIBLE, "remote": ReserveStatus.REMOTE}
    reserve = ResModel(
        id=uuid.uuid4(),
        case_id=case.id,
        reserve_status=status_map.get(result["classification"], ReserveStatus.REASONABLY_POSSIBLE),
        reserve_low=result["reserve_low"],
        reserve_mid=result["reserve_mid"],
        reserve_high=result["reserve_high"],
        accrued_amount=result["accrued_amount"],
        damages_component=result["components"]["damages"],
        defense_cost_component=result["components"]["defense_costs"],
        interest_component=result["components"]["interest"],
        accounting_standard=request.accounting_standard,
        probability_of_loss=prob,
        disclosure_required=result["disclosure_required"],
        disclosure_text=result["disclosure_text"],
        quarter=request.quarter,
        prior_reserve=prior_amount,
        change_amount=result["quarterly_change"]["change_amount"],
        change_reason=result["quarterly_change"]["reason"],
        approved_by=user["user_id"],
    )
    db.add(reserve)
    await db.flush()

    await create_audit_entry(
        db=db, user_id=user["user_id"], action="create",
        resource_type="reserve", resource_id=str(reserve.id),
        case_id=case.id, details={"quarter": request.quarter, "accrued": result["accrued_amount"]},
    )

    return ReserveResponse(
        id=reserve.id, case_id=reserve.case_id,
        reserve_status=reserve.reserve_status.value,
        reserve_low=reserve.reserve_low, reserve_mid=reserve.reserve_mid,
        reserve_high=reserve.reserve_high, accrued_amount=reserve.accrued_amount,
        damages_component=reserve.damages_component,
        defense_cost_component=reserve.defense_cost_component,
        interest_component=reserve.interest_component,
        accounting_standard=reserve.accounting_standard,
        probability_of_loss=reserve.probability_of_loss,
        disclosure_required=reserve.disclosure_required,
        disclosure_text=reserve.disclosure_text,
        quarter=reserve.quarter, prior_reserve=reserve.prior_reserve,
        change_amount=reserve.change_amount,
        change_reason=reserve.change_reason,
        created_at=reserve.created_at or datetime.now(timezone.utc),
    )
