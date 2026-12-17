"""Matter and custodian management routes."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_associate, require_partner
from app.database import get_db
from app.models import Custodian, Document, DocumentStatus, Matter, MatterStatus, MatterType
from app.schemas import (
    CustodianCreate,
    CustodianResponse,
    MatterCreate,
    MatterResponse,
    MatterUpdate,
)

router = APIRouter()


@router.post("", response_model=MatterResponse, status_code=status.HTTP_201_CREATED)
async def create_matter(
    body: MatterCreate,
    user: Annotated[dict, Depends(require_partner)],
    db: AsyncSession = Depends(get_db),
):
    """Create a new matter / case."""
    matter = Matter(
        name=body.name,
        matter_number=body.matter_number,
        matter_type=MatterType(body.matter_type),
        description=body.description,
        client_name=body.client_name,
        opposing_party=body.opposing_party,
        court=body.court,
        case_number=body.case_number,
        issues=body.issues,
        key_date_ranges=body.key_date_ranges,
        created_by=user["id"],
    )
    db.add(matter)
    await db.flush()
    await db.refresh(matter)
    return _matter_to_response(matter)


@router.get("", response_model=list[MatterResponse])
async def list_matters(
    user: Annotated[dict, Depends(get_current_user)],
    status_filter: str | None = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db),
):
    """List all matters with optional status filter."""
    stmt = select(Matter).order_by(Matter.created_at.desc())
    if status_filter:
        stmt = stmt.where(Matter.status == MatterStatus(status_filter))
    result = await db.execute(stmt)
    matters = result.scalars().all()
    return [_matter_to_response(m) for m in matters]


@router.get("/{matter_id}", response_model=MatterResponse)
async def get_matter(
    matter_id: uuid.UUID,
    user: Annotated[dict, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """Get a single matter by ID."""
    matter = await _get_matter_or_404(db, matter_id)
    # Fetch counts
    doc_count_q = await db.execute(
        select(func.count()).where(Document.matter_id == matter_id)
    )
    reviewed_q = await db.execute(
        select(func.count()).where(
            Document.matter_id == matter_id,
            Document.status == DocumentStatus.REVIEWED,
        )
    )
    produced_q = await db.execute(
        select(func.count()).where(
            Document.matter_id == matter_id,
            Document.status == DocumentStatus.PRODUCED,
        )
    )
    resp = _matter_to_response(matter)
    resp.document_count = doc_count_q.scalar() or 0
    resp.reviewed_count = reviewed_q.scalar() or 0
    resp.produced_count = produced_q.scalar() or 0
    return resp


@router.patch("/{matter_id}", response_model=MatterResponse)
async def update_matter(
    matter_id: uuid.UUID,
    body: MatterUpdate,
    user: Annotated[dict, Depends(require_associate)],
    db: AsyncSession = Depends(get_db),
):
    """Update matter metadata."""
    matter = await _get_matter_or_404(db, matter_id)
    if body.name is not None:
        matter.name = body.name
    if body.status is not None:
        matter.status = MatterStatus(body.status)
    if body.description is not None:
        matter.description = body.description
    if body.issues is not None:
        matter.issues = body.issues
    if body.key_date_ranges is not None:
        matter.key_date_ranges = body.key_date_ranges
    await db.flush()
    await db.refresh(matter)
    return _matter_to_response(matter)


# ---------------------------------------------------------------------------
# Custodians
# ---------------------------------------------------------------------------

@router.post("/{matter_id}/custodians", response_model=CustodianResponse, status_code=status.HTTP_201_CREATED)
async def add_custodian(
    matter_id: uuid.UUID,
    body: CustodianCreate,
    user: Annotated[dict, Depends(require_associate)],
    db: AsyncSession = Depends(get_db),
):
    """Add a custodian to a matter."""
    await _get_matter_or_404(db, matter_id)
    custodian = Custodian(
        matter_id=matter_id,
        name=body.name,
        email=body.email,
        title=body.title,
        department=body.department,
        company=body.company,
        is_key_custodian=body.is_key_custodian,
        data_sources=body.data_sources,
        notes=body.notes,
    )
    db.add(custodian)
    await db.flush()
    await db.refresh(custodian)
    return CustodianResponse(
        id=custodian.id,
        matter_id=custodian.matter_id,
        name=custodian.name,
        email=custodian.email,
        title=custodian.title,
        department=custodian.department,
        company=custodian.company,
        is_key_custodian=custodian.is_key_custodian,
        collection_status=custodian.collection_status,
        data_sources=custodian.data_sources,
        document_count=0,
    )


@router.get("/{matter_id}/custodians", response_model=list[CustodianResponse])
async def list_custodians(
    matter_id: uuid.UUID,
    user: Annotated[dict, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """List all custodians for a matter."""
    result = await db.execute(
        select(Custodian).where(Custodian.matter_id == matter_id).order_by(Custodian.name)
    )
    return [
        CustodianResponse(
            id=c.id,
            matter_id=c.matter_id,
            name=c.name,
            email=c.email,
            title=c.title,
            department=c.department,
            company=c.company,
            is_key_custodian=c.is_key_custodian,
            collection_status=c.collection_status,
            data_sources=c.data_sources,
        )
        for c in result.scalars().all()
    ]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _get_matter_or_404(db: AsyncSession, matter_id: uuid.UUID) -> Matter:
    result = await db.execute(select(Matter).where(Matter.id == matter_id))
    matter = result.scalar_one_or_none()
    if not matter:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Matter not found")
    return matter


def _matter_to_response(matter: Matter) -> MatterResponse:
    return MatterResponse(
        id=matter.id,
        name=matter.name,
        matter_number=matter.matter_number,
        matter_type=matter.matter_type.value,
        status=matter.status.value,
        description=matter.description,
        client_name=matter.client_name,
        opposing_party=matter.opposing_party,
        court=matter.court,
        case_number=matter.case_number,
        issues=matter.issues or [],
        key_date_ranges=matter.key_date_ranges or {},
        created_at=matter.created_at,
    )
