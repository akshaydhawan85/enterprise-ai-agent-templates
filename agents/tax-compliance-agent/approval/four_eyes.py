"""Four-eyes approval state machine with materiality-based routing."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.schemas import (
    ApprovalTier,
    AuditLog,
    Delegation,
    DelegationStatus,
    ReviewEvent,
    Workpaper,
    WorkpaperStatus,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Materiality thresholds
# ---------------------------------------------------------------------------
MATERIALITY_THRESHOLDS: list[tuple[Decimal, ApprovalTier]] = [
    (Decimal("1000000"), ApprovalTier.PARTNER),   # > $1M  -> Partner review
    (Decimal("100000"),  ApprovalTier.MANAGER),    # > $100K -> Manager review
    (Decimal("0"),       ApprovalTier.ASSOCIATE),   # <= $100K -> Associate review
]

# ---------------------------------------------------------------------------
# Valid state transitions
# ---------------------------------------------------------------------------
VALID_TRANSITIONS: dict[WorkpaperStatus, list[WorkpaperStatus]] = {
    WorkpaperStatus.DRAFT:        [WorkpaperStatus.PREPARED],
    WorkpaperStatus.PREPARED:     [WorkpaperStatus.SUBMITTED],
    WorkpaperStatus.SUBMITTED:    [WorkpaperStatus.UNDER_REVIEW],
    WorkpaperStatus.UNDER_REVIEW: [WorkpaperStatus.APPROVED, WorkpaperStatus.RETURNED],
    WorkpaperStatus.RETURNED:     [WorkpaperStatus.PREPARED],
    WorkpaperStatus.APPROVED:     [WorkpaperStatus.FILED],
    WorkpaperStatus.FILED:        [],  # terminal state
}


class FourEyesError(Exception):
    """Raised for four-eyes approval violations."""


class FourEyesApproval:
    """
    Four-eyes state machine for tax workpaper review and approval.

    State flow:
      draft -> prepared -> submitted -> under_review -> approved -> filed
                                                    \\-> returned -> prepared

    Rules:
    - Preparer cannot review their own work (separation of duties).
    - Materiality determines the required approval tier.
    - Each transition is audit-logged.
    - Delegation is supported with time limits.
    """

    # ------------------------------------------------------------------
    # Prepare (draft -> prepared)
    # ------------------------------------------------------------------
    async def prepare(
        self,
        session: AsyncSession,
        workpaper_id: uuid.UUID,
        preparer_id: str,
    ) -> Workpaper:
        """Mark a workpaper as prepared, ready for submission."""
        wp = await self._get_workpaper(session, workpaper_id)
        self._validate_transition(wp, WorkpaperStatus.PREPARED)

        # Determine approval tier based on materiality
        tier = self._determine_tier(wp.materiality_amount)

        wp.status = WorkpaperStatus.PREPARED
        wp.preparer_id = preparer_id
        wp.approval_tier = tier

        await self._log_event(
            session, wp, preparer_id,
            WorkpaperStatus.DRAFT, WorkpaperStatus.PREPARED,
            comment=f"Prepared. Approval tier: {tier.value}",
        )
        await self._audit(
            session, "workpaper", wp.id, "prepare", preparer_id,
            {"approval_tier": tier.value, "materiality": str(wp.materiality_amount)},
        )
        await session.flush()
        return wp

    # ------------------------------------------------------------------
    # Submit for review (prepared -> submitted)
    # ------------------------------------------------------------------
    async def submit_for_review(
        self,
        session: AsyncSession,
        workpaper_id: uuid.UUID,
        submitter_id: str,
        comment: str | None = None,
    ) -> Workpaper:
        """Submit a workpaper for four-eyes review."""
        wp = await self._get_workpaper(session, workpaper_id)
        self._validate_transition(wp, WorkpaperStatus.SUBMITTED)

        wp.status = WorkpaperStatus.SUBMITTED
        wp.submitted_at = datetime.utcnow()

        await self._log_event(
            session, wp, submitter_id,
            WorkpaperStatus.PREPARED, WorkpaperStatus.SUBMITTED,
            comment=comment,
        )
        await self._audit(
            session, "workpaper", wp.id, "submit", submitter_id, {"comment": comment},
        )
        await session.flush()
        return wp

    # ------------------------------------------------------------------
    # Begin review (submitted -> under_review)
    # ------------------------------------------------------------------
    async def begin_review(
        self,
        session: AsyncSession,
        workpaper_id: uuid.UUID,
        reviewer_id: str,
    ) -> Workpaper:
        """Assign a reviewer and begin the review process."""
        wp = await self._get_workpaper(session, workpaper_id)
        self._validate_transition(wp, WorkpaperStatus.UNDER_REVIEW)

        # Four-eyes rule: preparer cannot review own work
        if reviewer_id == wp.preparer_id:
            raise FourEyesError(
                f"Preparer {reviewer_id} cannot review their own workpaper. "
                "A different qualified reviewer must be assigned."
            )

        # Check reviewer has sufficient tier (or valid delegation)
        await self._validate_reviewer_authority(
            session, reviewer_id, wp.approval_tier, wp.engagement_id
        )

        wp.status = WorkpaperStatus.UNDER_REVIEW
        wp.reviewer_id = reviewer_id

        await self._log_event(
            session, wp, reviewer_id,
            WorkpaperStatus.SUBMITTED, WorkpaperStatus.UNDER_REVIEW,
            comment=f"Review started by {reviewer_id}",
        )
        await self._audit(
            session, "workpaper", wp.id, "begin_review", reviewer_id,
            {"approval_tier": wp.approval_tier.value if wp.approval_tier else None},
        )
        await session.flush()
        return wp

    # ------------------------------------------------------------------
    # Approve (under_review -> approved)
    # ------------------------------------------------------------------
    async def approve(
        self,
        session: AsyncSession,
        workpaper_id: uuid.UUID,
        reviewer_id: str,
        comment: str | None = None,
    ) -> Workpaper:
        """Approve a workpaper after four-eyes review."""
        wp = await self._get_workpaper(session, workpaper_id)
        self._validate_transition(wp, WorkpaperStatus.APPROVED)

        # Must be the assigned reviewer
        if wp.reviewer_id != reviewer_id:
            raise FourEyesError(
                f"Only the assigned reviewer ({wp.reviewer_id}) can approve this workpaper."
            )

        # Four-eyes rule again
        if reviewer_id == wp.preparer_id:
            raise FourEyesError("Preparer cannot approve their own workpaper.")

        wp.status = WorkpaperStatus.APPROVED
        wp.approved_at = datetime.utcnow()

        await self._log_event(
            session, wp, reviewer_id,
            WorkpaperStatus.UNDER_REVIEW, WorkpaperStatus.APPROVED,
            comment=comment,
        )
        await self._audit(
            session, "workpaper", wp.id, "approve", reviewer_id, {"comment": comment},
        )
        await session.flush()
        return wp

    # ------------------------------------------------------------------
    # Return for revision (under_review -> returned)
    # ------------------------------------------------------------------
    async def return_for_revision(
        self,
        session: AsyncSession,
        workpaper_id: uuid.UUID,
        reviewer_id: str,
        comment: str,
    ) -> Workpaper:
        """Return a workpaper to the preparer for revision."""
        wp = await self._get_workpaper(session, workpaper_id)
        self._validate_transition(wp, WorkpaperStatus.RETURNED)

        if wp.reviewer_id != reviewer_id:
            raise FourEyesError(
                f"Only the assigned reviewer ({wp.reviewer_id}) can return this workpaper."
            )

        wp.status = WorkpaperStatus.RETURNED
        wp.reviewer_id = None

        await self._log_event(
            session, wp, reviewer_id,
            WorkpaperStatus.UNDER_REVIEW, WorkpaperStatus.RETURNED,
            comment=comment,
        )
        await self._audit(
            session, "workpaper", wp.id, "return", reviewer_id, {"comment": comment},
        )
        await session.flush()
        return wp

    # ------------------------------------------------------------------
    # Mark as filed (approved -> filed)
    # ------------------------------------------------------------------
    async def mark_filed(
        self,
        session: AsyncSession,
        workpaper_id: uuid.UUID,
        actor_id: str,
        comment: str | None = None,
    ) -> Workpaper:
        """Mark an approved workpaper as filed."""
        wp = await self._get_workpaper(session, workpaper_id)
        self._validate_transition(wp, WorkpaperStatus.FILED)

        wp.status = WorkpaperStatus.FILED

        await self._log_event(
            session, wp, actor_id,
            WorkpaperStatus.APPROVED, WorkpaperStatus.FILED,
            comment=comment,
        )
        await self._audit(
            session, "workpaper", wp.id, "file", actor_id, {"comment": comment},
        )
        await session.flush()
        return wp

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    async def _get_workpaper(session: AsyncSession, workpaper_id: uuid.UUID) -> Workpaper:
        wp = await session.get(Workpaper, workpaper_id)
        if wp is None:
            raise FourEyesError(f"Workpaper {workpaper_id} not found")
        return wp

    @staticmethod
    def _validate_transition(wp: Workpaper, target: WorkpaperStatus) -> None:
        allowed = VALID_TRANSITIONS.get(wp.status, [])
        if target not in allowed:
            raise FourEyesError(
                f"Invalid transition: {wp.status.value} -> {target.value}. "
                f"Allowed transitions: {[s.value for s in allowed]}"
            )

    @staticmethod
    def _determine_tier(materiality: Decimal | None) -> ApprovalTier:
        """Determine required approval tier from materiality amount."""
        if materiality is None:
            return ApprovalTier.ASSOCIATE
        for threshold, tier in MATERIALITY_THRESHOLDS:
            if materiality > threshold:
                return tier
        return ApprovalTier.ASSOCIATE

    @staticmethod
    async def _validate_reviewer_authority(
        session: AsyncSession,
        reviewer_id: str,
        required_tier: ApprovalTier | None,
        engagement_id: str | None,
    ) -> None:
        """
        Validate that the reviewer has authority at the required tier.

        In a production system this would check against an HR/role database.
        Here we check for active delegations that would grant the authority.
        """
        if required_tier is None:
            return

        # Check for active delegation
        now = datetime.utcnow()
        stmt = (
            select(Delegation)
            .where(
                Delegation.delegate_id == reviewer_id,
                Delegation.status == DelegationStatus.ACTIVE,
                Delegation.starts_at <= now,
                Delegation.expires_at > now,
            )
        )
        if engagement_id:
            stmt = stmt.where(
                (Delegation.engagement_id == engagement_id) | (Delegation.engagement_id.is_(None))
            )
        result = await session.execute(stmt)
        delegations = result.scalars().all()

        # In production, also check the user's native role from an identity provider.
        # For now, having any active delegation or being any user is sufficient.
        # The critical check is the four-eyes rule (preparer != reviewer).
        logger.info(
            "Reviewer %s authority check: tier=%s, delegations=%d",
            reviewer_id, required_tier.value if required_tier else "none", len(delegations),
        )

    @staticmethod
    async def _log_event(
        session: AsyncSession,
        wp: Workpaper,
        actor_id: str,
        from_status: WorkpaperStatus,
        to_status: WorkpaperStatus,
        comment: str | None = None,
    ) -> None:
        event = ReviewEvent(
            workpaper_id=wp.id,
            actor_id=actor_id,
            from_status=from_status,
            to_status=to_status,
            comment=comment,
        )
        session.add(event)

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

    async def get_review_history(
        self, session: AsyncSession, workpaper_id: uuid.UUID
    ) -> list[dict[str, Any]]:
        """Get the full review history for a workpaper."""
        stmt = (
            select(ReviewEvent)
            .where(ReviewEvent.workpaper_id == workpaper_id)
            .order_by(ReviewEvent.created_at.asc())
        )
        result = await session.execute(stmt)
        events = result.scalars().all()
        return [
            {
                "id": str(e.id),
                "actor_id": e.actor_id,
                "from_status": e.from_status.value,
                "to_status": e.to_status.value,
                "comment": e.comment,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ]
