"""Audit trail and GVP compliance endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser, require_any_role, require_roles
from app.database import get_session
from app.models import AuditLog, UserRole
from app.schemas import AuditLogListResponse, AuditLogResponse
from app.services.audit_service import AuditTrail, GVPComplianceChecker

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=AuditLogListResponse)
async def list_audit_entries(
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
    entity_type: str | None = None,
    entity_id: str | None = None,
    action: str | None = None,
    user_id: uuid.UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
) -> Any:
    """List audit log entries with filtering."""
    query = select(AuditLog)

    if entity_type:
        query = query.where(AuditLog.entity_type == entity_type)
    if entity_id:
        query = query.where(AuditLog.entity_id == entity_id)
    if action:
        query = query.where(AuditLog.action == action)
    if user_id:
        query = query.where(AuditLog.user_id == user_id)

    count_query = select(func.count()).select_from(query.subquery())
    total = (await session.execute(count_query)).scalar() or 0

    query = query.order_by(AuditLog.timestamp.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await session.execute(query)
    entries = result.scalars().all()

    return AuditLogListResponse(
        entries=[AuditLogResponse.model_validate(e) for e in entries],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/entity/{entity_type}/{entity_id}")
async def get_entity_audit_trail(
    entity_type: str,
    entity_id: str,
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    """Get the complete audit trail for a specific entity."""
    query = (
        select(AuditLog)
        .where(AuditLog.entity_type == entity_type, AuditLog.entity_id == entity_id)
        .order_by(AuditLog.timestamp.asc())
    )
    result = await session.execute(query)
    entries = result.scalars().all()

    if not entries:
        return {
            "entity_type": entity_type,
            "entity_id": entity_id,
            "entries": [],
            "count": 0,
        }

    return {
        "entity_type": entity_type,
        "entity_id": entity_id,
        "entries": [AuditLogResponse.model_validate(e).model_dump() for e in entries],
        "count": len(entries),
    }


@router.post("/verify-chain")
async def verify_audit_chain(
    current_user: Annotated[
        CurrentUser,
        Depends(require_roles(UserRole.ADMIN.value)),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    entity_type: str | None = None,
    limit: int = Query(1000, ge=1, le=10000),
) -> dict[str, Any]:
    """Verify the hash chain integrity of audit records.

    Admin-only endpoint for GVP/21 CFR Part 11 compliance verification.
    """
    query = select(AuditLog).order_by(AuditLog.timestamp.asc()).limit(limit)
    if entity_type:
        query = query.where(AuditLog.entity_type == entity_type)

    result = await session.execute(query)
    entries = result.scalars().all()

    # Convert to dicts for verification
    records = []
    for entry in entries:
        records.append({
            "id": str(entry.id),
            "timestamp": entry.timestamp.isoformat() if entry.timestamp else "",
            "action": entry.action,
            "entity_type": entry.entity_type,
            "entity_id": entry.entity_id,
            "user_id": str(entry.user_id) if entry.user_id else None,
            "username": entry.username,
            "old_values": entry.old_values,
            "new_values": entry.new_values,
            "reason": entry.reason,
            "previous_hash": entry.previous_hash,
            "record_hash": entry.record_hash,
        })

    trail = AuditTrail()
    verification = trail.verify_chain(records)

    return verification


@router.post("/compliance-check")
async def run_compliance_check(
    current_user: Annotated[
        CurrentUser,
        Depends(require_roles(UserRole.ADMIN.value)),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: int = Query(1000, ge=1, le=10000),
) -> dict[str, Any]:
    """Run GVP and 21 CFR Part 11 compliance check on audit records.

    Admin-only endpoint.
    """
    query = select(AuditLog).order_by(AuditLog.timestamp.asc()).limit(limit)
    result = await session.execute(query)
    entries = result.scalars().all()

    records = []
    for entry in entries:
        records.append({
            "id": str(entry.id),
            "timestamp": entry.timestamp.isoformat() if entry.timestamp else "",
            "action": entry.action,
            "entity_type": entry.entity_type,
            "entity_id": entry.entity_id,
            "user_id": str(entry.user_id) if entry.user_id else None,
            "username": entry.username,
            "old_values": entry.old_values,
            "new_values": entry.new_values,
            "reason": entry.reason,
            "previous_hash": entry.previous_hash,
            "record_hash": entry.record_hash,
        })

    # GVP compliance check
    gvp_results = []
    for record in records:
        gvp_results.append(GVPComplianceChecker.check_record_compliance(record))

    gvp_compliant = sum(1 for r in gvp_results if r["is_compliant"])

    # 21 CFR Part 11 check
    cfr_result = GVPComplianceChecker.check_21cfr_part11(records)

    return {
        "records_checked": len(records),
        "gvp_compliance": {
            "compliant_records": gvp_compliant,
            "non_compliant_records": len(records) - gvp_compliant,
            "compliance_rate": round(gvp_compliant / len(records), 3) if records else 1.0,
        },
        "cfr_part11": cfr_result,
    }
