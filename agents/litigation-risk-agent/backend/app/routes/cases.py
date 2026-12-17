"""Case intake and management routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_permission, get_current_user
from app.database import get_db
from app.models import LitigationCase, CaseStatus, CaseType
from app.schemas import CaseCreate, CaseUpdate, CaseResponse, CaseListResponse
from app.services.audit_service import create_audit_entry

router = APIRouter(prefix="/cases", tags=["Cases"])


@router.post("", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
async def create_case(
    case_data: CaseCreate,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("cases:write")),
):
    """Create a new litigation case."""
    # Check for duplicate case number
    existing = await db.execute(
        select(LitigationCase).where(LitigationCase.case_number == case_data.case_number)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail=f"Case number {case_data.case_number} already exists")

    case = LitigationCase(
        id=uuid.uuid4(),
        case_number=case_data.case_number,
        title=case_data.title,
        case_type=CaseType(case_data.case_type),
        status=CaseStatus.INTAKE,
        plaintiff=case_data.plaintiff,
        defendant=case_data.defendant,
        court=case_data.court,
        judge=case_data.judge,
        jurisdiction_state=case_data.jurisdiction_state,
        jurisdiction_federal=case_data.jurisdiction_federal,
        jurisdiction_circuit=case_data.jurisdiction_circuit,
        fact_summary=case_data.fact_summary,
        claim_types=case_data.claim_types,
        key_issues=case_data.key_issues,
        claimed_damages=case_data.claimed_damages,
        business_unit=case_data.business_unit,
        outside_counsel=case_data.outside_counsel,
        lead_attorney=case_data.lead_attorney,
        filing_date=case_data.filing_date,
        discovery_deadline=case_data.discovery_deadline,
        trial_date=case_data.trial_date,
        notes=case_data.notes,
        created_by=user["user_id"],
    )
    db.add(case)
    await db.flush()

    await create_audit_entry(
        db=db,
        user_id=user["user_id"],
        action="create",
        resource_type="case",
        resource_id=str(case.id),
        case_id=case.id,
        details={"case_number": case.case_number, "case_type": case_data.case_type},
    )

    return case


@router.get("", response_model=CaseListResponse)
async def list_cases(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    case_type: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
    jurisdiction: str | None = None,
    search: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("cases:read")),
):
    """List cases with filtering and pagination."""
    query = select(LitigationCase)
    count_query = select(func.count(LitigationCase.id))

    if case_type:
        query = query.where(LitigationCase.case_type == CaseType(case_type))
        count_query = count_query.where(LitigationCase.case_type == CaseType(case_type))
    if status_filter:
        query = query.where(LitigationCase.status == CaseStatus(status_filter))
        count_query = count_query.where(LitigationCase.status == CaseStatus(status_filter))
    if jurisdiction:
        query = query.where(LitigationCase.jurisdiction_state == jurisdiction)
        count_query = count_query.where(LitigationCase.jurisdiction_state == jurisdiction)
    if search:
        search_filter = LitigationCase.title.ilike(f"%{search}%")
        query = query.where(search_filter)
        count_query = count_query.where(search_filter)

    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    offset = (page - 1) * page_size
    query = query.order_by(desc(LitigationCase.created_at)).offset(offset).limit(page_size)
    result = await db.execute(query)
    cases = list(result.scalars().all())

    return CaseListResponse(
        cases=[CaseResponse.model_validate(c) for c in cases],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{case_id}", response_model=CaseResponse)
async def get_case(
    case_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("cases:read")),
):
    """Get a specific case by ID."""
    result = await db.execute(select(LitigationCase).where(LitigationCase.id == case_id))
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


@router.patch("/{case_id}", response_model=CaseResponse)
async def update_case(
    case_id: uuid.UUID,
    updates: CaseUpdate,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("cases:write")),
):
    """Update a case."""
    result = await db.execute(select(LitigationCase).where(LitigationCase.id == case_id))
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    update_data = updates.model_dump(exclude_none=True)
    if "status" in update_data:
        update_data["status"] = CaseStatus(update_data["status"])
        if update_data["status"] in (CaseStatus.SETTLED, CaseStatus.CLOSED):
            update_data["closed_at"] = datetime.now(timezone.utc)

    for field, value in update_data.items():
        setattr(case, field, value)

    await db.flush()

    await create_audit_entry(
        db=db,
        user_id=user["user_id"],
        action="update",
        resource_type="case",
        resource_id=str(case.id),
        case_id=case.id,
        details={"updated_fields": list(update_data.keys())},
    )

    return case


@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_case(
    case_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("cases:delete")),
):
    """Delete a case (admin only)."""
    result = await db.execute(select(LitigationCase).where(LitigationCase.id == case_id))
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    await create_audit_entry(
        db=db,
        user_id=user["user_id"],
        action="delete",
        resource_type="case",
        resource_id=str(case.id),
        case_id=case.id,
        details={"case_number": case.case_number},
    )

    await db.delete(case)
