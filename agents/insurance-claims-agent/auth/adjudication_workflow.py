"""
Claims adjudication workflow:
  FNOL -> Investigation -> Evaluation -> Negotiation -> Settlement/Denial

Authority limits:
  < $10K      — auto-approve
  $10K-$50K   — supervisor approval
  $50K-$250K  — manager approval
  > $250K     — director approval
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from models.schemas import AuthorityLevel, ClaimStatus


# ── Authority Limits ──────────────────────────────────────────

AUTHORITY_LIMITS: dict[AuthorityLevel, tuple[Decimal, Decimal]] = {
    AuthorityLevel.AUTO: (Decimal("0"), Decimal("10000")),
    AuthorityLevel.ADJUSTER: (Decimal("0"), Decimal("10000")),
    AuthorityLevel.SUPERVISOR: (Decimal("10000"), Decimal("50000")),
    AuthorityLevel.MANAGER: (Decimal("50000"), Decimal("250000")),
    AuthorityLevel.DIRECTOR: (Decimal("250000"), Decimal("999999999")),
}

# ── Valid Status Transitions ──────────────────────────────────

VALID_TRANSITIONS: dict[ClaimStatus, list[ClaimStatus]] = {
    ClaimStatus.FNOL: [
        ClaimStatus.UNDER_INVESTIGATION,
        ClaimStatus.DENIED,
        ClaimStatus.CLOSED,
    ],
    ClaimStatus.UNDER_INVESTIGATION: [
        ClaimStatus.EVALUATION,
        ClaimStatus.DENIED,
        ClaimStatus.LITIGATION,
        ClaimStatus.CLOSED,
    ],
    ClaimStatus.EVALUATION: [
        ClaimStatus.NEGOTIATION,
        ClaimStatus.APPROVED,
        ClaimStatus.DENIED,
        ClaimStatus.UNDER_INVESTIGATION,  # Back to investigation if needed
        ClaimStatus.LITIGATION,
    ],
    ClaimStatus.NEGOTIATION: [
        ClaimStatus.APPROVED,
        ClaimStatus.SETTLED,
        ClaimStatus.DENIED,
        ClaimStatus.EVALUATION,  # Back to evaluation
        ClaimStatus.LITIGATION,
    ],
    ClaimStatus.APPROVED: [
        ClaimStatus.SETTLED,
        ClaimStatus.CLOSED,
        ClaimStatus.SUBROGATION,
    ],
    ClaimStatus.DENIED: [
        ClaimStatus.REOPENED,
        ClaimStatus.LITIGATION,
        ClaimStatus.CLOSED,
    ],
    ClaimStatus.SETTLED: [
        ClaimStatus.CLOSED,
        ClaimStatus.SUBROGATION,
        ClaimStatus.REOPENED,
    ],
    ClaimStatus.CLOSED: [
        ClaimStatus.REOPENED,
    ],
    ClaimStatus.REOPENED: [
        ClaimStatus.UNDER_INVESTIGATION,
        ClaimStatus.EVALUATION,
        ClaimStatus.CLOSED,
    ],
    ClaimStatus.LITIGATION: [
        ClaimStatus.SETTLED,
        ClaimStatus.DENIED,
        ClaimStatus.CLOSED,
    ],
    ClaimStatus.SUBROGATION: [
        ClaimStatus.CLOSED,
    ],
}


def determine_authority_level(amount: Decimal) -> AuthorityLevel:
    """
    Determine required authority level for a given settlement amount.
    """
    if amount <= Decimal("10000"):
        return AuthorityLevel.AUTO
    elif amount <= Decimal("50000"):
        return AuthorityLevel.SUPERVISOR
    elif amount <= Decimal("250000"):
        return AuthorityLevel.MANAGER
    else:
        return AuthorityLevel.DIRECTOR


def check_authority(
    *,
    amount: Decimal,
    approver_level: AuthorityLevel,
) -> dict[str, Any]:
    """
    Check whether an approver has sufficient authority for a settlement amount.
    """
    required_level = determine_authority_level(amount)

    # Authority hierarchy (higher index = more authority)
    hierarchy = [
        AuthorityLevel.AUTO,
        AuthorityLevel.ADJUSTER,
        AuthorityLevel.SUPERVISOR,
        AuthorityLevel.MANAGER,
        AuthorityLevel.DIRECTOR,
    ]

    required_idx = hierarchy.index(required_level)
    approver_idx = hierarchy.index(approver_level)

    authorized = approver_idx >= required_idx

    return {
        "authorized": authorized,
        "required_level": required_level.value,
        "approver_level": approver_level.value,
        "amount": str(amount),
        "limit_range": f"${AUTHORITY_LIMITS[required_level][0]:,.2f} - ${AUTHORITY_LIMITS[required_level][1]:,.2f}",
        "reason": (
            f"Approved: {approver_level.value} has authority for ${amount:,.2f}"
            if authorized
            else f"Insufficient authority: {approver_level.value} cannot approve ${amount:,.2f}. "
                 f"Requires {required_level.value} approval."
        ),
    }


def validate_status_transition(
    current_status: ClaimStatus,
    new_status: ClaimStatus,
) -> dict[str, Any]:
    """
    Validate whether a status transition is allowed.
    """
    valid_next = VALID_TRANSITIONS.get(current_status, [])
    is_valid = new_status in valid_next

    return {
        "valid": is_valid,
        "current_status": current_status.value,
        "requested_status": new_status.value,
        "valid_transitions": [s.value for s in valid_next],
        "reason": (
            f"Transition from {current_status.value} to {new_status.value} is allowed"
            if is_valid
            else f"Invalid transition: {current_status.value} -> {new_status.value}. "
                 f"Valid next states: {', '.join(s.value for s in valid_next)}"
        ),
    }


def get_workflow_stage(status: ClaimStatus) -> dict[str, Any]:
    """
    Get information about the current workflow stage.
    """
    stages = {
        ClaimStatus.FNOL: {
            "stage": 1,
            "name": "First Notice of Loss",
            "description": "Initial claim intake and documentation",
            "required_actions": [
                "Verify policy coverage",
                "Assign adjuster",
                "Request initial documentation",
                "Set preliminary reserves",
            ],
            "next_steps": ["Begin investigation"],
        },
        ClaimStatus.UNDER_INVESTIGATION: {
            "stage": 2,
            "name": "Investigation",
            "description": "Gathering evidence, interviewing parties, assessing facts",
            "required_actions": [
                "Collect all relevant documents",
                "Interview claimant and witnesses",
                "Obtain police report",
                "Verify medical records",
                "Run fraud analysis",
            ],
            "next_steps": ["Complete evaluation", "Refer to SIU if fraud suspected"],
        },
        ClaimStatus.EVALUATION: {
            "stage": 3,
            "name": "Evaluation",
            "description": "Assessing damages, liability, and coverage",
            "required_actions": [
                "Complete damage assessment",
                "Verify medical costs and treatment",
                "Determine liability allocation",
                "Update reserves",
                "Check subrogation potential",
            ],
            "next_steps": ["Begin negotiation", "Approve direct settlement"],
        },
        ClaimStatus.NEGOTIATION: {
            "stage": 4,
            "name": "Negotiation",
            "description": "Negotiating settlement with claimant/attorney",
            "required_actions": [
                "Prepare settlement offer",
                "Document all communication",
                "Respond within prompt-pay timelines",
                "Obtain authority approval if needed",
            ],
            "next_steps": ["Reach settlement", "Escalate to litigation"],
        },
        ClaimStatus.APPROVED: {
            "stage": 5,
            "name": "Approved for Settlement",
            "description": "Settlement approved, pending payment",
            "required_actions": [
                "Issue settlement payment",
                "Obtain release/waiver",
                "Initiate subrogation if applicable",
            ],
            "next_steps": ["Issue payment and close"],
        },
        ClaimStatus.DENIED: {
            "stage": 5,
            "name": "Denied",
            "description": "Claim denied based on policy terms, coverage, or investigation",
            "required_actions": [
                "Send denial letter with explanation",
                "Document denial rationale thoroughly",
                "Advise claimant of appeal rights",
                "Retain all documentation",
            ],
            "next_steps": ["Close if no appeal", "Reopen if appealed"],
        },
        ClaimStatus.SETTLED: {
            "stage": 6,
            "name": "Settled",
            "description": "Settlement reached and payment authorized",
            "required_actions": [
                "Verify payment issued",
                "Confirm receipt",
                "Pursue subrogation if applicable",
                "Complete file documentation",
            ],
            "next_steps": ["Close claim"],
        },
        ClaimStatus.CLOSED: {
            "stage": 7,
            "name": "Closed",
            "description": "Claim fully resolved",
            "required_actions": [
                "Final file review",
                "Archive documentation",
                "Release remaining reserves",
            ],
            "next_steps": ["Reopen if necessary"],
        },
        ClaimStatus.REOPENED: {
            "stage": 2,
            "name": "Reopened",
            "description": "Previously closed claim reopened for additional review",
            "required_actions": [
                "Document reason for reopening",
                "Re-establish reserves",
                "Resume investigation",
            ],
            "next_steps": ["Complete investigation and evaluation"],
        },
        ClaimStatus.LITIGATION: {
            "stage": 5,
            "name": "Litigation",
            "description": "Claim in active litigation",
            "required_actions": [
                "Engage defense counsel",
                "Preserve all evidence",
                "Update litigation reserves",
                "Report to excess/reinsurance if applicable",
            ],
            "next_steps": ["Settle through mediation", "Trial"],
        },
        ClaimStatus.SUBROGATION: {
            "stage": 6,
            "name": "Subrogation",
            "description": "Pursuing recovery from responsible third party",
            "required_actions": [
                "Send demand letter",
                "Track recovery progress",
                "Apply recoveries to claim",
            ],
            "next_steps": ["Close when recovery complete"],
        },
    }

    return stages.get(status, {
        "stage": 0,
        "name": status.value,
        "description": "Unknown status",
        "required_actions": [],
        "next_steps": [],
    })


def calculate_settlement_offer(
    *,
    total_damages: Decimal,
    liability_pct: int = 100,
    deductible: Decimal = Decimal("0"),
    coverage_limit: Decimal = Decimal("999999999"),
    subrogation_credit: Decimal = Decimal("0"),
    negotiation_factor: Decimal = Decimal("0.85"),
) -> dict[str, Any]:
    """
    Calculate a settlement offer based on assessed damages and adjustments.
    """
    # Apply liability percentage
    liability_adjusted = total_damages * Decimal(str(liability_pct)) / Decimal("100")

    # Apply deductible
    after_deductible = max(Decimal("0"), liability_adjusted - deductible)

    # Cap at coverage limit
    capped = min(after_deductible, coverage_limit)

    # Apply subrogation credit
    after_subro = max(Decimal("0"), capped - subrogation_credit)

    # Apply negotiation factor (initial offer typically below full value)
    offer_amount = after_subro * negotiation_factor

    authority = determine_authority_level(offer_amount)

    return {
        "total_damages": str(total_damages),
        "liability_percentage": liability_pct,
        "liability_adjusted": str(liability_adjusted),
        "deductible": str(deductible),
        "after_deductible": str(after_deductible),
        "coverage_limit": str(coverage_limit),
        "capped_amount": str(capped),
        "subrogation_credit": str(subrogation_credit),
        "after_subrogation": str(after_subro),
        "negotiation_factor": str(negotiation_factor),
        "offer_amount": str(offer_amount),
        "authority_required": authority.value,
        "auto_approvable": authority == AuthorityLevel.AUTO,
    }
