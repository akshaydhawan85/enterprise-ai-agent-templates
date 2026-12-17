"""Tool handler: select_mud - Drilling fluid selection and design."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.mud_engineer import MudEngineer


async def handle_select_mud(
    params: dict[str, Any],
    db: Optional[AsyncSession] = None,
    well_id: Optional[uuid.UUID] = None,
) -> dict[str, Any]:
    """Select and design a drilling fluid system for a hole section.

    Recommends mud type, calculates ECD, analyzes mud weight window,
    computes hydraulics, and recommends additives.
    """
    engineer = MudEngineer()

    mud_type = params["mud_type"]
    mud_weight = params["mud_weight_ppg"]
    depth_from = params["depth_from_ft"]
    depth_to = params["depth_to_ft"]
    pore_pressure = params.get("pore_pressure_ppg", 8.6)
    frac_gradient = params.get("frac_gradient_ppg", 14.5)
    hole_size = params.get("hole_size_inches", 12.25)
    temperature = params.get("temperature_f", 200.0)

    result = engineer.design_mud_program(
        mud_type=mud_type,
        mud_weight_ppg=mud_weight,
        depth_from=depth_from,
        depth_to=depth_to,
        pore_pressure=pore_pressure,
        frac_gradient=frac_gradient,
        hole_size=hole_size,
        temperature_f=temperature,
    )

    # Add mud type comparison/recommendation
    recommendation = _recommend_mud_type(
        depth_to=depth_to,
        temperature=temperature,
        pore_pressure=pore_pressure,
        frac_gradient=frac_gradient,
        mud_weight=mud_weight,
    )

    return {
        "mud_program": result,
        "recommendation": recommendation,
    }


def _recommend_mud_type(
    depth_to: float,
    temperature: float,
    pore_pressure: float,
    frac_gradient: float,
    mud_weight: float,
) -> dict[str, Any]:
    """Generate mud type recommendation based on well conditions."""
    recommended = "wbm"
    reasons = []

    # Deep wells benefit from OBM/SBM
    if depth_to > 15000:
        recommended = "obm"
        reasons.append("Deep well (>15,000 ft) - OBM provides better stability and lubricity")

    # High temperature
    if temperature > 300:
        recommended = "obm"
        reasons.append("High temperature (>300F) - OBM has superior thermal stability")

    # Narrow mud weight window
    window = frac_gradient - pore_pressure
    if window < 1.0:
        if recommended == "wbm":
            recommended = "sbm"
        reasons.append(f"Narrow mud weight window ({window:.1f} ppg) - NAF provides better ECD management")

    # High mud weight
    if mud_weight > 14.0:
        if recommended == "wbm":
            recommended = "obm"
        reasons.append("High mud weight (>14 ppg) - OBM provides better rheology and sag control")

    # Environmental preference for shallow/simple wells
    if depth_to < 8000 and temperature < 250 and window > 2.0:
        recommended = "wbm"
        reasons = ["Shallow/simple well - WBM is cost-effective and environmentally preferred"]

    return {
        "recommended_type": recommended,
        "reasons": reasons,
        "comparison": {
            "wbm": {
                "estimated_cost_per_bbl": 30,
                "environmental_impact": "Low",
                "shale_inhibition": "Moderate (with KCl/glycol)",
                "temperature_limit_f": 300,
            },
            "obm": {
                "estimated_cost_per_bbl": 100,
                "environmental_impact": "High (disposal concerns)",
                "shale_inhibition": "Excellent",
                "temperature_limit_f": 450,
            },
            "sbm": {
                "estimated_cost_per_bbl": 200,
                "environmental_impact": "Moderate",
                "shale_inhibition": "Excellent",
                "temperature_limit_f": 400,
            },
        },
    }
