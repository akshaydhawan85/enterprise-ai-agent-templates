"""
KYC/AML Agent — Case Management State Machine
Manages investigation case lifecycle: new -> investigating -> escalated -> resolved/sar_filed.
Enforces valid state transitions and records all changes in the audit trail.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from auth.audit_trail import audit_trail
from integrations.screening_db import db
from models.schemas import (
    Case,
    CaseEvidence,
    CaseStatus,
    RiskLevel,
    SAR,
    SARStatus,
)


# ── Valid State Transitions ─────────────────────────────────────────────────

VALID_TRANSITIONS: dict[CaseStatus, set[CaseStatus]] = {
    CaseStatus.NEW: {CaseStatus.INVESTIGATING, CaseStatus.CLOSED},
    CaseStatus.INVESTIGATING: {
        CaseStatus.ESCALATED,
        CaseStatus.RESOLVED,
        CaseStatus.SAR_FILED,
        CaseStatus.CLOSED,
    },
    CaseStatus.ESCALATED: {
        CaseStatus.INVESTIGATING,
        CaseStatus.RESOLVED,
        CaseStatus.SAR_FILED,
        CaseStatus.CLOSED,
    },
    CaseStatus.RESOLVED: {CaseStatus.CLOSED, CaseStatus.INVESTIGATING},
    CaseStatus.SAR_FILED: {CaseStatus.CLOSED},
    CaseStatus.CLOSED: set(),  # Terminal state
}


class InvalidTransitionError(Exception):
    """Raised when an invalid state transition is attempted."""

    def __init__(self, current: CaseStatus, target: CaseStatus):
        self.current = current
        self.target = target
        super().__init__(
            f"Invalid case transition from '{current.value}' to '{target.value}'. "
            f"Valid transitions from '{current.value}': "
            f"{', '.join(s.value for s in VALID_TRANSITIONS.get(current, set()))}"
        )


class CaseWorkflow:
    """State machine for investigation case management."""

    def can_transition(self, current: CaseStatus, target: CaseStatus) -> bool:
        """Check if a state transition is valid."""
        return target in VALID_TRANSITIONS.get(current, set())

    def get_valid_transitions(self, current: CaseStatus) -> list[CaseStatus]:
        """Get all valid transitions from a given state."""
        return list(VALID_TRANSITIONS.get(current, set()))

    async def create_case(
        self,
        customer_id: str,
        customer_name: str,
        risk_level: RiskLevel,
        summary: str,
        alert_ids: Optional[list[str]] = None,
        screening_ids: Optional[list[str]] = None,
        assigned_to: Optional[str] = None,
        actor: str = "system",
    ) -> Case:
        """Create a new investigation case."""
        case = Case(
            customer_id=customer_id,
            customer_name=customer_name,
            risk_level=risk_level,
            summary=summary,
            alert_ids=alert_ids or [],
            screening_ids=screening_ids or [],
            assigned_to=assigned_to,
            status=CaseStatus.NEW,
        )

        await db.create_case(case)

        await audit_trail.record(
            entity_type="case",
            entity_id=case.id,
            action="created",
            actor=actor,
            new_state={"status": case.status.value, "risk_level": risk_level.value},
            metadata={
                "customer_id": customer_id,
                "customer_name": customer_name,
                "alert_ids": alert_ids or [],
            },
        )

        return case

    async def transition(
        self,
        case_id: str,
        target_status: CaseStatus,
        actor: str,
        reason: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> Case:
        """Transition a case to a new status."""
        case = await db.get_case(case_id)
        if case is None:
            raise ValueError(f"Case '{case_id}' not found.")

        if not self.can_transition(case.status, target_status):
            raise InvalidTransitionError(case.status, target_status)

        previous_status = case.status

        # Update case
        update_fields: dict[str, Any] = {"status": target_status}
        if reason:
            if target_status == CaseStatus.ESCALATED:
                update_fields["escalation_reason"] = reason
            elif target_status == CaseStatus.RESOLVED:
                update_fields["resolution"] = reason
            elif target_status == CaseStatus.CLOSED:
                update_fields["resolution"] = reason
                update_fields["closed_at"] = datetime.utcnow()

        await db.update_case(case_id, **update_fields)

        # Record audit
        await audit_trail.record(
            entity_type="case",
            entity_id=case_id,
            action="status_changed",
            actor=actor,
            previous_state={"status": previous_status.value},
            new_state={"status": target_status.value},
            metadata={
                "reason": reason,
                **(metadata or {}),
            },
        )

        return await db.get_case(case_id)

    async def investigate(self, case_id: str, actor: str) -> Case:
        """Move case to investigating status."""
        return await self.transition(
            case_id, CaseStatus.INVESTIGATING, actor, reason="Investigation started"
        )

    async def escalate(
        self,
        case_id: str,
        escalated_to: str,
        reason: str,
        actor: str,
    ) -> Case:
        """Escalate a case to a senior analyst or compliance officer."""
        case = await db.get_case(case_id)
        if case is None:
            raise ValueError(f"Case '{case_id}' not found.")

        await db.update_case(case_id, escalated_to=escalated_to)

        return await self.transition(
            case_id,
            CaseStatus.ESCALATED,
            actor,
            reason=reason,
            metadata={"escalated_to": escalated_to},
        )

    async def resolve(
        self, case_id: str, resolution: str, actor: str
    ) -> Case:
        """Resolve a case."""
        return await self.transition(
            case_id, CaseStatus.RESOLVED, actor, reason=resolution
        )

    async def file_sar(
        self, case_id: str, sar_id: str, actor: str
    ) -> Case:
        """Mark a case as SAR filed."""
        await db.update_case(case_id, sar_id=sar_id)

        return await self.transition(
            case_id,
            CaseStatus.SAR_FILED,
            actor,
            reason=f"SAR filed: {sar_id}",
            metadata={"sar_id": sar_id},
        )

    async def close(
        self, case_id: str, reason: str, actor: str
    ) -> Case:
        """Close a case (terminal state)."""
        return await self.transition(
            case_id, CaseStatus.CLOSED, actor, reason=reason
        )

    async def add_evidence(
        self,
        case_id: str,
        evidence_type: str,
        title: str,
        content: dict[str, Any],
        actor: str,
    ) -> Case:
        """Add evidence to a case."""
        case = await db.get_case(case_id)
        if case is None:
            raise ValueError(f"Case '{case_id}' not found.")

        evidence = CaseEvidence(
            evidence_type=evidence_type,
            title=title,
            content=content,
            added_by=actor,
        )

        await db.add_case_evidence(case_id, evidence)

        await audit_trail.record(
            entity_type="case",
            entity_id=case_id,
            action="evidence_added",
            actor=actor,
            metadata={
                "evidence_id": evidence.id,
                "evidence_type": evidence_type,
                "title": title,
            },
        )

        return await db.get_case(case_id)

    async def add_note(
        self, case_id: str, note: str, actor: str
    ) -> Case:
        """Add a note to a case."""
        case = await db.get_case(case_id)
        if case is None:
            raise ValueError(f"Case '{case_id}' not found.")

        case.notes.append(f"[{datetime.utcnow().isoformat()}] {actor}: {note}")
        case.updated_at = datetime.utcnow()

        await audit_trail.record(
            entity_type="case",
            entity_id=case_id,
            action="note_added",
            actor=actor,
            metadata={"note_preview": note[:200]},
        )

        return case


# Singleton instance
case_workflow = CaseWorkflow()
