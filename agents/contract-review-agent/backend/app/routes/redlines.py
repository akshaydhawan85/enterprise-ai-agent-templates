"""Redline suggestion endpoints."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_legal
from app.database import get_db
from app.models import Contract, Redline, User
from app.schemas import RedlineAccept, RedlineResponse
from app.services.audit_service import AuditService

router = APIRouter(prefix="/redlines", tags=["redlines"])


@router.get("/{contract_id}", response_model=list[RedlineResponse])
async def get_redlines(
    contract_id: uuid.UUID,
    option_level: Optional[str] = None,
    accepted: Optional[bool] = None,
    user: User = Depends(require_legal),
    db: AsyncSession = Depends(get_db),
):
    """Get all redline suggestions for a contract."""
    query = select(Redline).where(Redline.contract_id == contract_id)
    if option_level:
        query = query.where(Redline.option_level == option_level)
    if accepted is not None:
        query = query.where(Redline.is_accepted == accepted)
    query = query.order_by(Redline.created_at)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/accept", response_model=RedlineResponse)
async def accept_redline(
    payload: RedlineAccept,
    user: User = Depends(require_legal),
    db: AsyncSession = Depends(get_db),
):
    """Accept or reject a redline suggestion."""
    result = await db.execute(select(Redline).where(Redline.id == payload.redline_id))
    redline = result.scalar_one_or_none()
    if not redline:
        raise HTTPException(status_code=404, detail="Redline not found")

    redline.is_accepted = payload.is_accepted
    redline.accepted_by = user.id

    audit_svc = AuditService(db)
    await audit_svc.log(
        action="redline_accepted" if payload.is_accepted else "redline_rejected",
        entity_type="redline",
        entity_id=str(redline.id),
        user_id=user.id,
        contract_id=redline.contract_id,
        details={"clause_id": str(redline.clause_id), "option_level": redline.option_level},
    )
    return redline


@router.post("/regenerate/{contract_id}", response_model=list[RedlineResponse])
async def regenerate_redlines(
    contract_id: uuid.UUID,
    clause_ids: Optional[list[uuid.UUID]] = None,
    user: User = Depends(require_legal),
    db: AsyncSession = Depends(get_db),
):
    """Regenerate redline suggestions for specific clauses or entire contract."""
    result = await db.execute(select(Contract).where(Contract.id == contract_id))
    contract = result.scalar_one_or_none()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")

    from app.services.redline_generator import RedlineGenerator
    generator = RedlineGenerator(db)
    redlines = await generator.generate_redlines(contract_id, clause_ids=clause_ids)
    return redlines
