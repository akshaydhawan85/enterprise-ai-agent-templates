"""ICSR case intake, management, and follow-up endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser, get_current_user, require_any_role
from app.database import get_session
from app.models import AdverseEvent, Case, CaseDrug, CaseStatus, Patient
from app.schemas import (
    CaseCreate,
    CaseDetailResponse,
    CaseListResponse,
    CaseResponse,
    CaseUpdate,
    AgentProcessRequest,
    AgentProcessResponse,
)
from app.services.case_processor import (
    assess_seriousness,
    calculate_quality_score,
    calculate_reporting_deadline,
    detect_duplicates,
    generate_case_number,
    merge_follow_up,
    triage_case,
)

router = APIRouter(prefix="/cases", tags=["cases"])


@router.post("", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
async def create_case(
    case_in: CaseCreate,
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Any:
    """Create a new ICSR case.

    Performs intake processing:
    1. Generates a unique case number
    2. Assesses seriousness criteria
    3. Calculates quality/completeness score
    4. Determines reporting deadline
    """
    case_number = generate_case_number()

    # Assess seriousness
    events_data = [e.model_dump() for e in case_in.events]
    seriousness = assess_seriousness(case_in.narrative or "", events_data)

    # Calculate quality score
    case_dict = case_in.model_dump()
    case_dict["reporter_qualification"] = case_in.reporter_qualification
    case_dict["reporter_country"] = case_in.reporter_country
    quality = calculate_quality_score(case_dict)

    # Determine reporting deadline
    deadline_info = calculate_reporting_deadline(
        receipt_date=datetime.utcnow(),
        is_serious=seriousness["is_serious"],
        is_expected=False,  # Default to unexpected until expectedness is assessed
    )

    # Create case
    case = Case(
        case_number=case_number,
        status=CaseStatus.INTAKE,
        report_type=case_in.report_type,
        narrative=case_in.narrative,
        is_serious=seriousness["is_serious"],
        seriousness_criteria=seriousness["criteria_met"],
        reporter_qualification=case_in.reporter_qualification,
        reporter_name=case_in.reporter_name,
        reporter_email=case_in.reporter_email,
        reporter_country=case_in.reporter_country,
        quality_score=quality["completeness_score"],
        completeness_score=quality["completeness_score"],
        submission_deadline=deadline_info.get("deadline"),
        assigned_to=uuid.UUID(current_user.user_id) if current_user.user_id else None,
    )

    session.add(case)
    await session.flush()

    # Add patient
    if case_in.patient:
        patient = Patient(
            case_id=case.id,
            **case_in.patient.model_dump(),
        )
        session.add(patient)

    # Add drugs
    for drug_in in case_in.drugs:
        drug = CaseDrug(case_id=case.id, **drug_in.model_dump())
        session.add(drug)

    # Add events
    for event_in in case_in.events:
        event = AdverseEvent(case_id=case.id, **event_in.model_dump())
        session.add(event)

    await session.flush()

    return CaseResponse.model_validate(case)


@router.get("", response_model=CaseListResponse)
async def list_cases(
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = None,
    is_serious: bool | None = None,
) -> Any:
    """List cases with filtering and pagination."""
    query = select(Case)

    if status_filter:
        query = query.where(Case.status == status_filter)
    if is_serious is not None:
        query = query.where(Case.is_serious == is_serious)

    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total = (await session.execute(count_query)).scalar() or 0

    # Paginate
    query = query.order_by(Case.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await session.execute(query)
    cases = result.scalars().all()

    return CaseListResponse(
        cases=[CaseResponse.model_validate(c) for c in cases],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{case_id}", response_model=CaseDetailResponse)
async def get_case(
    case_id: uuid.UUID,
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Any:
    """Get case details including patient, drugs, and events."""
    case = await session.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


@router.patch("/{case_id}", response_model=CaseResponse)
async def update_case(
    case_id: uuid.UUID,
    case_update: CaseUpdate,
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Any:
    """Update a case's status, narrative, or assessment fields."""
    case = await session.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    update_data = case_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(case, field, value)

    case.updated_at = datetime.utcnow()
    await session.flush()

    return CaseResponse.model_validate(case)


@router.post("/{case_id}/follow-up", response_model=CaseResponse)
async def add_follow_up(
    case_id: uuid.UUID,
    follow_up: CaseCreate,
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Any:
    """Add follow-up information to an existing case."""
    original = await session.get(Case, case_id)
    if not original:
        raise HTTPException(status_code=404, detail="Original case not found")

    # Create follow-up case linked to original
    case_number = generate_case_number()
    follow_up_case = Case(
        case_number=case_number,
        status=CaseStatus.FOLLOW_UP,
        report_type=original.report_type,
        parent_case_id=original.id,
        version=original.version + 1,
        narrative=follow_up.narrative,
        is_serious=original.is_serious,
        seriousness_criteria=original.seriousness_criteria,
        reporter_qualification=follow_up.reporter_qualification or original.reporter_qualification,
        reporter_name=follow_up.reporter_name or original.reporter_name,
        reporter_country=follow_up.reporter_country or original.reporter_country,
    )
    session.add(follow_up_case)
    await session.flush()

    # Update original case status
    original.status = CaseStatus.FOLLOW_UP
    original.updated_at = datetime.utcnow()

    return CaseResponse.model_validate(follow_up_case)


@router.post("/{case_id}/triage")
async def triage_existing_case(
    case_id: uuid.UUID,
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    """Run triage on an existing case."""
    case = await session.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    case_data = {
        "narrative": case.narrative or "",
        "drugs": [],
        "events": [],
        "reporter_qualification": case.reporter_qualification,
        "reporter_country": case.reporter_country,
        "patient": {},
        "receipt_date": case.receipt_date,
    }

    result = triage_case(case_data)

    # Update case with triage results
    case.is_serious = result["seriousness"]["is_serious"]
    case.seriousness_criteria = result["seriousness"]["criteria_met"]
    case.quality_score = result["quality"]["completeness_score"]
    case.completeness_score = result["quality"]["completeness_score"]
    if result["reporting"]["deadline"]:
        case.submission_deadline = result["reporting"]["deadline"]
    case.status = CaseStatus.TRIAGE
    case.updated_at = datetime.utcnow()

    return result


@router.post("/process", response_model=AgentProcessResponse)
async def process_case_with_agent(
    request: AgentProcessRequest,
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Any:
    """Process a case using the AI agent for end-to-end automation.

    The agent will:
    1. Extract adverse events from the narrative
    2. Assess causality for each drug-event pair
    3. Triage the case
    4. Search relevant literature
    5. Generate regulatory narrative
    """
    from app.services.agent import run_pharmacovigilance_agent

    drugs_data = [d.model_dump() for d in request.drugs]

    result = await run_pharmacovigilance_agent(
        case_narrative=request.case_narrative,
        drugs=drugs_data,
        reporter_info=request.reporter_info,
    )

    # Create the case from agent results
    case_number = generate_case_number()
    case = Case(
        case_number=case_number,
        status=CaseStatus.PROCESSING,
        narrative=request.case_narrative,
        assigned_to=uuid.UUID(current_user.user_id),
    )
    session.add(case)
    await session.flush()

    return AgentProcessResponse(
        case_id=case.id,
        case_number=case_number,
        extracted_events=result.get("tool_results", []),
        causality_assessments=[],
        seriousness="unknown",
        expectedness="unknown",
        reportability={},
        narrative=request.case_narrative,
        signals_detected=[],
        literature_evidence=[],
        recommended_actions=["Review extracted events", "Verify causality assessments"],
        processing_time_ms=result.get("processing_time_ms", 0),
    )
