"""Eligibility determination endpoints."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..auth import CurrentUser, get_current_user
from ..database import get_session
from ..models import (
    Applicant,
    Application,
    ApplicationStatus,
    HouseholdRelationship,
    IncomeType,
    ProgramDetermination,
    ProgramType,
)
from ..schemas import (
    AgentMessage,
    AgentResponse,
    EligibilityRequest,
    EligibilityResponse,
    IncomeBreakdown,
    ProgramEligibilityResult,
)
from ..services.agent import BedrockAgent
from ..services.audit_service import AuditService
from ..services.benefit_calculator import BenefitCalculator
from ..services.household_analyzer import HouseholdAnalyzer, MemberInfo
from ..services.income_calculator import DeductionInputs, IncomeCalculator, IncomeItem
from ..services.program_screener import ProgramScreener
from ..tools.tool_registry import create_default_registry

router = APIRouter(prefix="/eligibility", tags=["eligibility"])


def _build_member_info(applicant: Applicant) -> tuple[MemberInfo, list[MemberInfo]]:
    """Build MemberInfo objects from an applicant and household."""
    app_info = MemberInfo(
        id=str(applicant.id),
        name=f"{applicant.first_name} {applicant.last_name}",
        date_of_birth=applicant.date_of_birth,
        relationship=HouseholdRelationship.SELF,
        citizenship_status=applicant.citizenship_status,
        is_disabled=applicant.is_disabled,
        is_elderly=applicant.is_elderly,
        is_pregnant=applicant.is_pregnant,
    )

    members = []
    for hm in applicant.household_members:
        members.append(MemberInfo(
            id=str(hm.id),
            name=f"{hm.first_name} {hm.last_name}",
            date_of_birth=hm.date_of_birth,
            relationship=hm.relationship,
            citizenship_status=hm.citizenship_status,
            is_disabled=hm.is_disabled,
            is_elderly=hm.is_elderly,
            is_pregnant=hm.is_pregnant,
            purchases_and_prepares_together=hm.purchases_and_prepares_together,
            is_tax_dependent=hm.is_tax_dependent,
            is_boarder=hm.is_boarder,
            is_live_in_aide=hm.is_live_in_aide,
        ))

    return app_info, members


def _build_income_items(applicant: Applicant) -> list[IncomeItem]:
    """Build IncomeItem list from applicant income records."""
    return [
        IncomeItem(
            income_type=ir.income_type,
            amount_monthly=ir.amount_monthly,
        )
        for ir in applicant.income_records
    ]


@router.post("/determine", response_model=EligibilityResponse)
async def determine_eligibility(
    payload: EligibilityRequest,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Run eligibility determination for an application."""
    # Load application with applicant data
    stmt = (
        select(Application)
        .where(Application.id == payload.application_id)
    )
    result = await session.execute(stmt)
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    # Load applicant with relationships
    stmt = (
        select(Applicant)
        .options(selectinload(Applicant.household_members), selectinload(Applicant.income_records))
        .where(Applicant.id == app.applicant_id)
    )
    result = await session.execute(stmt)
    applicant = result.scalar_one_or_none()
    if not applicant:
        raise HTTPException(status_code=404, detail="Applicant not found")

    # Determine which programs to screen
    requested = json.loads(app.programs_requested) if isinstance(app.programs_requested, str) else app.programs_requested
    if payload.programs:
        programs = [ProgramType(p) for p in payload.programs]
    else:
        programs = [ProgramType(p) for p in requested]

    # Build inputs
    app_info, members = _build_member_info(applicant)
    income_items = _build_income_items(applicant)
    has_eld_dis = applicant.is_elderly or applicant.is_disabled or any(
        m.is_elderly or m.is_disabled for m in members
    )

    deduction_inputs = DeductionInputs(
        household_size=1 + len(members),
        dependent_care_costs=app.dependent_care_costs_monthly,
        has_elderly_or_disabled=has_eld_dis,
        shelter_costs=app.shelter_costs_monthly,
        child_support_paid=app.child_support_paid_monthly,
        medical_costs_elderly_disabled=app.medical_costs_monthly,
    )

    # Run screening
    screener = ProgramScreener()
    screening = screener.screen_all(
        applicant=app_info,
        members=members,
        income_items=income_items,
        deduction_inputs=deduction_inputs,
        resources=app.resources_total,
        programs=programs,
    )

    # Calculate benefits for eligible programs
    benefit_calc = BenefitCalculator()
    income_calc = IncomeCalculator()
    breakdown = income_calc.calculate(income_items, deduction_inputs)

    results: list[ProgramEligibilityResult] = []
    for prog, sr in screening.results.items():
        benefit_amount = None
        if sr.potentially_eligible:
            if prog == ProgramType.SNAP:
                b = benefit_calc.calculate_snap(sr.household_size, breakdown.net_income)
                benefit_amount = b.monthly_amount
            elif prog == ProgramType.TANF:
                b = benefit_calc.calculate_tanf(sr.household_size, breakdown.gross_countable_income)
                benefit_amount = b.monthly_amount

        per = ProgramEligibilityResult(
            program=prog,
            is_eligible=sr.potentially_eligible,
            denial_reasons=sr.denial_reasons,
            monthly_benefit_amount=benefit_amount,
            household_size_used=sr.household_size,
            gross_income_monthly=sr.gross_income,
            net_income_monthly=sr.net_income,
            income_limit_used=sr.income_limit,
            is_categorically_eligible=sr.is_categorically_eligible,
            coverage_group=sr.coverage_group,
        )
        results.append(per)

        # Save determination to database
        det = ProgramDetermination(
            application_id=app.id,
            program=prog,
            is_eligible=sr.potentially_eligible,
            denial_reasons=json.dumps(sr.denial_reasons) if sr.denial_reasons else None,
            monthly_benefit_amount=benefit_amount,
            household_size_used=sr.household_size,
            gross_income_monthly=sr.gross_income,
            net_income_monthly=sr.net_income,
            income_limit_used=sr.income_limit,
            is_categorically_eligible=sr.is_categorically_eligible,
            coverage_group=sr.coverage_group,
            effective_date=date.today(),
            determined_by_id=user.user_id,
        )
        session.add(det)

        await AuditService.log_eligibility_determination(
            session,
            user_id=user.user_id,
            application_id=app.id,
            program=prog.value,
            is_eligible=sr.potentially_eligible,
        )

    # Update application status
    app.status = ApplicationStatus.UNDER_REVIEW
    if screening.is_expedited_snap:
        app.is_expedited = True
        app.expedited_reason = screening.expedited_reason

    await session.flush()

    return EligibilityResponse(
        application_id=app.id,
        applicant_name=f"{applicant.first_name} {applicant.last_name}",
        results=results,
        is_expedited=screening.is_expedited_snap,
        expedited_reason=screening.expedited_reason,
        timestamp=datetime.now(timezone.utc),
    )


