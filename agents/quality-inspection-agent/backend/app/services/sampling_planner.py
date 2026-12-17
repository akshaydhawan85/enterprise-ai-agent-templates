"""AQL Sampling Plan calculator.

Implements ANSI/ASQ Z1.4 (MIL-STD-105E) acceptance sampling tables,
switching rules (normal/tightened/reduced), and OC curve calculation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional
import math


@dataclass
class SamplingPlan:
    lot_size: int
    aql: float
    inspection_level: str
    general_level: int
    code_letter: str
    sample_size: int
    accept_number: int
    reject_number: int
    plan_type: str  # "single", "double", "multiple"
    switching_recommendation: Optional[str] = None
    oc_curve: list[dict[str, float]] = None

    def __post_init__(self):
        if self.oc_curve is None:
            self.oc_curve = []


# ---------- ANSI/ASQ Z1.4 Tables ----------

# Table I: Lot size to code letter mapping
# Format: (min_lot, max_lot): {general_level: code_letter}
LOT_SIZE_TABLE = [
    (2, 8, {"I": "A", "II": "A", "III": "B"}),
    (9, 15, {"I": "A", "II": "B", "III": "C"}),
    (16, 25, {"I": "B", "II": "C", "III": "D"}),
    (26, 50, {"I": "C", "II": "D", "III": "E"}),
    (51, 90, {"I": "C", "II": "E", "III": "F"}),
    (91, 150, {"I": "D", "II": "F", "III": "G"}),
    (151, 280, {"I": "E", "II": "G", "III": "H"}),
    (281, 500, {"I": "E", "II": "H", "III": "J"}),
    (501, 1200, {"I": "F", "II": "J", "III": "K"}),
    (1201, 3200, {"I": "G", "II": "K", "III": "L"}),
    (3201, 10000, {"I": "G", "II": "L", "III": "M"}),
    (10001, 35000, {"I": "H", "II": "M", "III": "N"}),
    (35001, 150000, {"I": "H", "II": "N", "III": "P"}),
    (150001, 500000, {"I": "H", "II": "P", "III": "Q"}),
    (500001, 99999999, {"I": "H", "II": "Q", "III": "R"}),
]

# Code letter to sample size
CODE_LETTER_SAMPLE_SIZE = {
    "A": 2, "B": 3, "C": 5, "D": 8, "E": 13, "F": 20, "G": 32,
    "H": 50, "J": 80, "K": 125, "L": 200, "M": 315, "N": 500,
    "P": 800, "Q": 1250, "R": 2000,
}

# Normal inspection: single sampling plans
# Format: code_letter -> {aql: (accept, reject)}
# AQL values: 0.065, 0.10, 0.15, 0.25, 0.40, 0.65, 1.0, 1.5, 2.5, 4.0, 6.5, 10.0
NORMAL_PLANS: dict[str, dict[float, tuple[int, int]]] = {
    "A": {
        0.065: (0, 1), 0.10: (0, 1), 0.15: (0, 1), 0.25: (0, 1), 0.40: (0, 1),
        0.65: (0, 1), 1.0: (0, 1), 1.5: (0, 1), 2.5: (0, 1), 4.0: (0, 1),
        6.5: (0, 1), 10.0: (1, 2),
    },
    "B": {
        0.065: (0, 1), 0.10: (0, 1), 0.15: (0, 1), 0.25: (0, 1), 0.40: (0, 1),
        0.65: (0, 1), 1.0: (0, 1), 1.5: (0, 1), 2.5: (0, 1), 4.0: (0, 1),
        6.5: (1, 2), 10.0: (1, 2),
    },
    "C": {
        0.065: (0, 1), 0.10: (0, 1), 0.15: (0, 1), 0.25: (0, 1), 0.40: (0, 1),
        0.65: (0, 1), 1.0: (0, 1), 1.5: (0, 1), 2.5: (0, 1), 4.0: (1, 2),
        6.5: (1, 2), 10.0: (2, 3),
    },
    "D": {
        0.065: (0, 1), 0.10: (0, 1), 0.15: (0, 1), 0.25: (0, 1), 0.40: (0, 1),
        0.65: (0, 1), 1.0: (0, 1), 1.5: (0, 1), 2.5: (1, 2), 4.0: (1, 2),
        6.5: (2, 3), 10.0: (3, 4),
    },
    "E": {
        0.065: (0, 1), 0.10: (0, 1), 0.15: (0, 1), 0.25: (0, 1), 0.40: (0, 1),
        0.65: (0, 1), 1.0: (0, 1), 1.5: (1, 2), 2.5: (1, 2), 4.0: (2, 3),
        6.5: (3, 4), 10.0: (5, 6),
    },
    "F": {
        0.065: (0, 1), 0.10: (0, 1), 0.15: (0, 1), 0.25: (0, 1), 0.40: (0, 1),
        0.65: (0, 1), 1.0: (1, 2), 1.5: (1, 2), 2.5: (2, 3), 4.0: (3, 4),
        6.5: (5, 6), 10.0: (7, 8),
    },
    "G": {
        0.065: (0, 1), 0.10: (0, 1), 0.15: (0, 1), 0.25: (0, 1), 0.40: (0, 1),
        0.65: (1, 2), 1.0: (1, 2), 1.5: (2, 3), 2.5: (3, 4), 4.0: (5, 6),
        6.5: (7, 8), 10.0: (10, 11),
    },
    "H": {
        0.065: (0, 1), 0.10: (0, 1), 0.15: (0, 1), 0.25: (0, 1), 0.40: (1, 2),
        0.65: (1, 2), 1.0: (2, 3), 1.5: (3, 4), 2.5: (5, 6), 4.0: (7, 8),
        6.5: (10, 11), 10.0: (14, 15),
    },
    "J": {
        0.065: (0, 1), 0.10: (0, 1), 0.15: (0, 1), 0.25: (1, 2), 0.40: (1, 2),
        0.65: (2, 3), 1.0: (3, 4), 1.5: (5, 6), 2.5: (7, 8), 4.0: (10, 11),
        6.5: (14, 15), 10.0: (21, 22),
    },
    "K": {
        0.065: (0, 1), 0.10: (0, 1), 0.15: (1, 2), 0.25: (1, 2), 0.40: (2, 3),
        0.65: (3, 4), 1.0: (5, 6), 1.5: (7, 8), 2.5: (10, 11), 4.0: (14, 15),
        6.5: (21, 22), 10.0: (21, 22),
    },
    "L": {
        0.065: (0, 1), 0.10: (1, 2), 0.15: (1, 2), 0.25: (2, 3), 0.40: (3, 4),
        0.65: (5, 6), 1.0: (7, 8), 1.5: (10, 11), 2.5: (14, 15), 4.0: (21, 22),
        6.5: (21, 22), 10.0: (21, 22),
    },
    "M": {
        0.065: (1, 2), 0.10: (1, 2), 0.15: (2, 3), 0.25: (3, 4), 0.40: (5, 6),
        0.65: (7, 8), 1.0: (10, 11), 1.5: (14, 15), 2.5: (21, 22), 4.0: (21, 22),
        6.5: (21, 22), 10.0: (21, 22),
    },
    "N": {
        0.065: (1, 2), 0.10: (2, 3), 0.15: (3, 4), 0.25: (5, 6), 0.40: (7, 8),
        0.65: (10, 11), 1.0: (14, 15), 1.5: (21, 22), 2.5: (21, 22), 4.0: (21, 22),
        6.5: (21, 22), 10.0: (21, 22),
    },
    "P": {
        0.065: (2, 3), 0.10: (3, 4), 0.15: (5, 6), 0.25: (7, 8), 0.40: (10, 11),
        0.65: (14, 15), 1.0: (21, 22), 1.5: (21, 22), 2.5: (21, 22), 4.0: (21, 22),
        6.5: (21, 22), 10.0: (21, 22),
    },
    "Q": {
        0.065: (3, 4), 0.10: (5, 6), 0.15: (7, 8), 0.25: (10, 11), 0.40: (14, 15),
        0.65: (21, 22), 1.0: (21, 22), 1.5: (21, 22), 2.5: (21, 22), 4.0: (21, 22),
        6.5: (21, 22), 10.0: (21, 22),
    },
    "R": {
        0.065: (5, 6), 0.10: (7, 8), 0.15: (10, 11), 0.25: (14, 15), 0.40: (21, 22),
        0.65: (21, 22), 1.0: (21, 22), 1.5: (21, 22), 2.5: (21, 22), 4.0: (21, 22),
        6.5: (21, 22), 10.0: (21, 22),
    },
}

# Tightened inspection accept/reject numbers (generally Ac-1 from normal)
TIGHTENED_PLANS: dict[str, dict[float, tuple[int, int]]] = {}
for _letter, _aql_map in NORMAL_PLANS.items():
    TIGHTENED_PLANS[_letter] = {}
    for _aql, (_ac, _re) in _aql_map.items():
        t_ac = max(0, _ac - 1) if _ac > 0 else 0
        TIGHTENED_PLANS[_letter][_aql] = (t_ac, t_ac + 1)

# Reduced inspection: sample size is roughly 2/5 of normal, more lenient accept
REDUCED_SAMPLE_MULTIPLIER = 0.4

# Valid AQL values
VALID_AQLS = [0.065, 0.10, 0.15, 0.25, 0.40, 0.65, 1.0, 1.5, 2.5, 4.0, 6.5, 10.0]


def _find_nearest_aql(aql: float) -> float:
    """Find the nearest valid AQL value."""
    return min(VALID_AQLS, key=lambda x: abs(x - aql))


def _get_code_letter(lot_size: int, general_level: int) -> str:
    """Look up code letter from lot size and general inspection level."""
    level_key = {1: "I", 2: "II", 3: "III"}.get(general_level, "II")

    for min_lot, max_lot, levels in LOT_SIZE_TABLE:
        if min_lot <= lot_size <= max_lot:
            return levels[level_key]

    # Default to last entry for very large lots
    return LOT_SIZE_TABLE[-1][2][level_key]


def calculate_sampling_plan(
    lot_size: int,
    aql: float = 1.0,
    inspection_level: str = "normal",
    general_level: int = 2,
) -> SamplingPlan:
    """Calculate an AQL sampling plan per ANSI/ASQ Z1.4.

    Args:
        lot_size: Total number of units in the lot.
        aql: Acceptable Quality Level (percent defective).
        inspection_level: normal, tightened, or reduced.
        general_level: I, II, or III (1, 2, or 3).

    Returns:
        SamplingPlan with sample size, accept/reject numbers.
    """
    if lot_size < 2:
        raise ValueError("Lot size must be at least 2")
    if aql <= 0:
        raise ValueError("AQL must be positive")
    if general_level not in (1, 2, 3):
        raise ValueError("General level must be 1 (I), 2 (II), or 3 (III)")
    if inspection_level not in ("normal", "tightened", "reduced"):
        raise ValueError("Inspection level must be normal, tightened, or reduced")

    # Find nearest valid AQL
    nearest_aql = _find_nearest_aql(aql)

    # Get code letter
    code_letter = _get_code_letter(lot_size, general_level)

    # Get sample size
    sample_size = CODE_LETTER_SAMPLE_SIZE.get(code_letter, 5)

    # Get accept/reject numbers
    if inspection_level == "tightened":
        plans = TIGHTENED_PLANS
    else:
        plans = NORMAL_PLANS

    letter_plans = plans.get(code_letter, {})
    ac, re = letter_plans.get(nearest_aql, (0, 1))

    if inspection_level == "reduced":
        sample_size = max(2, int(sample_size * REDUCED_SAMPLE_MULTIPLIER))
        # Reduced plans are more lenient
        ac = max(0, ac)

    # Ensure sample size does not exceed lot size
    if sample_size > lot_size:
        sample_size = lot_size

    plan = SamplingPlan(
        lot_size=lot_size,
        aql=nearest_aql,
        inspection_level=inspection_level,
        general_level=general_level,
        code_letter=code_letter,
        sample_size=sample_size,
        accept_number=ac,
        reject_number=re,
        plan_type="single",
    )

    # Calculate OC curve
    plan.oc_curve = calculate_oc_curve(sample_size, ac)

    return plan


def calculate_oc_curve(
    sample_size: int,
    accept_number: int,
    quality_levels: Optional[list[float]] = None,
) -> list[dict[str, float]]:
    """Calculate Operating Characteristic curve.

    The OC curve shows the probability of accepting a lot as a function
    of the lot's actual quality level (fraction defective).

    Args:
        sample_size: Number of units inspected.
        accept_number: Maximum number of defectives to accept.
        quality_levels: Optional list of defect rates to evaluate.

    Returns:
        List of (quality_level, probability_of_acceptance) points.
    """
    if quality_levels is None:
        quality_levels = [
            0.001, 0.005, 0.01, 0.02, 0.03, 0.05, 0.07,
            0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50,
        ]

    oc_points = []
    for p in quality_levels:
        # Use Poisson approximation for np < 20, binomial otherwise
        np_val = sample_size * p
        if np_val < 20:
            # Poisson CDF
            prob = _poisson_cdf(accept_number, np_val)
        else:
            # Normal approximation to binomial
            mu = sample_size * p
            sigma = math.sqrt(sample_size * p * (1 - p))
            if sigma > 0:
                z = (accept_number + 0.5 - mu) / sigma
                prob = _norm_cdf(z)
            else:
                prob = 1.0 if accept_number >= mu else 0.0

        oc_points.append({
            "quality_level": round(p * 100, 3),  # as percentage
            "probability_of_acceptance": round(max(0.0, min(1.0, prob)), 4),
        })

    return oc_points


def _poisson_cdf(k: int, lam: float) -> float:
    """Cumulative Poisson distribution P(X <= k)."""
    if lam <= 0:
        return 1.0
    total = 0.0
    for i in range(k + 1):
        total += (lam ** i) * math.exp(-lam) / math.factorial(i)
    return min(1.0, total)


def _norm_cdf(z: float) -> float:
    """Standard normal CDF."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def determine_switching(
    recent_lot_results: list[bool],
    current_level: str = "normal",
    production_steady: bool = True,
) -> dict[str, Any]:
    """Determine if switching rules require a change in inspection level.

    ANSI/ASQ Z1.4 switching rules:
    - Normal -> Tightened: 2 of 5 consecutive lots rejected
    - Tightened -> Normal: 5 consecutive lots accepted
    - Normal -> Reduced: 10 consecutive lots accepted AND production steady
    - Reduced -> Normal: 1 lot rejected

    Args:
        recent_lot_results: List of recent lot results (True=accepted, False=rejected).
                           Most recent last.
        current_level: Current inspection level (normal/tightened/reduced).
        production_steady: Whether production rate/quality is steady.

    Returns:
        Dict with switch_to and reason.
    """
    if not recent_lot_results:
        return {"switch_to": current_level, "reason": "No lot history available"}

    n = len(recent_lot_results)

    if current_level == "normal":
        # Check for switch to tightened: 2 of last 5 rejected
        last_5 = recent_lot_results[-5:] if n >= 5 else recent_lot_results
        rejected_count = sum(1 for r in last_5 if not r)
        if rejected_count >= 2 and len(last_5) >= 5:
            return {
                "switch_to": "tightened",
                "reason": f"Switch to tightened: {rejected_count} of last 5 lots rejected",
            }

        # Check for switch to reduced: 10 consecutive accepted + steady
        last_10 = recent_lot_results[-10:] if n >= 10 else recent_lot_results
        if len(last_10) >= 10 and all(last_10) and production_steady:
            return {
                "switch_to": "reduced",
                "reason": "Switch to reduced: 10 consecutive lots accepted and production steady",
            }

    elif current_level == "tightened":
        # Check for switch to normal: 5 consecutive accepted
        last_5 = recent_lot_results[-5:] if n >= 5 else recent_lot_results
        if len(last_5) >= 5 and all(last_5):
            return {
                "switch_to": "normal",
                "reason": "Switch to normal: 5 consecutive lots accepted under tightened inspection",
            }

        # Discontinue: 10 consecutive lots rejected under tightened
        last_10 = recent_lot_results[-10:] if n >= 10 else recent_lot_results
        if len(last_10) >= 10 and not any(last_10):
            return {
                "switch_to": "discontinued",
                "reason": "DISCONTINUE: 10 consecutive lots rejected under tightened inspection. "
                          "Suspend acceptance and require supplier corrective action.",
            }

    elif current_level == "reduced":
        # Switch back to normal: any lot rejected
        if not recent_lot_results[-1]:
            return {
                "switch_to": "normal",
                "reason": "Switch to normal: lot rejected under reduced inspection",
            }

    return {"switch_to": current_level, "reason": "No switching rule triggered; maintain current level"}


