"""
Attorney review workflow with state machine.

Implements a complete review lifecycle:
  draft -> in_review -> approved -> final
                     -> needs_revision -> (back to draft)
  Any state -> rejected

All transitions are logged with reviewer identity, comments, and timestamp.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.schemas import (
    AuditLog,
    Finding,
    FindingSeverity,
    FindingStatus,
    FindingVersion,
    Review,
    ReviewAction,
)
from review.versioning import FindingVersionService

logger = structlog.get_logger()


# Valid state transitions
VALID_TRANSITIONS: dict[FindingStatus, dict[ReviewAction, FindingStatus]] = {
    FindingStatus.DRAFT: {
        ReviewAction.SUBMITTED: FindingStatus.IN_REVIEW,
        ReviewAction.REJECTED: FindingStatus.REJECTED,
    },
    FindingStatus.IN_REVIEW: {
        ReviewAction.APPROVED: FindingStatus.APPROVED,
        ReviewAction.REVISION_REQUESTED: FindingStatus.NEEDS_REVISION,
        ReviewAction.REJECTED: FindingStatus.REJECTED,
    },
    FindingStatus.NEEDS_REVISION: {
        ReviewAction.SUBMITTED: FindingStatus.IN_REVIEW,
        ReviewAction.REJECTED: FindingStatus.REJECTED,
    },
    FindingStatus.APPROVED: {
        ReviewAction.FINALIZED: FindingStatus.FINAL,
        ReviewAction.REVISION_REQUESTED: FindingStatus.NEEDS_REVISION,
    },
    FindingStatus.FINAL: {
        # Final findings can be re-opened for revision in exceptional cases
        ReviewAction.REVISION_REQUESTED: FindingStatus.NEEDS_REVISION,
    },
    FindingStatus.REJECTED: {
        # Rejected findings can be re-submitted
        ReviewAction.SUBMITTED: FindingStatus.IN_REVIEW,
    },
}

# Roles allowed to perform each action
ACTION_REQUIRED_ROLES: dict[ReviewAction, list[str]] = {
    ReviewAction.SUBMITTED: ["associate", "agent", "attorney", "admin"],
    ReviewAction.APPROVED: ["attorney", "admin"],
    ReviewAction.REVISION_REQUESTED: ["attorney", "admin"],
    ReviewAction.REJECTED: ["attorney", "admin"],
    ReviewAction.FINALIZED: ["attorney", "admin"],
}


class ReviewWorkflowService:
    """Manages the attorney review workflow for findings."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.version_service = FindingVersionService(db)

    async def submit_for_review(
        self,
        finding_id: str,
        submitted_by: str,
        comments: str | None = None,
    ) -> Finding:
        """Submit a draft or revised finding for attorney review."""
        return await self._transition(
            finding_id=finding_id,
            action=ReviewAction.SUBMITTED,
            reviewer_id=submitted_by,
            reviewer_name=submitted_by,
            comments=comments,
        )

    async def approve(
        self,
        finding_id: str,
        reviewer_id: str,
        reviewer_name: str,
        comments: str | None = None,
    ) -> Finding:
        """Approve a finding after attorney review."""
        finding = await self._transition(
            finding_id=finding_id,
            action=ReviewAction.APPROVED,
            reviewer_id=reviewer_id,
            reviewer_name=reviewer_name,
            comments=comments,
        )
        # Record approval metadata
        finding.approved_by = reviewer_name
        finding.approved_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(finding)
        return finding

    async def request_revision(
        self,
        finding_id: str,
        reviewer_id: str,
        reviewer_name: str,
        revision_instructions: str,
        comments: str | None = None,
    ) -> Finding:
        """Request revisions to a finding."""
        if not revision_instructions.strip():
            raise ValueError("Revision instructions are required.")

        finding = await self._transition(
            finding_id=finding_id,
            action=ReviewAction.REVISION_REQUESTED,
            reviewer_id=reviewer_id,
            reviewer_name=reviewer_name,
            comments=comments,
            revision_instructions=revision_instructions,
        )
        finding.attorney_notes = revision_instructions
        await self.db.commit()
        await self.db.refresh(finding)
        return finding

    async def reject(
        self,
        finding_id: str,
        reviewer_id: str,
        reviewer_name: str,
        comments: str,
    ) -> Finding:
        """Reject a finding (e.g., false positive, not material)."""
        if not comments.strip():
            raise ValueError("Rejection reason is required.")

        return await self._transition(
            finding_id=finding_id,
            action=ReviewAction.REJECTED,
            reviewer_id=reviewer_id,
            reviewer_name=reviewer_name,
            comments=comments,
        )

    async def finalize(
        self,
        finding_id: str,
        reviewer_id: str,
        reviewer_name: str,
        comments: str | None = None,
    ) -> Finding:
        """Finalize an approved finding for inclusion in the report."""
        return await self._transition(
            finding_id=finding_id,
            action=ReviewAction.FINALIZED,
            reviewer_id=reviewer_id,
            reviewer_name=reviewer_name,
            comments=comments,
        )

    async def _transition(
        self,
        finding_id: str,
        action: ReviewAction,
        reviewer_id: str,
        reviewer_name: str,
        comments: str | None = None,
        revision_instructions: str | None = None,
    ) -> Finding:
        """Execute a state transition on a finding."""
        finding = await self.db.get(Finding, finding_id)
        if not finding:
            raise ValueError(f"Finding {finding_id} not found.")

        current_status = finding.status

        # Validate the transition
        allowed_transitions = VALID_TRANSITIONS.get(current_status, {})
        new_status = allowed_transitions.get(action)

        if new_status is None:
            raise ValueError(
                f"Invalid transition: cannot perform '{action.value}' on finding "
                f"in status '{current_status.value}'. "
                f"Allowed actions: {list(allowed_transitions.keys())}"
            )

        # Create a version snapshot before the change
        await self.version_service.create_version(
            finding=finding,
            change_reason=f"{action.value}: {comments or 'No comment'}",
            changed_by=reviewer_name,
        )

        # Apply the transition
        old_status = finding.status
        finding.status = new_status
        finding.current_version += 1

        # Create the review record
        review = Review(
            finding_id=finding_id,
            reviewer_id=reviewer_id,
            reviewer_name=reviewer_name,
            action=action,
            comments=comments,
            revision_instructions=revision_instructions,
            version_reviewed=finding.current_version - 1,
        )
        self.db.add(review)

        # Audit log
        audit_entry = AuditLog(
            deal_room_id=finding.deal_room_id,
            user_id=reviewer_id,
            action=f"finding.{action.value}",
            resource_type="finding",
            resource_id=finding_id,
            details={
                "old_status": old_status.value,
                "new_status": new_status.value,
                "version": finding.current_version,
                "comments": comments,
            },
        )
        self.db.add(audit_entry)

        await self.db.commit()
        await self.db.refresh(finding)

        logger.info(
            "finding_status_transition",
            finding_id=finding_id,
            action=action.value,
            old_status=old_status.value,
            new_status=new_status.value,
            reviewer=reviewer_name,
            version=finding.current_version,
        )

        return finding

    async def get_review_history(self, finding_id: str) -> list[Review]:
        """Get the complete review history for a finding."""
        result = await self.db.execute(
            select(Review)
            .where(Review.finding_id == finding_id)
            .order_by(Review.created_at)
        )
        return list(result.scalars())

    async def get_pending_reviews(
        self,
        deal_room_id: str,
        reviewer_id: str | None = None,
    ) -> list[Finding]:
        """Get findings awaiting review."""
        query = select(Finding).where(
            Finding.deal_room_id == deal_room_id,
            Finding.status == FindingStatus.IN_REVIEW,
        )
        result = await self.db.execute(query)
        return list(result.scalars())

    async def bulk_submit(
        self,
        finding_ids: list[str],
        submitted_by: str,
    ) -> list[Finding]:
        """Submit multiple findings for review at once."""
        findings = []
        for fid in finding_ids:
            try:
                finding = await self.submit_for_review(fid, submitted_by)
                findings.append(finding)
            except ValueError as e:
                logger.warning("bulk_submit_skip", finding_id=fid, error=str(e))
        return findings
