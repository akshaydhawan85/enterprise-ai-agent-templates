"""
Prior Authorization Agent — Review Workflow State Machine
Manages prior auth lifecycle: draft -> submitted -> in_review -> approved/denied/appeal.
Enforces valid state transitions and records all changes in the audit trail.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from auth.audit_trail import audit_trail
from integrations.auth_db import db
from models.schemas import (
    AuthRequest,
    AuthStatus,
    PayerDecision,
    TurnaroundRecord,
)


# -- Valid State Transitions -------------------------------------------------

VALID_TRANSITIONS: dict[AuthStatus, set[AuthStatus]] = {
    AuthStatus.DRAFT: {AuthStatus.SUBMITTED, AuthStatus.CANCELLED},
    AuthStatus.SUBMITTED: {AuthStatus.IN_REVIEW, AuthStatus.APPROVED, AuthStatus.DENIED, AuthStatus.CANCELLED},
    AuthStatus.IN_REVIEW: {AuthStatus.APPROVED, AuthStatus.DENIED, AuthStatus.CANCELLED},
    AuthStatus.APPROVED: {AuthStatus.EXPIRED},
    AuthStatus.DENIED: {AuthStatus.APPEAL, AuthStatus.CANCELLED},
    AuthStatus.APPEAL: {AuthStatus.APPROVED, AuthStatus.DENIED, AuthStatus.IN_REVIEW},
    AuthStatus.EXPIRED: set(),  # Terminal
    AuthStatus.CANCELLED: set(),  # Terminal
}


class InvalidTransitionError(Exception):
    """Raised when an invalid state transition is attempted."""

    def __init__(self, current: AuthStatus, target: AuthStatus):
        self.current = current
        self.target = target
        super().__init__(
            f"Invalid auth request transition from '{current.value}' to '{target.value}'. "
            f"Valid transitions from '{current.value}': "
            f"{', '.join(s.value for s in VALID_TRANSITIONS.get(current, set()))}"
        )


class ReviewWorkflow:
    """State machine for prior auth request lifecycle management."""

    def can_transition(self, current: AuthStatus, target: AuthStatus) -> bool:
        """Check if a state transition is valid."""
        return target in VALID_TRANSITIONS.get(current, set())

    def get_valid_transitions(self, current: AuthStatus) -> list[AuthStatus]:
        """Get all valid transitions from a given state."""
        return list(VALID_TRANSITIONS.get(current, set()))

    async def transition(
        self,
        auth_id: str,
        target_status: AuthStatus,
        actor: str,
        reason: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> AuthRequest:
        """Transition an auth request to a new status."""
        auth_req = await db.get_auth_request(auth_id)
        if auth_req is None:
            raise ValueError(f"Auth request '{auth_id}' not found.")

        if not self.can_transition(auth_req.status, target_status):
            raise InvalidTransitionError(auth_req.status, target_status)

        previous_status = auth_req.status

        update_fields: dict[str, Any] = {"status": target_status}
        if target_status == AuthStatus.SUBMITTED:
            update_fields["submitted_at"] = datetime.utcnow()
        elif target_status == AuthStatus.APPROVED:
            update_fields["payer_decision"] = PayerDecision.APPROVED
            update_fields["payer_response_date"] = datetime.utcnow()
        elif target_status == AuthStatus.DENIED:
            update_fields["payer_decision"] = PayerDecision.DENIED
            update_fields["payer_response_date"] = datetime.utcnow()

        await db.update_auth_request(auth_id, **update_fields)

        await audit_trail.record(
            entity_type="auth_request",
            entity_id=auth_id,
            action="status_changed",
            actor=actor,
            previous_state={"status": previous_status.value},
            new_state={"status": target_status.value},
            metadata={
                "reason": reason,
                **(metadata or {}),
            },
        )

        # Update turnaround record if resolved
        if target_status in (AuthStatus.APPROVED, AuthStatus.DENIED):
            tr = db.turnaround_records.get(auth_id)
            if tr:
                now = datetime.utcnow()
                elapsed = (now - tr.submitted_at).total_seconds() / 3600
                within_sla = elapsed <= tr.sla_hours
                await db.update_turnaround_record(
                    auth_id,
                    resolved_at=now,
                    elapsed_hours=round(elapsed, 1),
                    within_sla=within_sla,
                )

        return await db.get_auth_request(auth_id)

    async def submit(self, auth_id: str, actor: str) -> AuthRequest:
        """Submit a draft auth request to the payer."""
        return await self.transition(
            auth_id, AuthStatus.SUBMITTED, actor, reason="Submitted to payer"
        )

    async def approve(self, auth_id: str, actor: str, reason: Optional[str] = None) -> AuthRequest:
        """Approve an auth request."""
        return await self.transition(
            auth_id, AuthStatus.APPROVED, actor, reason=reason or "Approved by payer"
        )

    async def deny(self, auth_id: str, actor: str, reason: Optional[str] = None) -> AuthRequest:
        """Deny an auth request."""
        return await self.transition(
            auth_id, AuthStatus.DENIED, actor, reason=reason or "Denied by payer"
        )

    async def start_review(self, auth_id: str, actor: str) -> AuthRequest:
        """Move to in-review status."""
        return await self.transition(
            auth_id, AuthStatus.IN_REVIEW, actor, reason="Under payer review"
        )

    async def cancel(self, auth_id: str, actor: str, reason: Optional[str] = None) -> AuthRequest:
        """Cancel an auth request."""
        return await self.transition(
            auth_id, AuthStatus.CANCELLED, actor, reason=reason or "Cancelled by provider"
        )


# Singleton instance
review_workflow = ReviewWorkflow()
