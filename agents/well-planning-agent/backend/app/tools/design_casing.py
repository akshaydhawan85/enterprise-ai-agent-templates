"""Tool handler: design_casing - Casing string design with safety factors."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.casing_designer import CasingDesigner, get_recommended_casing


async def handle_design_casing(
    params: dict[str, Any],
    db: Optional[AsyncSession] = None,
    well_id: Optional[uuid.UUID] = None,
) -> dict[str, Any]:
    """Design a casing string with burst/collapse/tension analysis.

    Performs full load analysis per API 5CT, computes safety factors,
    biaxial combined loading check, and cement volume estimate.
    """
    designer = CasingDesigner()

    casing_type = params["casing_type"]
    od_inches = params["od_inches"]
    weight_ppf = params["weight_ppf"]
    grade = params["grade"]
    setting_depth_tvd = params["setting_depth_tvd_ft"]
    mud_weight = params.get("mud_weight_ppg", 10.0)
    pore_pressure = params.get("pore_pressure_ppg", 8.6)
    frac_gradient = params.get("frac_gradient_ppg", 14.5)

    design_result = designer.design_casing_string(
        casing_type=casing_type,
        od_inches=od_inches,
        weight_ppf=weight_ppf,
        grade=grade,
        setting_depth_tvd=setting_depth_tvd,
        mud_weight=mud_weight,
        pore_pressure=pore_pressure,
        frac_gradient=frac_gradient,
    )

    # Get recommendation for comparison
    recommendation = get_recommended_casing(
        casing_type=casing_type,
        setting_depth_tvd=setting_depth_tvd,
        pore_pressure=pore_pressure,
        frac_gradient=frac_gradient,
    )

    # Overall pass/fail
    all_pass = design_result["burst_pass"] and design_result["collapse_pass"] and design_result["tension_pass"]
    biaxial_pass = design_result["biaxial_check"]["biaxial_pass"]

    return {
        "design": design_result,
        "overall_status": "PASS" if (all_pass and biaxial_pass) else "FAIL",
        "failures": [
            item for item in [
                "BURST" if not design_result["burst_pass"] else None,
                "COLLAPSE" if not design_result["collapse_pass"] else None,
                "TENSION" if not design_result["tension_pass"] else None,
                "BIAXIAL" if not biaxial_pass else None,
            ] if item
        ],
        "recommendation": recommendation,
        "notes": _generate_design_notes(design_result),
    }


def _generate_design_notes(design: dict[str, Any]) -> list[str]:
    """Generate engineering notes based on design results."""
    notes = []

    if not design["burst_pass"]:
        notes.append(
            f"Burst safety factor {design['burst_safety_factor']:.2f} is below minimum 1.10. "
            "Consider upgrading to a higher grade or heavier wall casing."
        )
    if not design["collapse_pass"]:
        notes.append(
            f"Collapse safety factor {design['collapse_safety_factor']:.2f} is below minimum 1.00. "
            "Consider heavier weight casing or higher grade."
        )
    if not design["tension_pass"]:
        notes.append(
            f"Tension safety factor {design['tension_safety_factor']:.2f} is below minimum 1.60. "
            "Consider higher grade casing or reduce overpull margin."
        )
    if not design["biaxial_check"]["biaxial_pass"]:
        notes.append(
            "Biaxial combined loading check failed. Collapse resistance is reduced due to tension. "
            "Consider higher grade or heavier casing."
        )

    if design["burst_safety_factor"] > 3.0:
        notes.append(
            f"Burst SF of {design['burst_safety_factor']:.2f} is significantly over-designed. "
            "A lower grade may be cost-effective."
        )

    if design["dt_ratio"] > 20:
        notes.append(
            f"D/t ratio of {design['dt_ratio']:.1f} indicates thin wall. "
            "Verify collapse resistance in elastic/transition region."
        )

    if not notes:
        notes.append("All design checks pass with adequate safety factors.")

    return notes
