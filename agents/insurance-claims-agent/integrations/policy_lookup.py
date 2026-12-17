"""
Policy verification — coverage limits, deductibles, exclusions, effective dates.
Checks policy status and confirms coverage applicability for a given claim.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from integrations.claims_db import get_policy_by_number, PolicyORM


# ── Coverage Mapping ──────────────────────────────────────────

CLAIM_TYPE_TO_COVERAGE: dict[str, list[str]] = {
    "auto_collision": ["collision"],
    "auto_comprehensive": ["comprehensive"],
    "auto_liability": ["bodily_injury_per_person", "bodily_injury_per_accident", "property_damage"],
    "property_damage": ["property_damage"],
    "bodily_injury": ["bodily_injury_per_person", "bodily_injury_per_accident"],
    "personal_injury_protection": ["medical_payments"],
    "uninsured_motorist": ["uninsured_motorist"],
    "homeowners": ["dwelling", "personal_property", "personal_liability", "loss_of_use"],
    "renters": ["personal_property", "personal_liability", "loss_of_use"],
    "commercial_property": ["dwelling", "personal_property"],
    "workers_compensation": ["bodily_injury_per_person"],
    "general_liability": ["personal_liability"],
}


class PolicyVerificationResult:
    """Encapsulates the result of a policy verification check."""

    def __init__(
        self,
        *,
        valid: bool,
        policy_id: Optional[UUID] = None,
        policy_number: Optional[str] = None,
        holder_name: Optional[str] = None,
        policy_type: Optional[str] = None,
        state: Optional[str] = None,
        effective_date: Optional[date] = None,
        expiration_date: Optional[date] = None,
        is_active: bool = False,
        applicable_coverage: dict[str, Decimal] = None,
        applicable_deductibles: dict[str, Decimal] = None,
        exclusions: list[str] = None,
        coverage_adequate: bool = False,
        issues: list[str] = None,
    ):
        self.valid = valid
        self.policy_id = policy_id
        self.policy_number = policy_number
        self.holder_name = holder_name
        self.policy_type = policy_type
        self.state = state
        self.effective_date = effective_date
        self.expiration_date = expiration_date
        self.is_active = is_active
        self.applicable_coverage = applicable_coverage or {}
        self.applicable_deductibles = applicable_deductibles or {}
        self.exclusions = exclusions or []
        self.coverage_adequate = coverage_adequate
        self.issues = issues or []

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "policy_id": str(self.policy_id) if self.policy_id else None,
            "policy_number": self.policy_number,
            "holder_name": self.holder_name,
            "policy_type": self.policy_type,
            "state": self.state,
            "effective_date": self.effective_date.isoformat() if self.effective_date else None,
            "expiration_date": self.expiration_date.isoformat() if self.expiration_date else None,
            "is_active": self.is_active,
            "applicable_coverage": {k: str(v) for k, v in self.applicable_coverage.items()},
            "applicable_deductibles": {k: str(v) for k, v in self.applicable_deductibles.items()},
            "exclusions": self.exclusions,
            "coverage_adequate": self.coverage_adequate,
            "issues": self.issues,
        }


async def verify_policy(
    session,
    policy_number: str,
    claim_type: str,
    date_of_loss: date,
    estimated_amount: Optional[Decimal] = None,
) -> PolicyVerificationResult:
    """
    Verify a policy for a claim:
    1. Check policy exists
    2. Confirm policy was active on date of loss
    3. Map claim type to applicable coverage
    4. Check for exclusions
    5. Verify coverage adequacy if estimated amount provided
    """
    policy: Optional[PolicyORM] = await get_policy_by_number(session, policy_number)

    if policy is None:
        return PolicyVerificationResult(
            valid=False,
            policy_number=policy_number,
            issues=[f"Policy {policy_number} not found in the system."],
        )

    issues: list[str] = []

    # Check if policy was active on date of loss
    is_active = policy.effective_date <= date_of_loss <= policy.expiration_date
    if not is_active:
        issues.append(
            f"Policy was not active on date of loss ({date_of_loss.isoformat()}). "
            f"Coverage period: {policy.effective_date.isoformat()} to {policy.expiration_date.isoformat()}."
        )

    # Get applicable coverage for the claim type
    coverage_keys = CLAIM_TYPE_TO_COVERAGE.get(claim_type, [])
    coverage_limits = policy.coverage_limits or {}
    applicable_coverage: dict[str, Decimal] = {}
    for key in coverage_keys:
        if key in coverage_limits:
            applicable_coverage[key] = Decimal(str(coverage_limits[key]))

    if not applicable_coverage and is_active:
        issues.append(
            f"No applicable coverage found for claim type '{claim_type}' under policy type '{policy.policy_type}'."
        )

    # Get applicable deductibles
    deductibles = policy.deductibles or {}
    applicable_deductibles: dict[str, Decimal] = {}
    for key in coverage_keys:
        if key in deductibles:
            applicable_deductibles[key] = Decimal(str(deductibles[key]))
    # Also check generic deductibles
    for key in ["all_perils", "wind_hail"]:
        if key in deductibles:
            applicable_deductibles[key] = Decimal(str(deductibles[key]))

    # Check coverage adequacy
    coverage_adequate = True
    if estimated_amount and applicable_coverage:
        max_coverage = max(applicable_coverage.values())
        if estimated_amount > max_coverage:
            coverage_adequate = False
            issues.append(
                f"Estimated claim amount (${estimated_amount:,.2f}) exceeds "
                f"maximum coverage limit (${max_coverage:,.2f})."
            )

    # Check exclusions
    exclusions = policy.exclusions or []

    valid = is_active and bool(applicable_coverage) and len(issues) == 0

    return PolicyVerificationResult(
        valid=valid,
        policy_id=policy.id,
        policy_number=policy.policy_number,
        holder_name=policy.holder_name,
        policy_type=policy.policy_type,
        state=policy.state,
        effective_date=policy.effective_date,
        expiration_date=policy.expiration_date,
        is_active=is_active,
        applicable_coverage=applicable_coverage,
        applicable_deductibles=applicable_deductibles,
        exclusions=exclusions,
        coverage_adequate=coverage_adequate,
        issues=issues,
    )


def check_exclusion_applicability(exclusions: list[str], claim_description: str) -> list[str]:
    """
    Check whether any policy exclusions might apply to this claim.
    Returns list of potentially applicable exclusions.
    """
    applicable: list[str] = []
    desc_lower = claim_description.lower()

    exclusion_keywords = {
        "racing": ["racing", "track", "competition", "drag"],
        "commercial_use": ["commercial", "delivery", "uber", "lyft", "rideshare", "business"],
        "intentional_damage": ["intentional", "deliberate", "on purpose", "self-inflicted"],
        "flood": ["flood", "rising water", "storm surge"],
        "earthquake": ["earthquake", "seismic", "tremor"],
        "mold": ["mold", "mildew", "fungus"],
        "nuclear_hazard": ["nuclear", "radiation", "radioactive"],
        "war": ["war", "military", "terrorism"],
        "wear_and_tear": ["wear", "tear", "deterioration", "maintenance"],
    }

    for exclusion in exclusions:
        keywords = exclusion_keywords.get(exclusion, [exclusion])
        if any(kw in desc_lower for kw in keywords):
            applicable.append(exclusion)

    return applicable


def calculate_net_coverage(
    applicable_coverage: dict[str, Decimal],
    applicable_deductibles: dict[str, Decimal],
    estimated_amount: Decimal,
) -> dict[str, Any]:
    """
    Calculate net coverage after deductibles.
    """
    total_coverage = sum(applicable_coverage.values())
    total_deductible = sum(applicable_deductibles.values()) if applicable_deductibles else Decimal("0")

    net_payable = min(estimated_amount, total_coverage) - total_deductible
    net_payable = max(net_payable, Decimal("0"))

    return {
        "total_coverage_limit": str(total_coverage),
        "total_deductible": str(total_deductible),
        "estimated_claim": str(estimated_amount),
        "net_payable": str(net_payable),
        "coverage_utilization": str(
            round(estimated_amount / total_coverage * 100, 2) if total_coverage > 0 else 0
        ),
    }
