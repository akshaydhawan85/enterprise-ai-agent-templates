"""Grant program management routes (NOFO/RFP)."""

from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_program_officer
from ..database import get_session
from ..models import AuditAction, GrantProgram, ProgramStatus, Application
from ..schemas import ProgramCreate, ProgramOut, ProgramUpdate
from ..services.audit_service import AuditService

router = APIRouter(prefix="/programs", tags=["programs"])


@router.post("/", response_model=ProgramOut, status_code=status.HTTP_201_CREATED)
async def create_program(
    payload: ProgramCreate,
    user: dict = Depends(require_program_officer),
    session: AsyncSession = Depends(get_session),
):
    """Create a new grant program (NOFO/RFP)."""
    program = GrantProgram(
        title=payload.title,
        nofo_number=payload.nofo_number,
        description=payload.description,
        funding_agency=payload.funding_agency,
        total_funding=payload.total_funding,
        min_award=payload.min_award,
        max_award=payload.max_award,
        cost_sharing_required=payload.cost_sharing_required,
        cost_sharing_ratio=payload.cost_sharing_ratio,
        eligible_entity_types=payload.eligible_entity_types,
        evaluation_criteria=payload.evaluation_criteria,
        program_specific_requirements=payload.program_specific_requirements,
        open_date=payload.open_date,
        close_date=payload.close_date,
        cfda_number=payload.cfda_number,
        created_by=user["user_id"],
    )
    session.add(program)
    await session.flush()
    await AuditService.log(session, AuditAction.CREATE, "program", str(program.id), user["user_id"])
    return program


@router.get("/", response_model=List[ProgramOut])
async def list_programs(
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    user: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List all grant programs with optional status filter."""
    query = select(GrantProgram)
    if status_filter:
        query = query.where(GrantProgram.status == status_filter)
    query = query.order_by(GrantProgram.created_at.desc()).offset(offset).limit(limit)
    result = await session.execute(query)
    return list(result.scalars().all())


@router.get("/{program_id}", response_model=ProgramOut)
async def get_program(
    program_id: uuid.UUID,
    user: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get a specific grant program by ID."""
    program = await session.get(GrantProgram, program_id)
    if not program:
        raise HTTPException(status_code=404, detail="Program not found")
    return program


@router.patch("/{program_id}", response_model=ProgramOut)
async def update_program(
    program_id: uuid.UUID,
    payload: ProgramUpdate,
    user: dict = Depends(require_program_officer),
    session: AsyncSession = Depends(get_session),
):
    """Update a grant program."""
    program = await session.get(GrantProgram, program_id)
    if not program:
        raise HTTPException(status_code=404, detail="Program not found")
    update_data = payload.model_dump(exclude_unset=True)
    if "status" in update_data:
        update_data["status"] = ProgramStatus(update_data["status"])
    for key, value in update_data.items():
        setattr(program, key, value)
    await session.flush()
    await AuditService.log(
        session, AuditAction.UPDATE, "program", str(program_id),
        user["user_id"], details={"updated_fields": list(update_data.keys())},
    )
    return program


@router.get("/{program_id}/stats")
async def program_stats(
    program_id: uuid.UUID,
    user: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get program statistics: application count, funding totals, score distribution."""
    program = await session.get(GrantProgram, program_id)
    if not program:
        raise HTTPException(status_code=404, detail="Program not found")

    count_q = select(func.count(Application.id)).where(Application.program_id == program_id)
    count_result = await session.execute(count_q)
    app_count = count_result.scalar() or 0

    sum_q = select(func.sum(Application.requested_amount)).where(Application.program_id == program_id)
    sum_result = await session.execute(sum_q)
    total_requested = sum_result.scalar() or 0

    avg_q = select(func.avg(Application.composite_score)).where(
        Application.program_id == program_id,
        Application.composite_score.isnot(None),
    )
    avg_result = await session.execute(avg_q)
    avg_score = avg_result.scalar()

    return {
        "program_id": str(program_id),
        "application_count": app_count,
        "total_requested": float(total_requested),
        "total_funding": program.total_funding,
        "oversubscription_ratio": round(float(total_requested) / program.total_funding, 2) if program.total_funding > 0 else 0,
        "average_score": round(float(avg_score), 2) if avg_score else None,
    }
