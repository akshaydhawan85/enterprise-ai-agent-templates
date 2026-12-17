"""
Credit Underwriting Agent — Credit Committee Approval Workflow
Tiered approval authority based on loan amount:
  <$1M        → Auto-approval (within policy)
  $1M-$10M    → VP Credit Officer
  $10M-$50M   → SVP / Chief Credit Officer
  >$50M       → Full Credit Committee
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from auth.audit_trail import audit_trail
from config import settings
from integrations.underwriting_db import db
from models.schemas import (
    ApprovalLevel,
    ApplicationStatus,
    CreditDecision,
    DecisionStatus,
    RiskRating,
)


class ApprovalWorkflow:
    """Manages the credit committee approval process."""

    def determine_approval_level(self, amount: float) -> ApprovalLevel:
        """Determine the required approval authority based on loan amount."""
        if amount < settings.auto_approve_max_amount:
            return ApprovalLevel.AUTO
        elif amount < settings.vp_approval_max_amount:
            return ApprovalLevel.VP
        elif amount < settings.svp_approval_max_amount:
            return ApprovalLevel.SVP
        else:
            return ApprovalLevel.COMMITTEE

    def get_approval_authority_label(self, level: ApprovalLevel) -> str:
        """Human-readable label for the approval authority."""
        labels = {
            ApprovalLevel.AUTO: "Automatic (within policy limits)",
            ApprovalLevel.VP: "VP Credit Officer",
            ApprovalLevel.SVP: "SVP / Chief Credit Officer",
            ApprovalLevel.COMMITTEE: "Full Credit Committee",
        }
        return labels.get(level, "Unknown")

    async def create_decision(
        self,
        application_id: str,
        status: DecisionStatus,
        risk_rating: Optional[RiskRating] = None,
        approved_amount: Optional[float] = None,
        approved_rate: Optional[float] = None,
        approved_term_months: Optional[int] = None,
        conditions: Optional[list[str]] = None,
        decline_reasons: Optional[list[str]] = None,
        decided_by: str = "system",
        analysis_id: Optional[str] = None,
    ) -> CreditDecision:
        """Create a credit decision with the appropriate approval level."""
        application = await db.get_application(application_id)
        if application is None:
            raise ValueError(f"Application '{application_id}' not found.")

        amount = approved_amount or application.requested_amount
        approval_level = self.determine_approval_level(amount)

        decision = CreditDecision(
            application_id=application_id,
            analysis_id=analysis_id,
            status=status,
            risk_rating=risk_rating,
            approved_amount=approved_amount,
            approved_rate=approved_rate,
            approved_term_months=approved_term_months,
            conditions=conditions or [],
            decline_reasons=decline_reasons or [],
            approval_level=approval_level,
            decided_by=decided_by,
            decided_at=datetime.utcnow(),
        )

        # Auto-approve if within policy and approved status
        if status == DecisionStatus.APPROVED and approval_level == ApprovalLevel.AUTO:
            decision.approved_by = "auto_policy"
            decision.approved_at = datetime.utcnow()
            # Update application status
            await db.update_application(application_id, status=ApplicationStatus.APPROVED)
        elif status == DecisionStatus.DECLINED:
            await db.update_application(application_id, status=ApplicationStatus.DECLINED)
        else:
            await db.update_application(application_id, status=ApplicationStatus.DECISION_PENDING)

        await db.create_decision(decision)

        await audit_trail.record(
            entity_type="decision",
            entity_id=decision.id,
            action="created",
            actor=decided_by,
            new_state={
                "status": status.value,
                "risk_rating": risk_rating.value if risk_rating else None,
                "approved_amount": approved_amount,
                "approval_level": approval_level.value,
            },
            metadata={
                "application_id": application_id,
                "analysis_id": analysis_id,
            },
        )

        return decision

    async def approve(
        self,
        decision_id: str,
        approved_by: str,
        committee_notes: Optional[str] = None,
    ) -> CreditDecision:
        """Approve a credit decision (credit committee action)."""
        decision = await db.get_decision(decision_id)
        if decision is None:
            raise ValueError(f"Decision '{decision_id}' not found.")

        if decision.status not in (DecisionStatus.PENDING, DecisionStatus.CONDITIONALLY_APPROVED):
            raise ValueError(
                f"Decision cannot be approved from status '{decision.status.value}'. "
                f"Must be 'pending' or 'conditionally_approved'."
            )

        # Validate authority level
        required_level = decision.approval_level
        if not self._has_authority(approved_by, required_level):
            raise ValueError(
                f"Approver '{approved_by}' does not have authority for "
                f"{required_level.value}-level approvals."
            )

        previous_status = decision.status.value

        await db.update_decision(
            decision_id,
            status=DecisionStatus.APPROVED,
            approved_by=approved_by,
            approved_at=datetime.utcnow(),
            committee_notes=committee_notes,
        )

        # Update application status
        await db.update_application(
            decision.application_id,
            status=ApplicationStatus.APPROVED,
        )

        await audit_trail.record(
            entity_type="decision",
            entity_id=decision_id,
            action="approved",
            actor=approved_by,
            previous_state={"status": previous_status},
            new_state={"status": "approved", "approved_by": approved_by},
            metadata={
                "approval_level": required_level.value,
                "committee_notes": committee_notes,
            },
        )

        return await db.get_decision(decision_id)

    def _has_authority(self, approver: str, required_level: ApprovalLevel) -> bool:
        """Check if an approver has the required authority.

        In production, this would check against a role-based access control system.
        For the mock implementation, we use naming conventions.
        """
        # In the mock, any approver name is accepted. In production:
        # - AUTO: system/policy
        # - VP: users with VP_CREDIT role
        # - SVP: users with SVP_CREDIT or CCO role
        # - COMMITTEE: requires committee quorum (3+ approvers)
        return True  # Mock: always authorized

    async def get_pending_approvals(
        self, approval_level: Optional[ApprovalLevel] = None
    ) -> list[CreditDecision]:
        """Get decisions pending approval, optionally filtered by level."""
        all_decisions = list(db.decisions.values())
        pending = [
            d for d in all_decisions
            if d.status in (DecisionStatus.PENDING, DecisionStatus.CONDITIONALLY_APPROVED)
            and d.approved_by is None
        ]

        if approval_level:
            pending = [d for d in pending if d.approval_level == approval_level]

        pending.sort(key=lambda d: d.created_at, reverse=True)
        return pending


# Singleton instance
approval_workflow = ApprovalWorkflow()
