"""
Subrogation analysis — liability determination, third-party recovery potential,
and comparative/contributory negligence calculations.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional


# ── Liability Determination Rules ─────────────────────────────

ACCIDENT_LIABILITY_PATTERNS: dict[str, dict[str, Any]] = {
    "rear_end": {
        "default_liability_rear": 100,
        "description": "Rear-end collisions — rear driver typically 100% at fault",
        "exceptions": ["sudden_reverse", "brake_check", "multi_vehicle_chain"],
    },
    "left_turn": {
        "default_liability_turner": 85,
        "description": "Left-turn accidents — turning driver typically at fault",
        "exceptions": ["red_light_runner", "excessive_speed_through"],
    },
    "t_bone": {
        "default_liability_runner": 90,
        "description": "T-bone/intersection — driver who violated right-of-way at fault",
        "exceptions": ["obscured_sign", "signal_malfunction"],
    },
    "lane_change": {
        "default_liability_changer": 80,
        "description": "Lane change — driver who changed lanes typically at fault",
        "exceptions": ["no_signal_both", "simultaneous_merge"],
    },
    "parking_lot": {
        "default_liability_moving": 70,
        "description": "Parking lot — moving vehicle typically at fault vs stationary",
        "exceptions": ["both_moving", "backing_both"],
    },
    "head_on": {
        "default_liability_crosser": 100,
        "description": "Head-on — driver who crossed center line at fault",
        "exceptions": ["road_hazard_avoidance", "medical_emergency"],
    },
    "single_vehicle": {
        "default_liability_driver": 100,
        "description": "Single vehicle — driver at fault unless external factor",
        "exceptions": ["road_defect", "animal_crossing", "mechanical_failure"],
    },
}

# ── Comparative Negligence Rules by State ─────────────────────
# "pure": recover reduced by your percentage of fault (any amount)
# "modified_50": can recover if 49% or less at fault
# "modified_51": can recover if 50% or less at fault
# "contributory": cannot recover if ANY fault (harsh — only 4 states + DC)

STATE_NEGLIGENCE_RULES: dict[str, str] = {
    "AL": "contributory", "AK": "pure", "AZ": "pure", "AR": "modified_51",
    "CA": "pure", "CO": "modified_50", "CT": "modified_51", "DE": "modified_51",
    "DC": "contributory", "FL": "pure", "GA": "modified_50", "HI": "modified_51",
    "ID": "modified_50", "IL": "modified_50", "IN": "modified_51", "IA": "modified_51",
    "KS": "modified_50", "KY": "pure", "LA": "pure", "ME": "modified_51",
    "MD": "contributory", "MA": "modified_51", "MI": "modified_51", "MN": "modified_51",
    "MS": "pure", "MO": "pure", "MT": "modified_51", "NE": "modified_50",
    "NV": "modified_51", "NH": "modified_51", "NJ": "modified_51", "NM": "pure",
    "NY": "pure", "NC": "contributory", "ND": "modified_51", "OH": "modified_51",
    "OK": "modified_51", "OR": "modified_51", "PA": "modified_51", "RI": "pure",
    "SC": "modified_51", "SD": "modified_51", "TN": "modified_50", "TX": "modified_51",
    "UT": "modified_50", "VT": "modified_51", "VA": "contributory", "WA": "pure",
    "WV": "modified_50", "WI": "modified_51", "WY": "modified_51",
}


def determine_liability(
    *,
    accident_type: str,
    insured_description: str = "",
    third_party_description: str = "",
    police_report_fault: Optional[str] = None,
    insured_negligence_pct: Optional[int] = None,
) -> dict[str, Any]:
    """
    Determine liability allocation based on accident type and available evidence.
    """
    pattern_key = accident_type.lower().replace(" ", "_").replace("-", "_")
    pattern = ACCIDENT_LIABILITY_PATTERNS.get(pattern_key)

    if pattern is None:
        # Default analysis when no specific pattern matches
        third_party_liability = 50
        basis = "insufficient_pattern_data"
    else:
        # Use the first default liability value found in the pattern
        liability_keys = [k for k in pattern if k.startswith("default_liability_")]
        third_party_liability = pattern.get(liability_keys[0], 50) if liability_keys else 50
        basis = f"standard_{pattern_key}_pattern"

    # Override with police report if available
    if police_report_fault:
        fault_lower = police_report_fault.lower()
        if "third party" in fault_lower or "other driver" in fault_lower:
            third_party_liability = max(third_party_liability, 80)
            basis = "police_report_fault_assignment"
        elif "insured" in fault_lower or "our driver" in fault_lower:
            third_party_liability = min(third_party_liability, 20)
            basis = "police_report_fault_assignment"
        elif "shared" in fault_lower or "both" in fault_lower:
            third_party_liability = 50
            basis = "police_report_shared_fault"

    # Override with explicit negligence percentage
    if insured_negligence_pct is not None:
        third_party_liability = 100 - insured_negligence_pct
        basis = "explicit_negligence_assignment"

    insured_liability = 100 - third_party_liability

    return {
        "accident_type": accident_type,
        "third_party_liability_pct": third_party_liability,
        "insured_liability_pct": insured_liability,
        "determination_basis": basis,
        "pattern_description": pattern["description"] if pattern else "No standard pattern matched",
        "applicable_exceptions": pattern.get("exceptions", []) if pattern else [],
    }


def calculate_recovery_potential(
    *,
    total_claim_amount: Decimal,
    third_party_liability_pct: int,
    insured_liability_pct: int,
    state: str = "CA",
    third_party_insured: bool = True,
    third_party_policy_limit: Decimal = Decimal("100000"),
    deductible_paid: Decimal = Decimal("0"),
) -> dict[str, Any]:
    """
    Calculate the potential recovery through subrogation.
    """
    negligence_rule = STATE_NEGLIGENCE_RULES.get(state, "modified_51")

    # Determine if insured can recover under state's negligence rule
    can_recover = True
    recovery_reduction = Decimal("0")

    if negligence_rule == "contributory":
        if insured_liability_pct > 0:
            can_recover = False
            recovery_reason = f"Contributory negligence state ({state}) — any insured fault bars recovery"
        else:
            recovery_reason = "No insured fault — full recovery possible"
    elif negligence_rule == "pure":
        recovery_reduction = Decimal(str(insured_liability_pct)) / Decimal("100")
        recovery_reason = f"Pure comparative negligence ({state}) — recovery reduced by {insured_liability_pct}%"
    elif negligence_rule == "modified_50":
        if insured_liability_pct >= 50:
            can_recover = False
            recovery_reason = f"Modified 50% rule ({state}) — insured at {insured_liability_pct}% fault, bars recovery"
        else:
            recovery_reduction = Decimal(str(insured_liability_pct)) / Decimal("100")
            recovery_reason = f"Modified 50% rule ({state}) — recovery reduced by {insured_liability_pct}%"
    elif negligence_rule == "modified_51":
        if insured_liability_pct > 50:
            can_recover = False
            recovery_reason = f"Modified 51% rule ({state}) — insured at {insured_liability_pct}% fault, bars recovery"
        else:
            recovery_reduction = Decimal(str(insured_liability_pct)) / Decimal("100")
            recovery_reason = f"Modified 51% rule ({state}) — recovery reduced by {insured_liability_pct}%"

    # Calculate recovery amounts
    if can_recover:
        gross_recovery = total_claim_amount * (Decimal("1") - recovery_reduction)
        # Cap at third party's policy limit if insured
        if third_party_insured:
            gross_recovery = min(gross_recovery, third_party_policy_limit)
        # Deductible recovery
        deductible_recovery = min(deductible_paid, gross_recovery)
        net_recovery = gross_recovery
    else:
        gross_recovery = Decimal("0")
        deductible_recovery = Decimal("0")
        net_recovery = Decimal("0")

    # Recovery likelihood
    if not can_recover:
        likelihood = "none"
    elif third_party_insured and third_party_liability_pct >= 80:
        likelihood = "high"
    elif third_party_insured and third_party_liability_pct >= 50:
        likelihood = "medium"
    elif not third_party_insured:
        likelihood = "low"
    else:
        likelihood = "uncertain"

    return {
        "can_recover": can_recover,
        "negligence_rule": negligence_rule,
        "recovery_reason": recovery_reason,
        "total_claim_amount": str(total_claim_amount),
        "third_party_liability_pct": third_party_liability_pct,
        "insured_liability_pct": insured_liability_pct,
        "recovery_reduction_pct": str(recovery_reduction * 100),
        "gross_recovery_potential": str(gross_recovery),
        "deductible_recovery": str(deductible_recovery),
        "net_recovery_potential": str(net_recovery),
        "third_party_insured": third_party_insured,
        "third_party_policy_limit": str(third_party_policy_limit),
        "recovery_likelihood": likelihood,
        "state": state,
    }


async def analyze_subrogation(
    *,
    claim_type: str,
    accident_type: str,
    total_claim_amount: Decimal,
    state: str = "CA",
    insured_description: str = "",
    third_party_description: str = "",
    police_report_fault: Optional[str] = None,
    insured_negligence_pct: Optional[int] = None,
    third_party_name: Optional[str] = None,
    third_party_insurer: Optional[str] = None,
    third_party_policy: Optional[str] = None,
    third_party_policy_limit: Decimal = Decimal("100000"),
    deductible_paid: Decimal = Decimal("0"),
) -> dict[str, Any]:
    """
    Full subrogation analysis: liability determination + recovery potential.
    """
    # Step 1: Determine liability
    liability = determine_liability(
        accident_type=accident_type,
        insured_description=insured_description,
        third_party_description=third_party_description,
        police_report_fault=police_report_fault,
        insured_negligence_pct=insured_negligence_pct,
    )

    # Step 2: Calculate recovery potential
    recovery = calculate_recovery_potential(
        total_claim_amount=total_claim_amount,
        third_party_liability_pct=liability["third_party_liability_pct"],
        insured_liability_pct=liability["insured_liability_pct"],
        state=state,
        third_party_insured=third_party_insurer is not None,
        third_party_policy_limit=third_party_policy_limit,
        deductible_paid=deductible_paid,
    )

    # Step 3: Recommendation
    if not recovery["can_recover"]:
        recommendation = (
            f"Subrogation not viable. {recovery['recovery_reason']}. "
            f"Close subrogation file."
        )
        action = "close"
    elif recovery["recovery_likelihood"] == "high":
        recommendation = (
            f"Strong subrogation potential: ${Decimal(recovery['net_recovery_potential']):,.2f}. "
            f"Issue demand letter to {third_party_insurer or 'third party'} immediately."
        )
        action = "pursue_demand"
    elif recovery["recovery_likelihood"] == "medium":
        recommendation = (
            f"Moderate subrogation potential: ${Decimal(recovery['net_recovery_potential']):,.2f}. "
            f"Gather additional evidence and prepare demand."
        )
        action = "investigate_further"
    else:
        recommendation = (
            f"Low subrogation potential: ${Decimal(recovery['net_recovery_potential']):,.2f}. "
            f"{'Third party uninsured — consider cost-benefit of pursuit.' if not recovery['third_party_insured'] else 'Assess cost-benefit before pursuing.'}"
        )
        action = "evaluate_cost_benefit"

    return {
        "liability": liability,
        "recovery": recovery,
        "third_party": {
            "name": third_party_name,
            "insurer": third_party_insurer,
            "policy": third_party_policy,
        },
        "recommendation": recommendation,
        "recommended_action": action,
        "subrogation_viable": recovery["can_recover"] and Decimal(recovery["net_recovery_potential"]) > Decimal("500"),
    }
