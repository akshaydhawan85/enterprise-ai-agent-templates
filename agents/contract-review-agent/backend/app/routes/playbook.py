"""Playbook rule management endpoints."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_attorney, require_legal
from app.database import get_db
from app.models import ClauseCategory, ContractType, PlaybookRule, User
from app.schemas import PlaybookRuleCreate, PlaybookRuleResponse, PlaybookRuleUpdate
from app.services.audit_service import AuditService

router = APIRouter(prefix="/playbook", tags=["playbook"])


@router.post("/rules", response_model=PlaybookRuleResponse, status_code=status.HTTP_201_CREATED)
async def create_rule(
    rule: PlaybookRuleCreate,
    user: User = Depends(require_attorney),
    db: AsyncSession = Depends(get_db),
):
    """Create a new playbook rule (attorney or admin only)."""
    db_rule = PlaybookRule(
        clause_type=rule.clause_type,
        contract_type=rule.contract_type,
        category=rule.category,
        preferred_position=rule.preferred_position,
        fallback_position=rule.fallback_position,
        reject_position=rule.reject_position,
        acceptable_range_min=rule.acceptable_range_min,
        acceptable_range_max=rule.acceptable_range_max,
        priority=rule.priority,
        template_language=rule.template_language,
        fallback_language=rule.fallback_language,
        created_by=user.id,
    )
    db.add(db_rule)
    await db.flush()

    audit_svc = AuditService(db)
    await audit_svc.log(
        action="playbook_rule_created",
        entity_type="playbook_rule",
        entity_id=str(db_rule.id),
        user_id=user.id,
        details={"clause_type": rule.clause_type, "category": rule.category.value},
    )
    return db_rule


@router.get("/rules", response_model=list[PlaybookRuleResponse])
async def list_rules(
    category: Optional[ClauseCategory] = None,
    contract_type: Optional[ContractType] = None,
    active_only: bool = True,
    user: User = Depends(require_legal),
    db: AsyncSession = Depends(get_db),
):
    """List playbook rules with optional filters."""
    query = select(PlaybookRule)
    if category:
        query = query.where(PlaybookRule.category == category)
    if contract_type:
        query = query.where(
            (PlaybookRule.contract_type == contract_type) | (PlaybookRule.contract_type.is_(None))
        )
    if active_only:
        query = query.where(PlaybookRule.is_active == True)
    query = query.order_by(PlaybookRule.priority.desc(), PlaybookRule.clause_type)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/rules/{rule_id}", response_model=PlaybookRuleResponse)
async def get_rule(
    rule_id: uuid.UUID,
    user: User = Depends(require_legal),
    db: AsyncSession = Depends(get_db),
):
    """Get a specific playbook rule."""
    result = await db.execute(select(PlaybookRule).where(PlaybookRule.id == rule_id))
    rule = result.scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail="Playbook rule not found")
    return rule


@router.patch("/rules/{rule_id}", response_model=PlaybookRuleResponse)
async def update_rule(
    rule_id: uuid.UUID,
    update: PlaybookRuleUpdate,
    user: User = Depends(require_attorney),
    db: AsyncSession = Depends(get_db),
):
    """Update a playbook rule."""
    result = await db.execute(select(PlaybookRule).where(PlaybookRule.id == rule_id))
    rule = result.scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail="Playbook rule not found")

    update_data = update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(rule, field, value)

    audit_svc = AuditService(db)
    await audit_svc.log(
        action="playbook_rule_updated",
        entity_type="playbook_rule",
        entity_id=str(rule_id),
        user_id=user.id,
        details={"updated_fields": list(update_data.keys())},
    )
    return rule


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_rule(
    rule_id: uuid.UUID,
    user: User = Depends(require_attorney),
    db: AsyncSession = Depends(get_db),
):
    """Delete a playbook rule (soft-delete by deactivation)."""
    result = await db.execute(select(PlaybookRule).where(PlaybookRule.id == rule_id))
    rule = result.scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail="Playbook rule not found")

    rule.is_active = False

    audit_svc = AuditService(db)
    await audit_svc.log(
        action="playbook_rule_deleted",
        entity_type="playbook_rule",
        entity_id=str(rule_id),
        user_id=user.id,
        details={"clause_type": rule.clause_type},
    )
