"""
Damage assessment — vehicle repair vs total loss, property damage,
bodily injury severity, and pain & suffering multiplier calculation.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional


# ── Vehicle Damage Benchmarks ─────────────────────────────────

VEHICLE_DAMAGE_THRESHOLDS = {
    "minor_dent_scratch": {"low": 500, "high": 2000, "repair_days": 3},
    "bumper_replacement": {"low": 1500, "high": 4000, "repair_days": 5},
    "fender_damage": {"low": 2000, "high": 6000, "repair_days": 7},
    "door_damage": {"low": 2500, "high": 8000, "repair_days": 7},
    "hood_trunk": {"low": 3000, "high": 8000, "repair_days": 10},
    "frame_damage": {"low": 5000, "high": 15000, "repair_days": 21},
    "suspension_damage": {"low": 2000, "high": 8000, "repair_days": 10},
    "engine_damage": {"low": 5000, "high": 20000, "repair_days": 30},
    "transmission_damage": {"low": 3000, "high": 12000, "repair_days": 14},
    "airbag_deployment": {"low": 3000, "high": 8000, "repair_days": 7},
    "windshield_glass": {"low": 300, "high": 1500, "repair_days": 1},
    "electrical_damage": {"low": 1000, "high": 5000, "repair_days": 7},
}

# ── Total Loss Thresholds by State ────────────────────────────
# Percentage of ACV at which a vehicle is considered a total loss

TOTAL_LOSS_THRESHOLDS: dict[str, float] = {
    "AL": 0.75, "AK": 0.80, "AZ": 0.65, "AR": 0.70, "CA": 0.80,
    "CO": 1.00, "CT": 0.80, "DE": 0.75, "FL": 0.80, "GA": 0.75,
    "HI": 0.75, "ID": 0.75, "IL": 0.80, "IN": 0.70, "IA": 0.70,
    "KS": 0.75, "KY": 0.75, "LA": 0.75, "ME": 0.75, "MD": 0.75,
    "MA": 0.75, "MI": 0.75, "MN": 0.70, "MS": 0.75, "MO": 0.80,
    "MT": 0.80, "NE": 0.75, "NV": 0.65, "NH": 0.75, "NJ": 0.80,
    "NM": 0.75, "NY": 0.75, "NC": 0.75, "ND": 0.75, "OH": 0.80,
    "OK": 0.60, "OR": 0.80, "PA": 0.80, "RI": 0.75, "SC": 0.75,
    "SD": 0.75, "TN": 0.75, "TX": 1.00, "UT": 0.75, "VT": 0.80,
    "VA": 0.75, "WA": 0.80, "WV": 0.75, "WI": 0.70, "WY": 0.75,
}

# ── Pain & Suffering Multipliers ──────────────────────────────

PAIN_SUFFERING_FACTORS = {
    1: {"multiplier": 1.0, "label": "Minor soft tissue, quick recovery"},
    2: {"multiplier": 1.5, "label": "Moderate injury, extended treatment required"},
    3: {"multiplier": 2.5, "label": "Significant injury, possible surgery, long recovery"},
    4: {"multiplier": 4.0, "label": "Severe injury, surgery required, permanent effects likely"},
    5: {"multiplier": 5.0, "label": "Catastrophic/life-altering, significant disability"},
}


def assess_vehicle_damage(
    *,
    damage_areas: list[str],
    vehicle_year: int = 2020,
    vehicle_make: str = "",
    vehicle_model: str = "",
    mileage: int = 0,
    actual_cash_value: Decimal = Decimal("25000"),
    state: str = "CA",
) -> dict[str, Any]:
    """
    Assess vehicle damage and determine repair vs. total loss.
    """
    total_repair_low = Decimal("0")
    total_repair_high = Decimal("0")
    total_repair_days = 0
    damage_items: list[dict[str, Any]] = []

    for area in damage_areas:
        area_key = area.lower().replace(" ", "_").replace("-", "_")
        if area_key in VEHICLE_DAMAGE_THRESHOLDS:
            bench = VEHICLE_DAMAGE_THRESHOLDS[area_key]
            low = Decimal(str(bench["low"]))
            high = Decimal(str(bench["high"]))
            total_repair_low += low
            total_repair_high += high
            total_repair_days = max(total_repair_days, bench["repair_days"])
            damage_items.append({
                "area": area,
                "estimate_low": str(low),
                "estimate_high": str(high),
                "repair_days": bench["repair_days"],
            })
        else:
            # Unknown area — use default moderate estimate
            total_repair_low += Decimal("2000")
            total_repair_high += Decimal("6000")
            total_repair_days = max(total_repair_days, 7)
            damage_items.append({
                "area": area,
                "estimate_low": "2000",
                "estimate_high": "6000",
                "repair_days": 7,
                "note": "Default estimate — specific area not in benchmark database",
            })

    repair_estimate = (total_repair_low + total_repair_high) / 2

    # Age/mileage depreciation factor
    current_year = 2024
    age = max(0, current_year - vehicle_year)
    depreciation = max(Decimal("0.3"), Decimal("1.0") - Decimal(str(age * 0.08)))

    # Total loss determination
    tl_threshold = TOTAL_LOSS_THRESHOLDS.get(state, 0.75)
    tl_amount = actual_cash_value * Decimal(str(tl_threshold))
    is_total_loss = repair_estimate >= tl_amount

    # Salvage value (typically 15-25% of ACV for total losses)
    salvage_value = actual_cash_value * Decimal("0.20") if is_total_loss else Decimal("0")

    # Diminished value (typically 10-25% of ACV for repairable vehicles)
    if not is_total_loss and repair_estimate > actual_cash_value * Decimal("0.25"):
        diminished_value = actual_cash_value * Decimal("0.15")
    elif not is_total_loss and repair_estimate > actual_cash_value * Decimal("0.10"):
        diminished_value = actual_cash_value * Decimal("0.08")
    else:
        diminished_value = Decimal("0")

    # Rental car estimate (while in repair)
    rental_daily_rate = Decimal("45")
    rental_cost = rental_daily_rate * Decimal(str(total_repair_days)) if not is_total_loss else Decimal("0")

    return {
        "description": f"Vehicle damage assessment for {vehicle_year} {vehicle_make} {vehicle_model}".strip(),
        "damage_items": damage_items,
        "repair_estimate_low": str(total_repair_low),
        "repair_estimate_high": str(total_repair_high),
        "repair_estimate": str(repair_estimate),
        "repair_days": total_repair_days,
        "total_loss": is_total_loss,
        "total_loss_threshold": str(tl_threshold),
        "total_loss_amount": str(tl_amount),
        "actual_cash_value": str(actual_cash_value),
        "salvage_value": str(salvage_value),
        "diminished_value": str(diminished_value),
        "rental_cost": str(rental_cost),
        "vehicle_info": {
            "year": vehicle_year,
            "make": vehicle_make,
            "model": vehicle_model,
            "mileage": mileage,
            "depreciation_factor": str(depreciation),
            "state": state,
        },
    }


def assess_property_damage(
    *,
    damage_description: str,
    property_type: str = "residential",
    estimated_repair: Decimal = Decimal("0"),
    replacement_cost: Decimal = Decimal("0"),
    age_years: int = 0,
    contents_damage: Decimal = Decimal("0"),
) -> dict[str, Any]:
    """
    Assess property damage with repair vs. replacement analysis.
    """
    # Depreciation for actual cash value
    depreciation_rate = Decimal("0.02")  # 2% per year
    depreciation = min(Decimal("0.70"), depreciation_rate * Decimal(str(age_years)))
    actual_cash_value = replacement_cost * (Decimal("1") - depreciation)

    # Determine if replacement is more economical
    replace_threshold = Decimal("0.65")
    should_replace = (
        estimated_repair > replacement_cost * replace_threshold
        if replacement_cost > 0 else False
    )

    # Apply appropriate valuation
    if should_replace:
        settlement_basis = replacement_cost
        valuation_method = "replacement_cost"
    else:
        settlement_basis = estimated_repair
        valuation_method = "repair_cost"

    total_property_damage = settlement_basis + contents_damage

    return {
        "description": damage_description,
        "property_type": property_type,
        "repair_estimate": str(estimated_repair),
        "replacement_cost": str(replacement_cost),
        "actual_cash_value": str(actual_cash_value),
        "contents_damage": str(contents_damage),
        "depreciation_rate": str(depreciation_rate),
        "total_depreciation": str(depreciation),
        "should_replace": should_replace,
        "valuation_method": valuation_method,
        "settlement_basis": str(settlement_basis),
        "total_property_damage": str(total_property_damage),
    }


def assess_bodily_injury(
    *,
    injury_description: str,
    injury_severity: int = 1,
    medical_expenses: Decimal = Decimal("0"),
    future_medical: Decimal = Decimal("0"),
    lost_wages: Decimal = Decimal("0"),
    future_lost_wages: Decimal = Decimal("0"),
    permanent_impairment_pct: Decimal = Decimal("0"),
    age: int = 35,
) -> dict[str, Any]:
    """
    Assess bodily injury damages including economic and non-economic components.
    """
    severity = max(1, min(5, injury_severity))

    # Total economic damages
    total_medical = medical_expenses + future_medical
    total_wages = lost_wages + future_lost_wages
    total_economic = total_medical + total_wages

    # Permanent impairment value
    # Based on whole-person impairment rating and remaining work-life expectancy
    work_life_years = max(0, 65 - age)
    annual_earnings_estimate = lost_wages * Decimal("26") if lost_wages > 0 else Decimal("50000")
    impairment_value = (
        annual_earnings_estimate * Decimal(str(work_life_years))
        * permanent_impairment_pct / Decimal("100")
    ) if permanent_impairment_pct > 0 else Decimal("0")

    total_economic += impairment_value

    return {
        "description": injury_description,
        "injury_severity": severity,
        "severity_label": PAIN_SUFFERING_FACTORS[severity]["label"],
        "medical_expenses": str(medical_expenses),
        "future_medical": str(future_medical),
        "total_medical": str(total_medical),
        "lost_wages": str(lost_wages),
        "future_lost_wages": str(future_lost_wages),
        "total_lost_wages": str(total_wages),
        "permanent_impairment_pct": str(permanent_impairment_pct),
        "impairment_value": str(impairment_value),
        "total_economic_damages": str(total_economic),
        "claimant_age": age,
        "remaining_work_life_years": work_life_years,
    }


def calculate_pain_and_suffering(
    *,
    total_medical_expenses: Decimal,
    injury_severity: int = 1,
    factors: Optional[list[str]] = None,
    methodology: str = "multiplier",
) -> dict[str, Any]:
    """
    Calculate pain and suffering damages.

    Methodologies:
    - "multiplier": Medical costs x severity multiplier
    - "per_diem": Daily rate x recovery days
    """
    severity = max(1, min(5, injury_severity))
    ps_info = PAIN_SUFFERING_FACTORS[severity]
    base_multiplier = Decimal(str(ps_info["multiplier"]))

    # Adjust multiplier based on aggravating/mitigating factors
    factor_adjustment = Decimal("0")
    active_factors: list[str] = []

    aggravating_factors = {
        "permanent_scarring": Decimal("0.5"),
        "chronic_pain": Decimal("0.5"),
        "loss_of_consortium": Decimal("0.3"),
        "emotional_distress": Decimal("0.3"),
        "loss_of_enjoyment": Decimal("0.4"),
        "pre_existing_aggravated": Decimal("0.3"),
        "surgical_intervention": Decimal("0.5"),
        "lengthy_recovery": Decimal("0.3"),
        "young_claimant": Decimal("0.2"),
        "primary_breadwinner": Decimal("0.3"),
    }

    mitigating_factors = {
        "pre_existing_condition": Decimal("-0.3"),
        "delayed_treatment": Decimal("-0.2"),
        "minimal_treatment": Decimal("-0.2"),
        "quick_recovery": Decimal("-0.3"),
        "comparative_negligence": Decimal("-0.4"),
    }

    for factor in (factors or []):
        factor_key = factor.lower().replace(" ", "_").replace("-", "_")
        if factor_key in aggravating_factors:
            factor_adjustment += aggravating_factors[factor_key]
            active_factors.append(f"+{factor}")
        elif factor_key in mitigating_factors:
            factor_adjustment += mitigating_factors[factor_key]
            active_factors.append(f"{factor}")

    adjusted_multiplier = max(Decimal("0.5"), base_multiplier + factor_adjustment)

    if methodology == "multiplier":
        amount = total_medical_expenses * adjusted_multiplier
    else:
        # Per diem: estimate recovery days from severity
        recovery_days = {1: 30, 2: 90, 3: 180, 4: 365, 5: 730}
        days = recovery_days.get(severity, 90)
        daily_rate = Decimal("150") * Decimal(str(severity))
        amount = daily_rate * Decimal(str(days))

    return {
        "methodology": methodology,
        "base_multiplier": str(base_multiplier),
        "factor_adjustment": str(factor_adjustment),
        "adjusted_multiplier": str(adjusted_multiplier),
        "severity_label": ps_info["label"],
        "total_medical_basis": str(total_medical_expenses),
        "amount": str(amount),
        "active_factors": active_factors,
    }


async def assess_damages(
    *,
    claim_type: str,
    description: str,
    # Vehicle damage params
    damage_areas: Optional[list[str]] = None,
    vehicle_year: int = 2020,
    vehicle_make: str = "",
    vehicle_model: str = "",
    actual_cash_value: Decimal = Decimal("25000"),
    state: str = "CA",
    # Property damage params
    property_repair_estimate: Decimal = Decimal("0"),
    property_replacement_cost: Decimal = Decimal("0"),
    contents_damage: Decimal = Decimal("0"),
    # Bodily injury params
    injury_severity: int = 1,
    medical_expenses: Decimal = Decimal("0"),
    future_medical: Decimal = Decimal("0"),
    lost_wages: Decimal = Decimal("0"),
    future_lost_wages: Decimal = Decimal("0"),
    permanent_impairment_pct: Decimal = Decimal("0"),
    claimant_age: int = 35,
    # Pain & suffering
    ps_factors: Optional[list[str]] = None,
) -> dict[str, Any]:
    """
    Comprehensive damage assessment combining vehicle, property, bodily injury,
    and pain & suffering.
    """
    result: dict[str, Any] = {
        "claim_type": claim_type,
        "description": description,
    }

    total_estimated = Decimal("0")

    # Vehicle damage
    if damage_areas and claim_type in ("auto_collision", "auto_comprehensive", "auto_liability"):
        vehicle = assess_vehicle_damage(
            damage_areas=damage_areas,
            vehicle_year=vehicle_year,
            vehicle_make=vehicle_make,
            vehicle_model=vehicle_model,
            actual_cash_value=actual_cash_value,
            state=state,
        )
        result["vehicle_damage"] = vehicle
        repair_est = Decimal(vehicle["repair_estimate"])
        if vehicle["total_loss"]:
            total_estimated += actual_cash_value - Decimal(vehicle["salvage_value"])
        else:
            total_estimated += repair_est + Decimal(vehicle["diminished_value"]) + Decimal(vehicle["rental_cost"])

    # Property damage
    if property_repair_estimate > 0 or property_replacement_cost > 0:
        prop = assess_property_damage(
            damage_description=description,
            estimated_repair=property_repair_estimate,
            replacement_cost=property_replacement_cost,
            contents_damage=contents_damage,
        )
        result["property_damage"] = prop
        total_estimated += Decimal(prop["total_property_damage"])

    # Bodily injury
    if injury_severity > 0 and (medical_expenses > 0 or future_medical > 0):
        bi = assess_bodily_injury(
            injury_description=description,
            injury_severity=injury_severity,
            medical_expenses=medical_expenses,
            future_medical=future_medical,
            lost_wages=lost_wages,
            future_lost_wages=future_lost_wages,
            permanent_impairment_pct=permanent_impairment_pct,
            age=claimant_age,
        )
        result["bodily_injury"] = bi
        total_estimated += Decimal(bi["total_economic_damages"])

        # Pain & suffering
        total_medical = medical_expenses + future_medical
        ps = calculate_pain_and_suffering(
            total_medical_expenses=total_medical,
            injury_severity=injury_severity,
            factors=ps_factors,
        )
        result["pain_suffering"] = ps
        total_estimated += Decimal(ps["amount"])

    result["total_estimated"] = str(total_estimated)

    # Confidence score based on data completeness
    data_points = sum([
        bool(damage_areas),
        medical_expenses > 0,
        lost_wages > 0,
        property_repair_estimate > 0,
        injury_severity > 1,
    ])
    result["confidence_score"] = str(min(Decimal("0.95"), Decimal(str(data_points * 0.19))))

    return result