@router.post("/income-breakdown", response_model=IncomeBreakdown)
async def calculate_income_breakdown(
    application_id: UUID,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Calculate detailed income breakdown for an application."""
    stmt = select(Application).where(Application.id == application_id)
    result = await session.execute(stmt)
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    stmt = (
        select(Applicant)
        .options(selectinload(Applicant.household_members), selectinload(Applicant.income_records))
        .where(Applicant.id == app.applicant_id)
    )
    result = await session.execute(stmt)
    applicant = result.scalar_one()

    income_items = _build_income_items(applicant)
    has_eld_dis = applicant.is_elderly or applicant.is_disabled
    deduction_inputs = DeductionInputs(
        household_size=1 + len(applicant.household_members),
        dependent_care_costs=app.dependent_care_costs_monthly,
        has_elderly_or_disabled=has_eld_dis,
        shelter_costs=app.shelter_costs_monthly,
        child_support_paid=app.child_support_paid_monthly,
        medical_costs_elderly_disabled=app.medical_costs_monthly,
    )

    calc = IncomeCalculator()
    bd = calc.calculate(income_items, deduction_inputs)

    return IncomeBreakdown(
        total_earned=bd.total_earned,
        total_unearned=bd.total_unearned,
        total_excluded=bd.total_excluded,
        gross_income=bd.gross_countable_income,
        earned_income_deduction=bd.earned_income_deduction,
        standard_deduction=bd.standard_deduction,
        dependent_care_deduction=bd.dependent_care_deduction,
        medical_deduction=bd.medical_deduction,
        excess_shelter_deduction=bd.excess_shelter_deduction,
        child_support_deduction=bd.child_support_deduction,
        total_deductions=bd.total_deductions,
        net_income=bd.net_income,
    )


@router.post("/agent", response_model=AgentResponse)
async def agent_chat(
    payload: AgentMessage,
    user: CurrentUser = Depends(get_current_user),
):
    """Chat with the AI agent for case analysis."""
    registry = create_default_registry()
    agent = BedrockAgent(tool_registry=registry)

    context = payload.context or {}
    if payload.application_id:
        context["application_id"] = str(payload.application_id)

    result = await agent.run(payload.message, context=context)

    return AgentResponse(
        reply=result["reply"],
        tool_calls=result.get("tool_calls", []),
    )
