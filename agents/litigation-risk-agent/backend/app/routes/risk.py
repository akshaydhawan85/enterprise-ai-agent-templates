"""Risk assessment endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_permission
from app.database import get_db
from app.models import LitigationCase, RiskAssessment, RiskLevel
from app.schemas import (
    RiskAssessmentRequest,
    RiskAssessmentResponse,
    RiskFactors,
    AgentRequest,
    AgentResponse,
    ScenarioRequest,
    ScenarioResult,
)
from app.services.risk_scorer import score_case_risk, calibrate_score_for_case_type
from app.services.agent import run_litigation_risk_agent
from app.services.audit_service import create_audit_entry
from app.tools.model_scenarios import model_scenarios_tool

router = APIRouter(prefix="/risk", tags=["Risk Assessment"])


@router.post("/assess", response_model=RiskAssessmentResponse)
async def assess_risk(
    request: RiskAssessmentRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("risk:write")),
):
    """Create a risk assessment for a case."""
    # Load the case
    result = await db.execute(select(LitigationCase).where(LitigationCase.id == request.case_id))
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Build factors
    if request.factors:
        factors = request.factors.model_dump()
    else:
        factors = {
            "legal_theory_strength": 5.0, "factual_support": 5.0,
            "adverse_evidence": 5.0, "comparative_fault": 5.0,
            "damages_quantum": 5.0, "damages_certainty": 5.0,
            "punitive_risk": 5.0, "fee_shifting": 5.0,
            "jurisdiction_favorability": 5.0, "judge_history": 5.0,
            "litigation_stage": 5.0, "class_certification_risk": 5.0,
            "publicity_risk": 5.0, "regulatory_exposure": 5.0,
            "precedent_risk": 5.0, "business_impact": 5.0,
        }

    # Score
    risk_result = score_case_risk(factors)
    calibrated = calibrate_score_for_case_type(
        risk_result["overall_score"], case.case_type.value, factors
    )
    risk_level = (
        "low" if calibrated <= 25
        else "moderate" if calibrated <= 50
        else "high" if calibrated <= 75
        else "critical"
    )

    # Create assessment record
    assessment = RiskAssessment(
        id=uuid.uuid4(),
        case_id=case.id,
        overall_score=calibrated,
        risk_level=RiskLevel(risk_level),
        confidence=risk_result["confidence"],
        recommendations=risk_result["recommendations"],
        **factors,
    )
    db.add(assessment)
    await db.flush()

    await create_audit_entry(
        db=db, user_id=user["user_id"], action="assess",
        resource_type="risk_assessment", resource_id=str(assessment.id),
        case_id=case.id, details={"score": calibrated, "level": risk_level},
    )

    return RiskAssessmentResponse(
        id=assessment.id,
        case_id=assessment.case_id,
        overall_score=assessment.overall_score,
        risk_level=risk_level,
        factors=RiskFactors(**factors),
        ai_reasoning=assessment.ai_reasoning,
        confidence=assessment.confidence,
        recommendations=risk_result["recommendations"],
        created_at=assessment.created_at or datetime.now(timezone.utc),
    )


@router.get("/assessments/{case_id}", response_model=list[RiskAssessmentResponse])
async def get_assessments(
    case_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("risk:read")),
):
    """Get all risk assessments for a case."""
    result = await db.execute(
        select(RiskAssessment)
        .where(RiskAssessment.case_id == case_id)
        .order_by(desc(RiskAssessment.created_at))
    )
    assessments = list(result.scalars().all())
    return [
        RiskAssessmentResponse(
            id=a.id, case_id=a.case_id, overall_score=a.overall_score,
            risk_level=a.risk_level.value, confidence=a.confidence,
            recommendations=a.recommendations or [],
            ai_reasoning=a.ai_reasoning,
            factors=RiskFactors(
                legal_theory_strength=a.legal_theory_strength,
                factual_support=a.factual_support,
                adverse_evidence=a.adverse_evidence,
                comparative_fault=a.comparative_fault,
                damages_quantum=a.damages_quantum,
                damages_certainty=a.damages_certainty,
                punitive_risk=a.punitive_risk,
                fee_shifting=a.fee_shifting,
                jurisdiction_favorability=a.jurisdiction_favorability,
                judge_history=a.judge_history,
                litigation_stage=a.litigation_stage,
                class_certification_risk=a.class_certification_risk,
                publicity_risk=a.publicity_risk,
                regulatory_exposure=a.regulatory_exposure,
                precedent_risk=a.precedent_risk,
                business_impact=a.business_impact,
            ),
            created_at=a.created_at or datetime.now(timezone.utc),
        )
        for a in assessments
    ]


@router.post("/agent", response_model=AgentResponse)
async def run_agent(
    request: AgentRequest,
    user: dict = Depends(require_permission("risk:write")),
):
    """Run the AI agent for comprehensive litigation risk analysis."""
    result = await run_litigation_risk_agent(
        case_facts=request.case_facts,
        claim_types=request.claim_types,
        jurisdiction=request.jurisdiction,
        question=request.question,
    )

    return AgentResponse(
        summary=result.get("summary", ""),
        tool_calls=result.get("tool_calls", []),
        reasoning=result.get("summary", ""),
    )


@router.post("/scenarios", response_model=ScenarioResult)
async def run_scenarios(
    request: ScenarioRequest,
    user: dict = Depends(require_permission("risk:read")),
):
    """Run Monte Carlo scenario modeling for a case."""
    result = await model_scenarios_tool(
        liability_probability=request.liability_probability,
        damages_mean=request.damages_mean,
        damages_std=request.damages_std,
        num_simulations=request.num_simulations,
        duration_mean_months=request.duration_mean_months,
        include_settlement=request.include_settlement,
        seed=request.seed,
    )

    return ScenarioResult(**result)
