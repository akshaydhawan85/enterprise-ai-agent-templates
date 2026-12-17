"""Well program management routes."""

from __future__ import annotations

import uuid
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_roles
from app.database import get_db
from app.models import User, UserRole, Well, WellStatus, WellType
from app.schemas import (
    AgentChatRequest,
    AgentChatResponse,
    FormationTopCreate,
    FormationTopResponse,
    WellCreate,
    WellListResponse,
    WellResponse,
    WellUpdate,
)
from app.services.agent import WellPlanningAgent
from app.services.audit_service import AuditService

router = APIRouter(prefix="/wells", tags=["Wells"])


@router.post("", response_model=WellResponse, status_code=status.HTTP_201_CREATED)
async def create_well(
    payload: WellCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WellResponse:
    """Create a new well program."""
    well = Well(
        **payload.model_dump(),
        created_by=current_user.id,
    )
    db.add(well)
    await db.flush()
    await db.refresh(well)
    await AuditService.log(db, current_user.id, "well", well.id, "created", {"name": well.name})
    return WellResponse.model_validate(well)


@router.get("", response_model=WellListResponse)
async def list_wells(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[WellStatus] = Query(None, alias="status"),
    well_type_filter: Optional[WellType] = Query(None, alias="well_type"),
    field_name: Optional[str] = None,
    search: Optional[str] = None,
) -> WellListResponse:
    """List wells with pagination and filtering."""
    query = select(Well)

    if status_filter:
        query = query.where(Well.status == status_filter)
    if well_type_filter:
        query = query.where(Well.well_type == well_type_filter)
    if field_name:
        query = query.where(Well.field_name.ilike(f"%{field_name}%"))
    if search:
        query = query.where(
            (Well.name.ilike(f"%{search}%"))
            | (Well.field_name.ilike(f"%{search}%"))
            | (Well.api_number.ilike(f"%{search}%"))
        )

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    query = query.order_by(Well.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    wells = result.scalars().all()

    return WellListResponse(
        wells=[WellResponse.model_validate(w) for w in wells],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{well_id}", response_model=WellResponse)
async def get_well(
    well_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WellResponse:
    """Retrieve a single well by ID."""
    result = await db.execute(select(Well).where(Well.id == well_id))
    well = result.scalar_one_or_none()
    if well is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Well not found")
    return WellResponse.model_validate(well)


@router.patch("/{well_id}", response_model=WellResponse)
async def update_well(
    well_id: uuid.UUID,
    payload: WellUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WellResponse:
    """Update well fields."""
    result = await db.execute(select(Well).where(Well.id == well_id))
    well = result.scalar_one_or_none()
    if well is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Well not found")

    changes = {}
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        old_value = getattr(well, field)
        if old_value != value:
            changes[field] = {"old": str(old_value), "new": str(value)}
            setattr(well, field, value)

    if changes:
        await db.flush()
        await db.refresh(well)
        await AuditService.log(db, current_user.id, "well", well.id, "updated", changes)

    return WellResponse.model_validate(well)


@router.delete("/{well_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_well(
    well_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a well and all associated data. Admin only."""
    result = await db.execute(select(Well).where(Well.id == well_id))
    well = result.scalar_one_or_none()
    if well is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Well not found")
    await AuditService.log(db, current_user.id, "well", well.id, "deleted", {"name": well.name})
    await db.delete(well)
    await db.flush()


@router.post("/{well_id}/formations", response_model=FormationTopResponse, status_code=status.HTTP_201_CREATED)
async def add_formation_top(
    well_id: uuid.UUID,
    payload: FormationTopCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FormationTopResponse:
    """Add a formation top to a well."""
    from app.models import FormationTop

    result = await db.execute(select(Well).where(Well.id == well_id))
    well = result.scalar_one_or_none()
    if well is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Well not found")

    formation = FormationTop(well_id=well_id, **payload.model_dump())
    db.add(formation)
    await db.flush()
    await db.refresh(formation)
    await AuditService.log(db, current_user.id, "formation_top", formation.id, "created", {"well_id": str(well_id), "name": payload.formation_name})
    return FormationTopResponse.model_validate(formation)


@router.get("/{well_id}/formations", response_model=list[FormationTopResponse])
async def list_formation_tops(
    well_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[FormationTopResponse]:
    """List all formation tops for a well ordered by depth."""
    from app.models import FormationTop

    result = await db.execute(
        select(FormationTop).where(FormationTop.well_id == well_id).order_by(FormationTop.top_depth_md_ft)
    )
    formations = result.scalars().all()
    return [FormationTopResponse.model_validate(f) for f in formations]


@router.post("/{well_id}/chat", response_model=AgentChatResponse)
async def chat_with_agent(
    well_id: uuid.UUID,
    payload: AgentChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AgentChatResponse:
    """Chat with the AI agent about a specific well."""
    result = await db.execute(select(Well).where(Well.id == well_id))
    well = result.scalar_one_or_none()
    if well is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Well not found")

    agent = WellPlanningAgent(db)
    response = await agent.chat(
        message=payload.message,
        well_id=well_id,
        user_id=current_user.id,
        context=payload.context,
    )
    return response
