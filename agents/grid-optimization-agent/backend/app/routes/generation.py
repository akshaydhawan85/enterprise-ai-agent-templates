"""Generation asset management routes."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, get_current_user, require_dispatcher, require_operator
from ..database import get_session
from ..models import Generator, FuelType, GeneratorStatus
from ..schemas import GeneratorCreate, GeneratorOut, GeneratorUpdate
from ..services.audit_service import AuditService

router = APIRouter(prefix="/api/generation", tags=["generation"])


@router.get("/generators", response_model=list[GeneratorOut])
async def list_generators(
    fuel_type: FuelType | None = None,
    status_filter: GeneratorStatus | None = Query(None, alias="status"),
    zone_id: uuid.UUID | None = None,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """List all generators with optional filters."""
    stmt = select(Generator).order_by(Generator.name)
    if fuel_type:
        stmt = stmt.where(Generator.fuel_type == fuel_type)
    if status_filter:
        stmt = stmt.where(Generator.status == status_filter)
    if zone_id:
        stmt = stmt.where(Generator.zone_id == zone_id)
    result = await session.execute(stmt)
    return result.scalars().all()


@router.get("/generators/{generator_id}", response_model=GeneratorOut)
async def get_generator(
    generator_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Get a single generator by ID."""
    gen = await session.get(Generator, generator_id)
    if not gen:
        raise HTTPException(status_code=404, detail="Generator not found")
    return gen


@router.post("/generators", response_model=GeneratorOut, status_code=status.HTTP_201_CREATED)
async def create_generator(
    body: GeneratorCreate,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(require_operator),
):
    """Create a new generator asset."""
    gen = Generator(**body.model_dump())
    session.add(gen)
    audit = AuditService(session)
    await audit.log("create", "generator", str(gen.id), user.user_id, body.model_dump())
    await session.commit()
    await session.refresh(gen)
    return gen


@router.patch("/generators/{generator_id}", response_model=GeneratorOut)
async def update_generator(
    generator_id: uuid.UUID,
    body: GeneratorUpdate,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(require_dispatcher),
):
    """Update a generator (status, capacity, etc.)."""
    gen = await session.get(Generator, generator_id)
    if not gen:
        raise HTTPException(status_code=404, detail="Generator not found")
    updates = body.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(gen, field, value)
    audit = AuditService(session)
    await audit.log("update", "generator", str(generator_id), user.user_id, updates)
    await session.commit()
    await session.refresh(gen)
    return gen


@router.get("/summary")
async def generation_summary(
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Get generation fleet summary: total capacity by fuel type and status."""
    from sqlalchemy import func as sqlfunc

    stmt = (
        select(
            Generator.fuel_type,
            Generator.status,
            sqlfunc.count(Generator.id).label("count"),
            sqlfunc.sum(Generator.capacity_mw).label("total_capacity_mw"),
        )
        .group_by(Generator.fuel_type, Generator.status)
    )
    result = await session.execute(stmt)
    rows = result.all()

    summary = {}
    for fuel, gen_status, count, capacity in rows:
        key = fuel.value
        if key not in summary:
            summary[key] = {"total_capacity_mw": 0, "online_capacity_mw": 0, "units": 0, "online_units": 0}
        summary[key]["total_capacity_mw"] += capacity or 0
        summary[key]["units"] += count
        if gen_status == GeneratorStatus.ONLINE:
            summary[key]["online_capacity_mw"] += capacity or 0
            summary[key]["online_units"] += count

    return {"fleet_summary": summary}
