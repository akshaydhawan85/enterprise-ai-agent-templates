"""CAPA workflow management API routes."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_quality_manager
from ..database import get_db
from ..models import CAPA, CAPAStatus, User
from ..schemas import CAPACreate, CAPAOut, CAPAUpdate
from ..services.audit_service import log_action

router = APIRouter(prefix="/capas", tags=["CAPA"])


def _generate_capa_number() -> str:
    return f"CAPA-{datetime.utcnow().strftime('%Y%m%d')}-{uuid4().hex[:6].upper()}"


@router.post("/", response_model=CAPAOut, status_code=status.HTTP_201_CREATED)
async def create_capa(
    data: CAPACreate,
    user: Annotated[User, Depends(require_quality_manager)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    capa = CAPA(
        capa_number=_generate_capa_number(),
        title=data.title,
        defect_id=data.defect_id,
        priority=data.priority,
        owner_id=data.owner_id,
        supplier_id=data.supplier_id,
        due_date=data.due_date,
    )
    db.add(capa)
    await db.flush()
    await log_action(db, "create", "capa", capa.id, user.id, {"capa_number": capa.capa_number, "title": data.title})
    return capa


@router.get("/", response_model=list[CAPAOut])
async def list_capas(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: CAPAStatus | None = None,
    owner_id: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
):
    query = select(CAPA).order_by(CAPA.created_at.desc())
    if status_filter:
        query = query.where(CAPA.status == status_filter)
    if owner_id:
        query = query.where(CAPA.owner_id == owner_id)
    query = query.offset(offset).limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


@router.get("/stats")
async def capa_stats(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    total = (await db.execute(select(func.count(CAPA.id)))).scalar() or 0
    open_count = (await db.execute(
        select(func.count(CAPA.id)).where(CAPA.status.notin_([CAPAStatus.CLOSED, CAPAStatus.VERIFIED]))
    )).scalar() or 0
    closed = (await db.execute(
        select(func.count(CAPA.id)).where(CAPA.status.in_([CAPAStatus.CLOSED, CAPAStatus.VERIFIED]))
    )).scalar() or 0
    overdue = (await db.execute(
        select(func.count(CAPA.id)).where(
            CAPA.due_date < datetime.utcnow(),
            CAPA.status.notin_([CAPAStatus.CLOSED, CAPAStatus.VERIFIED]),
        )
    )).scalar() or 0
    return {"total": total, "open": open_count, "closed": closed, "overdue": overdue}


@router.get("/{capa_id}", response_model=CAPAOut)
async def get_capa(
    capa_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(CAPA).where(CAPA.id == capa_id))
    capa = result.scalar_one_or_none()
    if not capa:
        raise HTTPException(status_code=404, detail="CAPA not found")
    return capa


@router.patch("/{capa_id}", response_model=CAPAOut)
async def update_capa(
    capa_id: str,
    data: CAPAUpdate,
    user: Annotated[User, Depends(require_quality_manager)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(CAPA).where(CAPA.id == capa_id))
    capa = result.scalar_one_or_none()
    if not capa:
        raise HTTPException(status_code=404, detail="CAPA not found")

    update_data = data.model_dump(exclude_none=True)
    for field, value in update_data.items():
        setattr(capa, field, value)

    if data.status in (CAPAStatus.CLOSED, CAPAStatus.VERIFIED):
        capa.closed_at = datetime.utcnow()

    capa.updated_at = datetime.utcnow()
    await db.flush()
    await log_action(db, "update", "capa", capa_id, user.id, {"fields_updated": list(update_data.keys())})
    return capa


@router.delete("/{capa_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_capa(
    capa_id: str,
    user: Annotated[User, Depends(require_quality_manager)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(CAPA).where(CAPA.id == capa_id))
    capa = result.scalar_one_or_none()
    if not capa:
        raise HTTPException(status_code=404, detail="CAPA not found")
    await db.delete(capa)
    await log_action(db, "delete", "capa", capa_id, user.id)
