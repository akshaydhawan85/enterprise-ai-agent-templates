"""
Audit trail — immutable logging of every claim action for regulatory compliance.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from integrations.claims_db import create_audit_entry, get_audit_trail, AsyncSession


# ── Action Types ──────────────────────────────────────────────

class AuditAction:
    # Claim lifecycle
    CLAIM_CREATED = "claim_created"
    CLAIM_UPDATED = "claim_updated"
    CLAIM_STATUS_CHANGED = "claim_status_changed"
    CLAIM_ASSIGNED = "claim_assigned"

    # Documents
    DOCUMENT_UPLOADED = "document_uploaded"
    DOCUMENT_PARSED = "document_parsed"
    DOCUMENT_CLASSIFIED = "document_classified"

    # Assessment
    ASSESSMENT_CREATED = "assessment_created"
    ASSESSMENT_UPDATED = "assessment_updated"
    AI_ASSESSMENT_RUN = "ai_assessment_run"

    # Fraud
    FRAUD_ANALYSIS_RUN = "fraud_analysis_run"
    FRAUD_ALERT_CREATED = "fraud_alert_created"
    FRAUD_INDICATOR_REVIEWED = "fraud_indicator_reviewed"
    SIU_REFERRAL = "siu_referral"

    # Reserves
    RESERVE_CREATED = "reserve_created"
    RESERVE_UPDATED = "reserve_updated"
    RESERVE_APPROVED = "reserve_approved"

    # Settlement
    SETTLEMENT_CREATED = "settlement_created"
    SETTLEMENT_APPROVED = "settlement_approved"
    SETTLEMENT_SENT = "settlement_sent"
    SETTLEMENT_ACCEPTED = "settlement_accepted"
    SETTLEMENT_REJECTED = "settlement_rejected"

    # Payment
    PAYMENT_CREATED = "payment_created"
    PAYMENT_APPROVED = "payment_approved"
    PAYMENT_ISSUED = "payment_issued"
    PAYMENT_VOIDED = "payment_voided"

    # Authority
    AUTHORITY_ESCALATED = "authority_escalated"
    APPROVAL_GRANTED = "approval_granted"
    APPROVAL_DENIED = "approval_denied"

    # Compliance
    COMPLIANCE_CHECK = "compliance_check"
    PROMPT_PAY_WARNING = "prompt_pay_warning"
    BAD_FAITH_WARNING = "bad_faith_warning"


async def log_audit(
    session: AsyncSession,
    *,
    entity_type: str,
    entity_id: UUID,
    action: str,
    actor: str,
    old_values: Optional[dict[str, Any]] = None,
    new_values: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    notes: Optional[str] = None,
) -> dict[str, Any]:
    """
    Create an immutable audit trail entry.
    """
    entry = await create_audit_entry(session, {
        "entity_type": entity_type,
        "entity_id": entity_id,
        "action": action,
        "actor": actor,
        "old_values": old_values or {},
        "new_values": new_values or {},
        "ip_address": ip_address,
        "notes": notes,
    })

    return {
        "id": str(entry.id),
        "entity_type": entry.entity_type,
        "entity_id": str(entry.entity_id),
        "action": entry.action,
        "actor": entry.actor,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
    }


async def get_entity_audit_trail(
    session: AsyncSession,
    entity_type: str,
    entity_id: UUID,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """
    Retrieve the complete audit trail for an entity.
    """
    entries = await get_audit_trail(session, entity_type, entity_id, limit)
    return [
        {
            "id": str(e.id),
            "entity_type": e.entity_type,
            "entity_id": str(e.entity_id),
            "action": e.action,
            "actor": e.actor,
            "old_values": e.old_values or {},
            "new_values": e.new_values or {},
            "ip_address": e.ip_address,
            "notes": e.notes,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in entries
    ]


async def log_claim_status_change(
    session: AsyncSession,
    *,
    claim_id: UUID,
    old_status: str,
    new_status: str,
    actor: str,
    ip_address: Optional[str] = None,
    notes: Optional[str] = None,
) -> dict[str, Any]:
    """Convenience: log a claim status transition."""
    return await log_audit(
        session,
        entity_type="claim",
        entity_id=claim_id,
        action=AuditAction.CLAIM_STATUS_CHANGED,
        actor=actor,
        old_values={"status": old_status},
        new_values={"status": new_status},
        ip_address=ip_address,
        notes=notes or f"Status changed from {old_status} to {new_status}",
    )


async def log_payment_action(
    session: AsyncSession,
    *,
    payment_id: UUID,
    claim_id: UUID,
    action: str,
    amount: str,
    actor: str,
    ip_address: Optional[str] = None,
    notes: Optional[str] = None,
) -> dict[str, Any]:
    """Convenience: log a payment action."""
    return await log_audit(
        session,
        entity_type="payment",
        entity_id=payment_id,
        action=action,
        actor=actor,
        new_values={"claim_id": str(claim_id), "amount": amount},
        ip_address=ip_address,
        notes=notes,
    )


async def log_fraud_alert(
    session: AsyncSession,
    *,
    claim_id: UUID,
    fraud_score: str,
    risk_level: str,
    actor: str = "system",
    ip_address: Optional[str] = None,
) -> dict[str, Any]:
    """Convenience: log a fraud detection alert."""
    return await log_audit(
        session,
        entity_type="claim",
        entity_id=claim_id,
        action=AuditAction.FRAUD_ANALYSIS_RUN,
        actor=actor,
        new_values={"fraud_score": fraud_score, "risk_level": risk_level},
        ip_address=ip_address,
        notes=f"Fraud analysis completed: score={fraud_score}, risk={risk_level}",
    )
