"""Audit trail endpoints."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_admin, require_legal
from app.database import get_db
from app.models import AuditEntry, User
from app.schemas import AuditEntryResponse, AuditLogResponse
from app.services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/contract/{contract_id}", response_model=AuditLogResponse)
async def get_contract_audit_log(
    contract_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    user: User = Depends(require_legal),
    db: AsyncSession = Depends(get_db),
):
    """Get audit log for a specific contract with chain validation."""
    audit_svc = AuditService(db)
    entries = await audit_svc.get_entries_for_contract(contract_id, page=page, page_size=page_size)
    total = await audit_svc.count_entries_for_contract(contract_id)
    chain_valid = await audit_svc.validate_chain(contract_id)

    return AuditLogResponse(
        entries=entries,
        total=total,
        chain_valid=chain_valid,
    )


@router.get("/entity/{entity_type}/{entity_id}", response_model=list[AuditEntryResponse])
async def get_entity_audit_log(
    entity_type: str,
    entity_id: str,
    user: User = Depends(require_legal),
    db: AsyncSession = Depends(get_db),
):
    """Get audit log for a specific entity."""
    result = await db.execute(
        select(AuditEntry)
        .where(AuditEntry.entity_type == entity_type, AuditEntry.entity_id == entity_id)
        .order_by(AuditEntry.created_at)
    )
    return result.scalars().all()


@router.get("/validate/{contract_id}")
async def validate_audit_chain(
    contract_id: uuid.UUID,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Validate the integrity of the audit chain for a contract."""
    audit_svc = AuditService(db)
    is_valid = await audit_svc.validate_chain(contract_id)
    broken_links = await audit_svc.find_broken_links(contract_id) if not is_valid else []
    return {
        "contract_id": str(contract_id),
        "chain_valid": is_valid,
        "broken_links": broken_links,
    }


@router.get("/recent", response_model=list[AuditEntryResponse])
async def get_recent_audit_entries(
    limit: int = Query(50, ge=1, le=200),
    action: Optional[str] = None,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Get recent audit entries across all contracts (admin only)."""
    query = select(AuditEntry)
    if action:
        query = query.where(AuditEntry.action == action)
    query = query.order_by(AuditEntry.created_at.desc()).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()