def calculate_lot_disposition(
    defects_found: int,
    accept_number: int,
    reject_number: int,
) -> dict[str, Any]:
    """Determine lot disposition based on sampling results.

    Args:
        defects_found: Number of defectives found in sample.
        accept_number: Acceptance number from sampling plan.
        reject_number: Rejection number from sampling plan.

    Returns:
        Disposition result with recommendation.
    """
    if defects_found <= accept_number:
        disposition = "accept"
        recommendation = (
            f"LOT ACCEPTED: {defects_found} defectives found, acceptance number is {accept_number}. "
            "Release lot to next operation or customer."
        )
    elif defects_found >= reject_number:
        disposition = "reject"
        recommendation = (
            f"LOT REJECTED: {defects_found} defectives found, rejection number is {reject_number}. "
            "Quarantine lot. Options: 100% sort, return to supplier, scrap, or rework."
        )
    else:
        disposition = "indeterminate"
        recommendation = (
            f"Between accept ({accept_number}) and reject ({reject_number}): "
            "proceed to second sample if using double sampling, "
            "or apply engineering judgment."
        )

    return {
        "disposition": disposition,
        "defects_found": defects_found,
        "accept_number": accept_number,
        "reject_number": reject_number,
        "recommendation": recommendation,
    }


def get_aql_table() -> list[dict[str, Any]]:
    """Return the complete AQL reference table."""
    table = []
    for aql in VALID_AQLS:
        sigma_approx = 3.0 + (1.0 - math.log10(max(aql, 0.001))) * 0.8
        table.append({
            "aql": aql,
            "description": f"{aql}% AQL",
            "approx_sigma": round(sigma_approx, 1),
            "use_case": _aql_use_case(aql),
        })
    return table


def _aql_use_case(aql: float) -> str:
    """Describe typical use case for an AQL value."""
    if aql <= 0.10:
        return "Critical defects, safety-critical items, aerospace, medical devices"
    elif aql <= 0.25:
        return "Major defects for high-reliability products"
    elif aql <= 0.65:
        return "Major defects, automotive industry standard"
    elif aql <= 1.5:
        return "General manufacturing, major defects for consumer products"
    elif aql <= 4.0:
        return "Minor defects, cosmetic requirements"
    else:
        return "Minor defects, low-risk cosmetic applications"
