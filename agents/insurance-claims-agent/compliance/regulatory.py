"""
State-specific insurance regulations:
 - Prompt pay / timely processing requirements
 - Bad faith avoidance checks
 - Documentation requirements
 - State-specific claim handling standards
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Optional


# ── State Regulations Database ────────────────────────────────

STATE_REGULATIONS: dict[str, dict[str, Any]] = {
    "CA": {
        "name": "California",
        "ack_days": 15,  # Days to acknowledge receipt of claim
        "decision_days": 40,  # Days to accept/deny after proof of claim
        "payment_days": 30,  # Days to pay after settlement agreement
        "investigation_days": 80,  # Maximum investigation period
        "interest_rate": 0.10,  # Annual interest rate on late payments
        "bad_faith_statute": "CA Ins Code § 790.03",
        "prompt_pay_statute": "CA Ins Code § 790.03(h)",
        "documentation_requirements": [
            "Written acknowledgment of claim within 15 days",
            "Written acceptance or denial within 40 days",
            "Itemized basis for any denial",
            "Payment within 30 days of settlement",
            "Written notice of any delays with reasons",
        ],
        "special_requirements": [
            "Fair Claims Settlement Practices Regulations (10 CCR 2695.1-2695.17)",
            "Must attempt good faith settlement when liability is reasonably clear",
            "Cannot require unnecessary documentation",
        ],
    },
    "FL": {
        "name": "Florida",
        "ack_days": 14,
        "decision_days": 30,
        "payment_days": 20,
        "investigation_days": 90,
        "interest_rate": 0.12,
        "bad_faith_statute": "FL Stat § 624.155",
        "prompt_pay_statute": "FL Stat § 627.70131",
        "documentation_requirements": [
            "Written acknowledgment within 14 days",
            "Full investigation within 90 days",
            "Payment within 20 days of settlement or proof of loss",
            "Written explanation for any delay beyond 90 days",
        ],
        "special_requirements": [
            "Strict prompt pay statute with penalties",
            "Bad faith civil remedy notice required before suit",
            "PIP benefits: 14 days for emergency, 30 days for non-emergency",
        ],
    },
    "TX": {
        "name": "Texas",
        "ack_days": 15,
        "decision_days": 15,
        "payment_days": 5,
        "investigation_days": 45,
        "interest_rate": 0.18,
        "bad_faith_statute": "TX Ins Code § 541",
        "prompt_pay_statute": "TX Ins Code § 542",
        "documentation_requirements": [
            "Written acknowledgment within 15 business days",
            "Accept/deny within 15 business days of receiving all docs",
            "Payment within 5 business days of acceptance",
            "18% annual penalty on late payments",
        ],
        "special_requirements": [
            "Texas Prompt Payment of Claims Act",
            "Strict 5-day payment deadline after acceptance",
            "18% annual penalty plus attorney fees for violations",
        ],
    },
    "NY": {
        "name": "New York",
        "ack_days": 15,
        "decision_days": 30,
        "payment_days": 35,
        "investigation_days": 60,
        "interest_rate": 0.02,  # 2% per month
        "bad_faith_statute": "NY Ins Law § 2601",
        "prompt_pay_statute": "11 NYCRR 216 (Regulation 64)",
        "documentation_requirements": [
            "Written acknowledgment within 15 business days",
            "Decision within 30 calendar days",
            "Payment within 35 business days of proof of loss",
            "Monthly status updates for open investigations",
        ],
        "special_requirements": [
            "Regulation 64 governs prompt handling",
            "Must provide monthly status updates",
            "Interest accrues at 2% per month on late payments",
        ],
    },
    "IL": {
        "name": "Illinois",
        "ack_days": 15,
        "decision_days": 30,
        "payment_days": 30,
        "investigation_days": 60,
        "interest_rate": 0.09,
        "bad_faith_statute": "215 ILCS 5/154.6",
        "prompt_pay_statute": "215 ILCS 5/155",
        "documentation_requirements": [
            "Acknowledgment within 15 days",
            "Decision within 30 days",
            "Payment within 30 days of agreement",
            "Reasonable investigation required",
        ],
        "special_requirements": [
            "Section 155 allows extracontractual damages for bad faith",
            "Court can award attorney fees for vexatious delay",
        ],
    },
}

# Default regulations for states not specifically listed
DEFAULT_REGULATIONS: dict[str, Any] = {
    "name": "Default",
    "ack_days": 15,
    "decision_days": 30,
    "payment_days": 30,
    "investigation_days": 60,
    "interest_rate": 0.10,
    "bad_faith_statute": "State unfair claims practices act",
    "prompt_pay_statute": "State prompt pay statute",
    "documentation_requirements": [
        "Timely acknowledgment of claim",
        "Reasonable investigation",
        "Prompt payment after settlement",
        "Written denial with explanation if applicable",
    ],
    "special_requirements": [],
}


def get_state_regulations(state: str) -> dict[str, Any]:
    """Get regulations for a specific state."""
    return STATE_REGULATIONS.get(state.upper(), {**DEFAULT_REGULATIONS, "name": state})


def check_prompt_pay_compliance(
    *,
    state: str,
    date_reported: datetime,
    date_acknowledged: Optional[datetime] = None,
    date_decided: Optional[datetime] = None,
    date_paid: Optional[datetime] = None,
    current_date: Optional[datetime] = None,
) -> dict[str, Any]:
    """
    Check whether a claim is in compliance with state prompt-pay requirements.
    Returns compliance status, warnings, and violations.
    """
    regs = get_state_regulations(state)
    now = current_date or datetime.utcnow()
    violations: list[str] = []
    warnings: list[str] = []
    status = "compliant"

    # Check acknowledgment deadline
    ack_deadline = date_reported + timedelta(days=regs["ack_days"])
    if date_acknowledged:
        if date_acknowledged > ack_deadline:
            violations.append(
                f"Late acknowledgment: acknowledged {date_acknowledged.date().isoformat()}, "
                f"deadline was {ack_deadline.date().isoformat()} ({regs['ack_days']} days)"
            )
    elif now > ack_deadline:
        violations.append(
            f"Acknowledgment overdue: deadline was {ack_deadline.date().isoformat()} "
            f"({(now - ack_deadline).days} days past due)"
        )
    elif now > ack_deadline - timedelta(days=3):
        warnings.append(
            f"Acknowledgment deadline approaching: {ack_deadline.date().isoformat()} "
            f"({(ack_deadline - now).days} days remaining)"
        )

    # Check decision deadline
    decision_deadline = date_reported + timedelta(days=regs["decision_days"])
    if date_decided:
        if date_decided > decision_deadline:
            violations.append(
                f"Late decision: decided {date_decided.date().isoformat()}, "
                f"deadline was {decision_deadline.date().isoformat()}"
            )
    elif now > decision_deadline:
        violations.append(
            f"Decision overdue: deadline was {decision_deadline.date().isoformat()} "
            f"({(now - decision_deadline).days} days past due)"
        )
    elif now > decision_deadline - timedelta(days=5):
        warnings.append(
            f"Decision deadline approaching: {decision_deadline.date().isoformat()}"
        )

    # Check payment deadline (only if decided/settled)
    if date_decided:
        payment_deadline = date_decided + timedelta(days=regs["payment_days"])
        if date_paid:
            if date_paid > payment_deadline:
                days_late = (date_paid - payment_deadline).days
                interest = float(regs["interest_rate"])
                violations.append(
                    f"Late payment: paid {date_paid.date().isoformat()}, "
                    f"deadline was {payment_deadline.date().isoformat()} "
                    f"({days_late} days late, {interest:.0%} interest may apply)"
                )
        elif now > payment_deadline:
            violations.append(
                f"Payment overdue: deadline was {payment_deadline.date().isoformat()}"
            )
        elif now > payment_deadline - timedelta(days=5):
            warnings.append(
                f"Payment deadline approaching: {payment_deadline.date().isoformat()}"
            )

    if violations:
        status = "violation"
    elif warnings:
        status = "warning"

    return {
        "state": state,
        "status": status,
        "regulations": {
            "ack_days": regs["ack_days"],
            "decision_days": regs["decision_days"],
            "payment_days": regs["payment_days"],
            "prompt_pay_statute": regs["prompt_pay_statute"],
        },
        "violations": violations,
        "warnings": warnings,
        "deadlines": {
            "acknowledgment": ack_deadline.date().isoformat(),
            "decision": decision_deadline.date().isoformat(),
            "payment": (
                (date_decided + timedelta(days=regs["payment_days"])).date().isoformat()
                if date_decided else None
            ),
        },
    }


def check_bad_faith_risk(
    *,
    state: str,
    date_reported: datetime,
    status: str,
    has_denial_letter: bool = False,
    has_acknowledgment: bool = False,
    investigation_complete: bool = False,
    payment_issued: bool = False,
    claimant_has_attorney: bool = False,
    current_date: Optional[datetime] = None,
) -> dict[str, Any]:
    """
    Assess bad faith exposure risk.
    """
    regs = get_state_regulations(state)
    now = current_date or datetime.utcnow()
    risk_factors: list[str] = []
    risk_score = 0

    days_open = (now - date_reported).days

    # No acknowledgment sent
    if not has_acknowledgment and days_open > regs["ack_days"]:
        risk_factors.append(f"No acknowledgment sent after {days_open} days (limit: {regs['ack_days']})")
        risk_score += 25

    # Investigation taking too long
    if not investigation_complete and days_open > regs["investigation_days"]:
        risk_factors.append(f"Investigation incomplete after {days_open} days (limit: {regs['investigation_days']})")
        risk_score += 20

    # Denial without proper documentation
    if status == "denied" and not has_denial_letter:
        risk_factors.append("Claim denied without written denial letter with explanation")
        risk_score += 30

    # Payment delay after settlement
    if status in ("approved", "settled") and not payment_issued:
        if days_open > regs["decision_days"] + regs["payment_days"]:
            risk_factors.append("Payment not issued within required timeframe")
            risk_score += 25

    # Attorney involvement increases scrutiny
    if claimant_has_attorney:
        risk_factors.append("Claimant represented by attorney — heightened bad faith scrutiny")
        risk_score += 10

    # Determine risk level
    if risk_score >= 60:
        risk_level = "critical"
    elif risk_score >= 40:
        risk_level = "high"
    elif risk_score >= 20:
        risk_level = "medium"
    else:
        risk_level = "low"

    return {
        "state": state,
        "risk_level": risk_level,
        "risk_score": risk_score,
        "bad_faith_statute": regs["bad_faith_statute"],
        "risk_factors": risk_factors,
        "days_open": days_open,
        "recommendation": (
            "URGENT: Take immediate corrective action to mitigate bad faith exposure"
            if risk_level in ("critical", "high")
            else "Monitor and ensure timely processing"
        ),
    }


def get_documentation_requirements(state: str, claim_status: str) -> dict[str, Any]:
    """
    Get documentation requirements for a claim in its current status.
    """
    regs = get_state_regulations(state)

    status_docs: dict[str, list[str]] = {
        "fnol": [
            "Completed claim form",
            "Proof of loss",
            "Policy verification",
            "Initial reserve documentation",
        ],
        "under_investigation": [
            "Accident/incident report",
            "Police report (if applicable)",
            "Witness statements",
            "Photos of damage",
            "Medical records authorization",
            "Recorded statement (if taken)",
        ],
        "evaluation": [
            "Complete medical records",
            "Repair estimates",
            "Damage assessment report",
            "Liability analysis",
            "Reserve adequacy review",
            "Fraud screening results",
        ],
        "negotiation": [
            "Settlement offer documentation",
            "All correspondence with claimant/attorney",
            "Authority approval (if required)",
            "Itemized damage breakdown",
        ],
        "approved": [
            "Settlement agreement",
            "Release/waiver",
            "Payment authorization",
            "Authority approval chain",
        ],
        "denied": [
            "Denial letter with specific reasons",
            "Policy provisions supporting denial",
            "Investigation summary",
            "Appeal rights notification",
        ],
    }

    required_docs = status_docs.get(claim_status, [])

    return {
        "state": state,
        "claim_status": claim_status,
        "required_documents": required_docs,
        "state_specific_requirements": regs["documentation_requirements"],
        "special_requirements": regs.get("special_requirements", []),
    }


def calculate_late_payment_penalty(
    *,
    state: str,
    amount: Decimal,
    days_late: int,
) -> dict[str, Any]:
    """
    Calculate late payment penalties based on state regulations.
    """
    regs = get_state_regulations(state)
    annual_rate = Decimal(str(regs["interest_rate"]))

    # Calculate interest
    daily_rate = annual_rate / Decimal("365")
    interest = amount * daily_rate * Decimal(str(days_late))

    # Some states have additional statutory penalties
    statutory_penalty = Decimal("0")
    if state == "TX":
        statutory_penalty = amount * Decimal("0.18") * Decimal(str(days_late)) / Decimal("365")
    elif state == "NY":
        # 2% per month
        months_late = max(1, days_late // 30)
        statutory_penalty = amount * Decimal("0.02") * Decimal(str(months_late))

    total_penalty = interest + statutory_penalty

    return {
        "state": state,
        "original_amount": str(amount),
        "days_late": days_late,
        "annual_interest_rate": str(annual_rate),
        "interest_accrued": str(round(interest, 2)),
        "statutory_penalty": str(round(statutory_penalty, 2)),
        "total_penalty": str(round(total_penalty, 2)),
        "total_owed": str(round(amount + total_penalty, 2)),
    }
