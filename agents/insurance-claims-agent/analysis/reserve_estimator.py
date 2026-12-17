"""
Reserve estimation — loss development factors, case reserves by injury type,
IBNR (Incurred But Not Reported), and severity-based models.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from config import get_settings

settings = get_settings()


# ── Loss Development Factors by Claim Type ────────────────────
# These represent the expected ratio of ultimate loss to current known loss
# at various maturity points (months since loss).

LOSS_DEVELOPMENT_FACTORS: dict[str, dict[int, float]] = {
    "auto_collision": {
        3: 1.25, 6: 1.15, 12: 1.08, 24: 1.03, 36: 1.01, 48: 1.00,
    },
    "auto_liability": {
        3: 1.80, 6: 1.55, 12: 1.35, 24: 1.18, 36: 1.08, 48: 1.03, 60: 1.01,
    },
    "bodily_injury": {
        3: 2.10, 6: 1.75, 12: 1.50, 24: 1.28, 36: 1.15, 48: 1.08, 60: 1.03,
    },
    "property_damage": {
        3: 1.15, 6: 1.08, 12: 1.03, 24: 1.01, 36: 1.00,
    },
    "homeowners": {
        3: 1.40, 6: 1.25, 12: 1.12, 24: 1.05, 36: 1.02, 48: 1.00,
    },
    "workers_compensation": {
        3: 2.50, 6: 2.00, 12: 1.65, 24: 1.40, 36: 1.22, 48: 1.12, 60: 1.05, 72: 1.02,
    },
}

# ── Case Reserve Benchmarks by Injury Severity ───────────────

CASE_RESERVE_BY_SEVERITY: dict[int, dict[str, Any]] = {
    1: {
        "label": "Minor",
        "medical_range": (500, 5000),
        "lost_wages_range": (0, 2000),
        "pain_suffering_multiplier": 1.0,
        "typical_duration_months": 3,
    },
    2: {
        "label": "Moderate",
        "medical_range": (5000, 25000),
        "lost_wages_range": (2000, 15000),
        "pain_suffering_multiplier": 1.5,
        "typical_duration_months": 6,
    },
    3: {
        "label": "Significant",
        "medical_range": (25000, 75000),
        "lost_wages_range": (10000, 40000),
        "pain_suffering_multiplier": 2.5,
        "typical_duration_months": 12,
    },
    4: {
        "label": "Severe",
        "medical_range": (75000, 250000),
        "lost_wages_range": (25000, 100000),
        "pain_suffering_multiplier": 4.0,
        "typical_duration_months": 24,
    },
    5: {
        "label": "Catastrophic",
        "medical_range": (250000, 1000000),
        "lost_wages_range": (100000, 500000),
        "pain_suffering_multiplier": 5.0,
        "typical_duration_months": 60,
    },
}

# ── IBNR Factors by Claim Type ────────────────────────────────
# Percentage of current known reserves to add for IBNR

IBNR_FACTORS: dict[str, float] = {
    "auto_collision": 0.08,
    "auto_comprehensive": 0.05,
    "auto_liability": 0.20,
    "property_damage": 0.06,
    "bodily_injury": 0.25,
    "personal_injury_protection": 0.15,
    "uninsured_motorist": 0.18,
    "homeowners": 0.10,
    "renters": 0.08,
    "commercial_property": 0.12,
    "workers_compensation": 0.30,
    "general_liability": 0.22,
}


def _get_loss_development_factor(claim_type: str, months_since_loss: int) -> float:
    """
    Look up the appropriate loss development factor for a claim type
    and maturity in months.
    """
    factors = LOSS_DEVELOPMENT_FACTORS.get(claim_type, LOSS_DEVELOPMENT_FACTORS.get("auto_collision", {}))

    # Find the closest maturity bracket
    sorted_months = sorted(factors.keys())
    if not sorted_months:
        return settings.reserve.loss_development_factor

    if months_since_loss <= sorted_months[0]:
        return factors[sorted_months[0]]

    for i in range(len(sorted_months) - 1):
        if sorted_months[i] <= months_since_loss < sorted_months[i + 1]:
            # Linear interpolation
            m1, m2 = sorted_months[i], sorted_months[i + 1]
            f1, f2 = factors[m1], factors[m2]
            ratio = (months_since_loss - m1) / (m2 - m1)
            return f1 + ratio * (f2 - f1)

    return factors[sorted_months[-1]]


def estimate_case_reserve(
    *,
    injury_severity: int,
    medical_costs_to_date: Decimal = Decimal("0"),
    lost_wages_to_date: Decimal = Decimal("0"),
    property_damage: Decimal = Decimal("0"),
) -> dict[str, Any]:
    """
    Estimate case reserves based on injury severity and current costs.
    Uses severity-based benchmarks and known costs.
    """
    severity = max(1, min(5, injury_severity))
    benchmark = CASE_RESERVE_BY_SEVERITY[severity]

    # Medical reserve: max of current costs projected or benchmark midpoint
    med_low, med_high = benchmark["medical_range"]
    benchmark_medical = Decimal(str((med_low + med_high) / 2))
    projected_medical = max(medical_costs_to_date * Decimal("1.5"), benchmark_medical)

    # Lost wages reserve
    wage_low, wage_high = benchmark["lost_wages_range"]
    benchmark_wages = Decimal(str((wage_low + wage_high) / 2))
    projected_wages = max(lost_wages_to_date * Decimal("1.3"), benchmark_wages)

    # Pain & suffering
    multiplier = Decimal(str(benchmark["pain_suffering_multiplier"]))
    pain_suffering = projected_medical * multiplier

    # Property damage reserve (if applicable)
    property_reserve = property_damage * Decimal("1.1")  # 10% buffer

    total = projected_medical + projected_wages + pain_suffering + property_reserve

    return {
        "reserve_type": "case_reserve",
        "severity_level": severity,
        "severity_label": benchmark["label"],
        "medical_reserve": str(projected_medical),
        "lost_wages_reserve": str(projected_wages),
        "pain_suffering_reserve": str(pain_suffering),
        "pain_suffering_multiplier": str(multiplier),
        "property_reserve": str(property_reserve),
        "total_case_reserve": str(total),
        "typical_duration_months": benchmark["typical_duration_months"],
        "methodology": "severity_based_benchmark",
    }


def estimate_ibnr(
    *,
    claim_type: str,
    case_reserve: Decimal,
) -> dict[str, Any]:
    """
    Estimate IBNR (Incurred But Not Reported) reserve component.
    """
    ibnr_factor = IBNR_FACTORS.get(claim_type, 0.15)
    ibnr_amount = case_reserve * Decimal(str(ibnr_factor))

    return {
        "reserve_type": "ibnr",
        "ibnr_factor": ibnr_factor,
        "case_reserve_basis": str(case_reserve),
        "ibnr_amount": str(ibnr_amount),
        "methodology": "factor_based",
    }


def apply_loss_development(
    *,
    claim_type: str,
    current_incurred: Decimal,
    months_since_loss: int,
) -> dict[str, Any]:
    """
    Apply loss development factor to project ultimate loss.
    """
    ldf = _get_loss_development_factor(claim_type, months_since_loss)
    ultimate_loss = current_incurred * Decimal(str(ldf))
    development_reserve = ultimate_loss - current_incurred

    return {
        "reserve_type": "loss_development",
        "loss_development_factor": round(ldf, 4),
        "current_incurred": str(current_incurred),
        "projected_ultimate": str(ultimate_loss),
        "additional_reserve": str(development_reserve),
        "months_since_loss": months_since_loss,
        "methodology": "loss_development_factor",
    }


async def estimate_reserves(
    *,
    claim_type: str,
    injury_severity: int = 1,
    medical_costs_to_date: Decimal = Decimal("0"),
    lost_wages_to_date: Decimal = Decimal("0"),
    property_damage: Decimal = Decimal("0"),
    months_since_loss: int = 0,
) -> dict[str, Any]:
    """
    Full reserve estimation combining case reserves, IBNR, and loss development.
    """
    # 1. Case reserve
    case = estimate_case_reserve(
        injury_severity=injury_severity,
        medical_costs_to_date=medical_costs_to_date,
        lost_wages_to_date=lost_wages_to_date,
        property_damage=property_damage,
    )
    case_total = Decimal(case["total_case_reserve"])

    # 2. IBNR
    ibnr = estimate_ibnr(claim_type=claim_type, case_reserve=case_total)
    ibnr_amount = Decimal(ibnr["ibnr_amount"])

    # 3. Loss development
    current_incurred = medical_costs_to_date + lost_wages_to_date + property_damage
    ldf = apply_loss_development(
        claim_type=claim_type,
        current_incurred=current_incurred if current_incurred > 0 else case_total,
        months_since_loss=months_since_loss,
    )
    ldf_reserve = Decimal(ldf["additional_reserve"])

    # Total reserve
    total_reserve = case_total + ibnr_amount + max(ldf_reserve, Decimal("0"))

    # Adequacy assessment
    confidence = settings.reserve.confidence_level
    if injury_severity <= 2 and months_since_loss >= 6:
        adequacy = "adequate"
    elif injury_severity >= 4 and months_since_loss < 6:
        adequacy = "developing"
    elif months_since_loss < 3:
        adequacy = "preliminary"
    else:
        adequacy = "under_review"

    reserves_breakdown = [
        {
            "reserve_type": "case_reserve",
            "amount": str(case_total),
            "case_reserve": str(case_total),
            "ibnr_reserve": "0",
            "loss_development": "1.0000",
            "confidence_level": str(confidence),
            "methodology": "severity_based_benchmark",
            "notes": f"Severity {injury_severity} ({case['severity_label']}): medical={case['medical_reserve']}, wages={case['lost_wages_reserve']}, P&S={case['pain_suffering_reserve']}, property={case['property_reserve']}",
        },
        {
            "reserve_type": "ibnr",
            "amount": str(ibnr_amount),
            "case_reserve": "0",
            "ibnr_reserve": str(ibnr_amount),
            "loss_development": "1.0000",
            "confidence_level": str(confidence),
            "methodology": "factor_based",
            "notes": f"IBNR factor {ibnr['ibnr_factor']:.0%} applied to case reserve",
        },
        {
            "reserve_type": "loss_development",
            "amount": str(max(ldf_reserve, Decimal("0"))),
            "case_reserve": "0",
            "ibnr_reserve": "0",
            "loss_development": str(ldf["loss_development_factor"]),
            "confidence_level": str(confidence),
            "methodology": "loss_development_factor",
            "notes": f"LDF {ldf['loss_development_factor']} at {months_since_loss} months maturity",
        },
    ]

    return {
        "reserves": reserves_breakdown,
        "total_reserve": str(total_reserve),
        "total_case_reserve": str(case_total),
        "total_ibnr": str(ibnr_amount),
        "total_loss_development": str(max(ldf_reserve, Decimal("0"))),
        "adequacy_rating": adequacy,
        "confidence_level": str(confidence),
        "notes": (
            f"Reserve estimate for {claim_type} claim with severity {injury_severity} "
            f"at {months_since_loss} months maturity. Adequacy: {adequacy}."
        ),
    }
