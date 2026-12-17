"""Tool handler: optimize_rop - Rate of penetration optimization."""

from __future__ import annotations

import math
import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession


# Drill bit recommendations by formation type
BIT_RECOMMENDATIONS: dict[str, dict[str, Any]] = {
    "sandstone": {
        "primary_bit": "PDC (polycrystalline diamond compact)",
        "iadc_code": "M323",
        "cutter_size_mm": 16,
        "blade_count": 5,
        "backup_bit": "Roller cone (insert/TCI)",
        "nozzle_count": 6,
        "rop_range_ft_hr": (50, 200),
        "wob_range_klbs": (10, 35),
        "rpm_range": (80, 200),
        "typical_footage_ft": 3000,
    },
    "shale": {
        "primary_bit": "PDC with aggressive gauge cutters",
        "iadc_code": "M433",
        "cutter_size_mm": 13,
        "blade_count": 6,
        "backup_bit": "PDC with higher blade count",
        "nozzle_count": 7,
        "rop_range_ft_hr": (30, 150),
        "wob_range_klbs": (8, 30),
        "rpm_range": (100, 250),
        "typical_footage_ft": 2500,
    },
    "limestone": {
        "primary_bit": "PDC with hybrid design",
        "iadc_code": "M323",
        "cutter_size_mm": 13,
        "blade_count": 7,
        "backup_bit": "Roller cone (TCI) for hard stringers",
        "nozzle_count": 6,
        "rop_range_ft_hr": (20, 100),
        "wob_range_klbs": (15, 40),
        "rpm_range": (60, 180),
        "typical_footage_ft": 2000,
    },
    "dolomite": {
        "primary_bit": "PDC with premium cutters",
        "iadc_code": "M424",
        "cutter_size_mm": 13,
        "blade_count": 7,
        "backup_bit": "Diamond impregnated for very hard zones",
        "nozzle_count": 6,
        "rop_range_ft_hr": (15, 80),
        "wob_range_klbs": (15, 45),
        "rpm_range": (60, 160),
        "typical_footage_ft": 1500,
    },
    "salt": {
        "primary_bit": "PDC with salt-specific design (no gauge cutters)",
        "iadc_code": "M222",
        "cutter_size_mm": 19,
        "blade_count": 4,
        "backup_bit": "Roller cone (milled tooth)",
        "nozzle_count": 5,
        "rop_range_ft_hr": (100, 400),
        "wob_range_klbs": (5, 20),
        "rpm_range": (80, 200),
        "typical_footage_ft": 5000,
    },
    "anhydrite": {
        "primary_bit": "PDC premium or diamond impregnated",
        "iadc_code": "M434",
        "cutter_size_mm": 13,
        "blade_count": 7,
        "backup_bit": "TCI roller cone",
        "nozzle_count": 6,
        "rop_range_ft_hr": (10, 50),
        "wob_range_klbs": (20, 50),
        "rpm_range": (60, 140),
        "typical_footage_ft": 1000,
    },
    "granite": {
        "primary_bit": "Diamond impregnated",
        "iadc_code": "M844",
        "cutter_size_mm": 8,
        "blade_count": 10,
        "backup_bit": "Hybrid (PDC + roller cone)",
        "nozzle_count": 7,
        "rop_range_ft_hr": (5, 30),
        "wob_range_klbs": (25, 55),
        "rpm_range": (60, 120),
        "typical_footage_ft": 500,
    },
}


