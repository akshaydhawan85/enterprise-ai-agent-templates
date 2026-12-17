"""Damages estimation and modeling endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_permission
from app.database import get_db
from app.models import LitigationCase, DamagesAnalysis
from app.schemas import DamagesRequest, DamagesResponse, DamagesComponent, SettlementRequest, SettlementResponse
from app.services.damages_estimator import estimate_full_damages
from app.services.settlement_advisor import compute_settlement_analysis
from app.services.audit_service import create_audit_entry

router = APIRouter(prefix="/damages", tags=["Damages"])


@router.post("/estimate", response_model=DamagesResponse)
async def estimate_damages(
    request: DamagesRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("damages:write")),
):
    """Estimate damages for a case."""
    result_q = await db.execute(select(LitigationCase).where(LitigationCase.id == request.case_id))
    case = result_q.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    claimed = request.claimed_amount or case.claimed_damages or 1_000_000
    claim_types = request.claim_types or case.claim_types or []

    result = estimate_full_damages(
        claimed_amount=claimed,
        claim_types=claim_types,
        jurisdiction_state=request.jurisdiction_state or case.jurisdiction_state,
        num_plaintiffs=request.num_plaintiffs,
        liability_probability=0.5,
    )

    analysis = DamagesAnalysis(
        id=uuid.uuid4(),
        case_id=case.id,
        compensatory_low=result["compensatory"]["low"],
        compensatory_mid=result["compensatory"]["mid"],
        compensatory_high=result["compensatory"]["high"],
        punitive_low=result["punitive"]["low"],
        punitive_mid=result["punitive"]["mid"],
        punitive_high=result["punitive"]["high"],
        statutory_low=result["statutory"]["low"],
        statutory_mid=result["statutory"]["mid"],
        statutory_high=result["statutory"]["high"],
        total_low=result["total"]["low"],
        total_mid=result["total"]["mid"],
        total_high=result["total"]["high"],
        liability_probability=result["liability_probability"],
        expected_value=result["expected_value"],
        components=result["components"],
        assumptions=result["assumptions"],
        analyzed_by=user["user_id"],
    )
    db.add(analysis)
    await db.flush()

    await create_audit_entry(
        db=db, user_id=user["user_id"], action="analyze",
        resource_type="damages_analysis", resource_id=str(analysis.id),
        case_id=case.id, details={"expected_value": result["expected_value"]},
    )

    components = [
        DamagesComponent(
            category=c["category"],
            description=c.get("description", ""),
            low=c["low"], mid=c["mid"], high=c["high"],
            methodology=c.get("methodology", ""),
        )
        for c in result["components"]
    ]

    return DamagesResponse(
        id=analysis.id, case_id=analysis.case_id,
        compensatory_low=analysis.compensatory_low, compensatory_mid=analysis.compensatory_mid,
        compensatory_high=analysis.compensatory_high,
        punitive_low=analysis.punitive_low, punitive_mid=analysis.punitive_mid,
        punitive_high=analysis.punitive_high,
        statutory_low=analysis.statutory_low, statutory_mid=analysis.statutory_mid,
        statutory_high=analysis.statutory_high,
        total_low=analysis.total_low, total_mid=analysis.total_mid, total_high=analysis.total_high,
        liability_probability=analysis.liability_probability,
        expected_value=analysis.expected_value,
        components=components, methodology=analysis.methodology,
        assumptions=result["assumptions"],
        created_at=analysis.created_at or datetime.now(timezone.utc),
    )


@router.get("/analyses/{case_id}", response_model=list[DamagesResponse])
async def get_damages_analyses(
    case_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("damages:read")),
):
    """Get all damages analyses for a case."""
    result = await db.execute(
        select(DamagesAnalysis).where(DamagesAnalysis.case_id == case_id)
        .order_by(desc(DamagesAnalysis.created_at))
    )
    analyses = list(result.scalars().all())
    responses = []
    for a in analyses:
        comps = a.components or []
        responses.append(DamagesResponse(
            id=a.id, case_id=a.case_id,
            compensatory_low=a.compensatory_low, compensatory_mid=a.compensatory_mid,
            compensatory_high=a.compensatory_high,
            punitive_low=a.punitive_low, punitive_mid=a.punitive_mid, punitive_high=a.punitive_high,
            statutory_low=a.statutory_low, statutory_mid=a.statutory_mid, statutory_high=a.statutory_high,
            total_low=a.total_low, total_mid=a.total_mid, total_high=a.total_high,
            liability_probability=a.liability_probability, expected_value=a.expected_value,
            components=[DamagesComponent(
                category=c.get("category", ""), description=c.get("description", ""),
                low=c.get("low", 0), mid=c.get("mid", 0), high=c.get("high", 0),
                methodology=c.get("methodology", ""),
            ) for c in comps],
            methodology=a.methodology, assumptions=a.assumptions or [],
            created_at=a.created_at or datetime.now(timezone.utc),
        ))
    return responses


@router.post("/settlement", response_model=SettlementResponse)
async def analyze_settlement(
    request: SettlementRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("settlement:write")),
):
    """Run settlement analysis for a case."""
    result_q = await db.execute(select(LitigationCase).where(LitigationCase.id == request.case_id))
    case = result_q.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Get latest damages analysis for expected judgment
    dmg_q = await db.execute(
        select(DamagesAnalysis).where(DamagesAnalysis.case_id == case.id)
        .order_by(desc(DamagesAnalysis.created_at)).limit(1)
    )
    latest_damages = dmg_q.scalar_one_or_none()
    expected_judgment = latest_damages.total_mid if latest_damages else case.claimed_damages or 1_000_000
    probability = latest_damages.liability_probability if latest_damages else 0.5

    result = compute_settlement_analysis(
        expected_judgment=expected_judgment,
        probability_of_liability=probability,
        defense_costs=request.estimated_defense_cost,
        plaintiff_costs=request.estimated_plaintiff_cost,
        time_to_trial_months=request.time_to_trial_months,
        discount_rate=request.discount_rate,
    )

    from app.models import SettlementAnalysis as SettModel
    settlement = SettModel(
        id=uuid.uuid4(),
        case_id=case.id,
        defendant_batna=result["defendant_batna"],
        plaintiff_batna=result["plaintiff_batna"],
        zopa_low=result["zopa"]["zopa_low"],
        zopa_high=result["zopa"]["zopa_high"],
        zopa_exists=result["zopa"]["zopa_exists"],
        nash_point=result["nash_point"],
        recommended_range_low=result["recommended_range"]["low"],
        recommended_range_high=result["recommended_range"]["high"],
        estimated_defense_cost=request.estimated_defense_cost,
        estimated_plaintiff_cost=request.estimated_plaintiff_cost,
        time_to_trial_months=request.time_to_trial_months,
        decision_tree=result["decision_tree"],
        scenarios=result["scenarios"],
        recommendation=result["recommendation"],
        confidence=result["confidence"],
        analyzed_by=user["user_id"],
    )
    db.add(settlement)
    await db.flush()

    return SettlementResponse(
        id=settlement.id, case_id=settlement.case_id,
        defendant_batna=settlement.defendant_batna, plaintiff_batna=settlement.plaintiff_batna,
        zopa_low=settlement.zopa_low, zopa_high=settlement.zopa_high,
        zopa_exists=settlement.zopa_exists, nash_point=settlement.nash_point,
        recommended_range_low=settlement.recommended_range_low,
        recommended_range_high=settlement.recommended_range_high,
        estimated_defense_cost=settlement.estimated_defense_cost,
        estimated_plaintiff_cost=settlement.estimated_plaintiff_cost,
        time_to_trial_months=settlement.time_to_trial_months,
        decision_tree=settlement.decision_tree, scenarios=settlement.scenarios,
        recommendation=settlement.recommendation, confidence=settlement.confidence,
        created_at=settlement.created_at or datetime.now(timezone.utc),
    )
