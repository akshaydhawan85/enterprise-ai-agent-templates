"""Delegation rules for approval authority with time-bounded, audit-logged transfers."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from models.schemas import (
    ApprovalTier,
    AuditLog,
    Delegation,
    DelegationStatus,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Delegation rules: who can delegate to whom
# ---------------------------------------------------------------------------
# A user at a given tier can delegate to users at the same or one-lower tier.
DELEGATION_RULES: dict[ApprovalTier, list[ApprovalTier]] = {
    ApprovalTier.PARTNER:   [ApprovalTier.PARTNER, ApprovalTier.MANAGER],
    ApprovalTier.MANAGER:   [ApprovalTier.MANAGER, ApprovalTier.ASSOCIATE],
    ApprovalTier.ASSOCIATE: [],  # Associates cannot delegate
}

# Maximum delegation duration
MAX_DELEGATION_DAYS = 90


class DelegationError(Exception):
    """Raised for delegation rule violations."""


class DelegationManager:
    """
    Manages delegation of approval authority.

    Rules:
    - Partners can delegate to partners or managers.
    - Managers can delegate to managers or associates.
    - Associates cannot delegate.
    - Delegations are time-bounded (max 90 days).
    - Every delegation action is audit-logged.
    - Delegations can be scoped to a specific engagement or be global.
    """

    async def create_delegation(
        self,
        session: AsyncSession,
        *,
        delegator_id: str,
        delegator_tier: ApprovalTier,
        delegate_id: str,
        delegate_tier: ApprovalTier,
        engagement_id: str | None = None,
        starts_at: datetime | None = None,
        expires_at: datetime | None = None,
        reason: str,
    ) -> Delegation:
        """
        Create a new delegation.

        Validates delegation rules and time bounds.
        """
        # Validate that delegator can delegate
        allowed_targets = DELEGATION_RULES.get(delegator_tier, [])
        if not allowed_targets:
            raise DelegationError(
                f"Users at tier {delegator_tier.value} cannot delegate approval authority."
            )

        # Validate that delegate's tier is eligible
        if delegate_tier not in allowed_targets:
            raise DelegationError(
                f"A {delegator_tier.value} cannot delegate to a {delegate_tier.value}. "
                f"Allowed: {[t.value for t in allowed_targets]}"
            )

        # Cannot delegate to self
        if delegator_id == delegate_id:
            raise DelegationError("Cannot delegate to yourself.")

        # Time bounds
        now = datetime.utcnow()
        if starts_at is None:
            starts_at = now
        if expires_at is None:
            expires_at = starts_at + timedelta(days=30)

        # Validate duration
        duration = (expires_at - starts_at).days
        if duration > MAX_DELEGATION_DAYS:
            raise DelegationError(
                f"Delegation duration ({duration} days) exceeds maximum of {MAX_DELEGATION_DAYS} days."
            )
        if duration <= 0:
            raise DelegationError("Delegation expiry must be after start time.")

        # Check for existing active delegation for same pair/engagement
        existing = await self._find_active_delegation(
            session, delegator_id, delegate_id, engagement_id
        )
        if existing:
            raise DelegationError(
                f"Active delegation already exists (id={existing.id}). "
                "Revoke the existing delegation before creating a new one."
            )

        delegation = Delegation(
            delegator_id=delegator_id,
            delegate_id=delegate_id,
            approval_tier=delegator_tier,
            engagement_id=engagement_id,
            starts_at=starts_at,
            expires_at=expires_at,
            status=DelegationStatus.ACTIVE,
            reason=reason,
        )
        session.add(delegation)
        await session.flush()  # assigns delegation.id, which the audit entry needs

        # Audit log
        await self._audit(
            session, "delegation", delegation.id, "create", delegator_id,
            {
                "delegate_id": delegate_id,
                "delegator_tier": delegator_tier.value,
                "delegate_tier": delegate_tier.value,
                "engagement_id": engagement_id,
                "starts_at": starts_at.isoformat(),
                "expires_at": expires_at.isoformat(),
                "reason": reason,
            },
        )
        await session.flush()
        logger.info(
            "Delegation created: %s -> %s (tier=%s, expires=%s)",
            delegator_id, delegate_id, delegator_tier.value, expires_at.isoformat(),
        )
        return delegation

    async def revoke_delegation(
        self,
        session: AsyncSession,
        delegation_id: uuid.UUID,
        revoker_id: str,
        reason: str,
    ) -> Delegation:
        """Revoke an active delegation."""
        delegation = await session.get(Delegation, delegation_id)
        if delegation is None:
            raise DelegationError(f"Delegation {delegation_id} not found")

        if delegation.status != DelegationStatus.ACTIVE:
            raise DelegationError(
                f"Delegation is already {delegation.status.value}; cannot revoke."
            )

        # Only the delegator or an admin can revoke
        # (In production, check admin role as well)
        if revoker_id != delegation.delegator_id:
            raise DelegationError(
                f"Only the delegator ({delegation.delegator_id}) can revoke this delegation."
            )

        delegation.status = DelegationStatus.REVOKED

        await self._audit(
            session, "delegation", delegation.id, "revoke", revoker_id,
            {"reason": reason},
        )
        await session.flush()
        logger.info("Delegation %s revoked by %s", delegation_id, revoker_id)
        return delegation

    async def expire_stale_delegations(self, session: AsyncSession) -> int:
        """Expire all delegations past their expiry date. Returns count."""
        now = datetime.utcnow()
        stmt = (
            select(Delegation)
            .where(
                Delegation.status == DelegationStatus.ACTIVE,
                Delegation.expires_at <= now,
            )
        )
        result = await session.execute(stmt)
        stale = result.scalars().all()

        for d in stale:
            d.status = DelegationStatus.EXPIRED
            await self._audit(
                session, "delegation", d.id, "expire", "system",
                {"expired_at": now.isoformat()},
            )

        await session.flush()
        logger.info("Expired %d stale delegations", len(stale))
        return len(stale)

    async def get_active_delegations(
        self,
        session: AsyncSession,
        user_id: str,
        role: str = "delegate",
    ) -> list[Delegation]:
        """
        Get active delegations for a user.

        role="delegate" — delegations where the user is the delegate (received).
        role="delegator" — delegations where the user is the delegator (given).
        """
        now = datetime.utcnow()
        if role == "delegate":
            filter_col = Delegation.delegate_id
        else:
            filter_col = Delegation.delegator_id

        stmt = (
            select(Delegation)
            .where(
                filter_col == user_id,
                Delegation.status == DelegationStatus.ACTIVE,
                Delegation.starts_at <= now,
                Delegation.expires_at > now,
            )
            .order_by(Delegation.expires_at.asc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def check_authority(
        self,
        session: AsyncSession,
        user_id: str,
        required_tier: ApprovalTier,
        engagement_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Check whether a user has authority at the required tier,
        either natively or via delegation.
        """
        delegations = await self.get_active_delegations(session, user_id, role="delegate")

        matching = []
        for d in delegations:
            # Delegation must be for the required tier or higher
            tier_order = {ApprovalTier.PARTNER: 3, ApprovalTier.MANAGER: 2, ApprovalTier.ASSOCIATE: 1}
            if tier_order.get(d.approval_tier, 0) >= tier_order.get(required_tier, 0):
                # Check engagement scope
                if d.engagement_id is None or d.engagement_id == engagement_id:
                    matching.append({
                        "delegation_id": str(d.id),
                        "delegator_id": d.delegator_id,
                        "tier": d.approval_tier.value,
                        "expires_at": d.expires_at.isoformat(),
                    })

        return {
            "user_id": user_id,
            "required_tier": required_tier.value,
            "has_delegation": len(matching) > 0,
            "delegations": matching,
        }

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @staticmethod
    async def _find_active_delegation(
        session: AsyncSession,
        delegator_id: str,
        delegate_id: str,
        engagement_id: str | None,
    ) -> Delegation | None:
        now = datetime.utcnow()
        conditions = [
            Delegation.delegator_id == delegator_id,
            Delegation.delegate_id == delegate_id,
            Delegation.status == DelegationStatus.ACTIVE,
            Delegation.expires_at > now,
        ]
        if engagement_id:
            conditions.append(
                (Delegation.engagement_id == engagement_id) | (Delegation.engagement_id.is_(None))
            )
        stmt = select(Delegation).where(and_(*conditions))
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def _audit(
        session: AsyncSession,
        entity_type: str,
        entity_id: uuid.UUID,
        action: str,
        actor_id: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        log = AuditLog(
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            actor_id=actor_id,
            details=details or {},
        )
        session.add(log)