async def handle_optimize_rop(
    params: dict[str, Any],
    db: Optional[AsyncSession] = None,
    well_id: Optional[uuid.UUID] = None,
) -> dict[str, Any]:
    """Optimize rate of penetration for given formation conditions.

    Recommends drill bit type, WOB, RPM, hydraulics parameters,
    and provides a drilling performance prediction.
    """
    formation_type = params["formation_type"]
    depth = params["depth_ft"]
    hole_size = params["hole_size_inches"]
    mud_weight = params.get("mud_weight_ppg", 10.0)
    current_rop = params.get("current_rop_ft_hr")
    ucs = params.get("compressive_strength_psi")

    bit_rec = BIT_RECOMMENDATIONS.get(formation_type, BIT_RECOMMENDATIONS["sandstone"])

    # Estimate UCS if not provided
    if ucs is None:
        ucs = _estimate_ucs(formation_type, depth)

    # Compute optimal drilling parameters
    optimal_params = _compute_optimal_parameters(
        formation_type=formation_type,
        ucs=ucs,
        depth=depth,
        hole_size=hole_size,
        mud_weight=mud_weight,
        bit_rec=bit_rec,
    )

    # Predict ROP using modified Bourgoyne-Young model (simplified)
    predicted_rop = _predict_rop(
        ucs=ucs,
        wob=optimal_params["recommended_wob_klbs"],
        rpm=optimal_params["recommended_rpm"],
        hole_size=hole_size,
        mud_weight=mud_weight,
        depth=depth,
    )

    # If current ROP provided, calculate improvement potential
    improvement = None
    if current_rop and current_rop > 0:
        improvement = {
            "current_rop_ft_hr": current_rop,
            "predicted_rop_ft_hr": predicted_rop,
            "improvement_percent": round((predicted_rop - current_rop) / current_rop * 100, 1),
            "time_savings_per_1000ft_hrs": round(1000 / current_rop - 1000 / predicted_rop, 1) if predicted_rop > 0 else 0,
        }

    return {
        "formation": {
            "type": formation_type,
            "depth_ft": depth,
            "estimated_ucs_psi": ucs,
            "drillability": _drillability_rating(ucs),
        },
        "bit_recommendation": {
            "primary": bit_rec["primary_bit"],
            "iadc_code": bit_rec["iadc_code"],
            "cutter_size_mm": bit_rec["cutter_size_mm"],
            "blade_count": bit_rec["blade_count"],
            "backup": bit_rec["backup_bit"],
            "nozzle_count": bit_rec["nozzle_count"],
            "expected_footage_ft": bit_rec["typical_footage_ft"],
        },
        "drilling_parameters": optimal_params,
        "predicted_rop_ft_hr": round(predicted_rop, 1),
        "improvement_analysis": improvement,
        "optimization_tips": _generate_optimization_tips(formation_type, ucs, mud_weight),
    }


def _estimate_ucs(formation_type: str, depth: float) -> float:
    """Estimate unconfined compressive strength based on formation and depth."""
    base_ucs: dict[str, float] = {
        "sandstone": 5000,
        "shale": 3000,
        "limestone": 10000,
        "dolomite": 15000,
        "salt": 1500,
        "anhydrite": 12000,
        "granite": 25000,
    }
    base = base_ucs.get(formation_type, 5000)

    # UCS increases with depth due to compaction/cementation
    depth_factor = 1.0 + depth / 20000.0
    return round(base * depth_factor, 0)


def _compute_optimal_parameters(
    formation_type: str,
    ucs: float,
    depth: float,
    hole_size: float,
    mud_weight: float,
    bit_rec: dict[str, Any],
) -> dict[str, Any]:
    """Compute optimal drilling parameters for the given conditions."""
    wob_min, wob_max = bit_rec["wob_range_klbs"]
    rpm_min, rpm_max = bit_rec["rpm_range"]

    # Scale WOB with hole size (larger holes need more WOB)
    wob_scale = hole_size / 12.25  # Normalize to 12.25" reference
    optimal_wob = ((wob_min + wob_max) / 2) * wob_scale

    # Adjust WOB for UCS
    if ucs > 15000:
        optimal_wob = min(optimal_wob * 1.3, wob_max * wob_scale)
    elif ucs < 3000:
        optimal_wob = max(optimal_wob * 0.7, wob_min * wob_scale)

    # Optimal RPM (higher for softer formations)
    if ucs < 5000:
        optimal_rpm = rpm_max * 0.85
    elif ucs > 15000:
        optimal_rpm = rpm_min * 1.2
    else:
        optimal_rpm = (rpm_min + rpm_max) / 2

    # Flow rate for adequate hole cleaning
    # Target annular velocity: 100-150 ft/min for vertical, 150-200 for deviated
    target_av = 120  # ft/min
    pipe_od = 5.0  # Typical drill pipe OD
    annular_area = (hole_size**2 - pipe_od**2) / 1029.4
    optimal_flow_rate = target_av * annular_area

    # Bit hydraulic horsepower per square inch (HSI)
    # Target 2-5 HSI for most formations
    bit_area = math.pi / 4 * hole_size**2
    target_hsi = 3.0 if ucs < 10000 else 5.0
    target_hhp = target_hsi * bit_area

    return {
        "recommended_wob_klbs": round(optimal_wob, 1),
        "wob_range_klbs": f"{wob_min}-{wob_max}",
        "recommended_rpm": round(optimal_rpm),
        "rpm_range": f"{rpm_min}-{rpm_max}",
        "recommended_flow_rate_gpm": round(optimal_flow_rate),
        "target_annular_velocity_ft_min": target_av,
        "target_hsi": target_hsi,
        "target_bit_hhp": round(target_hhp, 0),
        "depth_of_cut_inches": round(optimal_wob * 1000 / (ucs * hole_size) * 12, 3) if ucs > 0 else 0,
        "mechanical_specific_energy_psi": round(ucs * 2.5, 0),
    }


def _predict_rop(
    ucs: float,
    wob: float,
    rpm: float,
    hole_size: float,
    mud_weight: float,
    depth: float,
) -> float:
    """Predict ROP using simplified Bourgoyne-Young type model.

    Simplified: ROP = K * (WOB/d)^a * RPM^b / UCS^c * f(MW)
    """
    if ucs <= 0 or hole_size <= 0:
        return 50.0

    # Formation drillability coefficient
    k = 2000.0

    # WOB effect (exponent ~0.5-1.0)
    wob_lbs = wob * 1000
    wob_per_inch = wob_lbs / hole_size
    wob_term = (wob_per_inch / 1000) ** 0.7

    # RPM effect (exponent ~0.5-0.8)
    rpm_term = (rpm / 100) ** 0.6

    # UCS effect (inverse, exponent ~0.5-1.0)
    ucs_term = (5000 / ucs) ** 0.8

    # Mud weight effect (chip hold-down effect - overbalance reduces ROP)
    # Higher overbalance = lower ROP
    pore_pressure = 8.6  # Assume normal
    overbalance = max(mud_weight - pore_pressure, 0)
    mw_factor = math.exp(-0.05 * overbalance)

    # Depth effect (compaction decreases ROP)
    depth_factor = math.exp(-depth / 50000)

    rop = k * wob_term * rpm_term * ucs_term * mw_factor * depth_factor

    return max(min(rop, 500.0), 1.0)


def _drillability_rating(ucs: float) -> str:
    """Rate formation drillability based on UCS."""
    if ucs < 3000:
        return "Very Soft - easy drilling, watch for bit balling"
    elif ucs < 8000:
        return "Soft to Medium - good PDC performance"
    elif ucs < 15000:
        return "Medium to Hard - moderate ROP, consider hybrid bits"
    elif ucs < 25000:
        return "Hard - low ROP, premium cutters recommended"
    else:
        return "Very Hard - diamond impregnated bits required"


def _generate_optimization_tips(
    formation_type: str,
    ucs: float,
    mud_weight: float,
) -> list[str]:
    """Generate ROP optimization tips for the given conditions."""
    tips = []

    if formation_type in ("shale", "sandstone") and ucs < 5000:
        tips.append("Consider aggressive PDC with larger cutters for faster penetration in soft formation")
        tips.append("Monitor bit balling - maintain high flow rate and consider bit design with anti-balling features")

    if formation_type in ("limestone", "dolomite") and ucs > 12000:
        tips.append("Use depth-of-cut control features to prevent cutter damage in hard formation")
        tips.append("Consider switching to diamond impregnated bit if PDC cutter damage is excessive")

    if mud_weight > 12:
        tips.append("High mud weight is reducing ROP through chip hold-down effect - optimize overbalance")
        tips.append("Consider managed pressure drilling (MPD) to reduce bottom hole pressure differential")

    if formation_type == "salt":
        tips.append("Use under-gauge bit in salt to prevent tight hole from salt creep")
        tips.append("Maintain high annular velocity for effective salt cutting transport")

    tips.append("Monitor MSE (Mechanical Specific Energy) in real-time for founder point detection")
    tips.append("Track and benchmark ROP against offset well data for the same interval")
    tips.append("Conduct regular bit inspections to optimize bit run length and trip timing")

    return tips
