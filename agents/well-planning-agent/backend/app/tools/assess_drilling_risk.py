"""Tool handler: assess_drilling_risk - Drilling hazard assessment."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.risk_assessor import RiskAssessor


async def handle_assess_drilling_risk(
    params: dict[str, Any],
    db: Optional[AsyncSession] = None,
    well_id: Optional[uuid.UUID] = None,
) -> dict[str, Any]:
    """Assess drilling risks and generate a risk register.

    Evaluates all drilling hazard categories, generates risk scores,
    provides mitigations, and produces a risk matrix.
    """
    assessor = RiskAssessor()

    well_depth = params["well_depth_ft"]
    well_type = params.get("well_type", "vertical")
    has_h2s = params.get("has_h2s", False)
    is_offshore = params.get("is_offshore", False)
    has_depleted_zones = params.get("has_depleted_zones", False)
    has_reactive_shales = params.get("has_reactive_shales", False)
    has_abnormal_pressure = params.get("has_abnormal_pressure", False)
    specific_category = params.get("specific_category")

    if specific_category:
        # Assess a single risk category in detail
        risk_data = assessor.analyze_risk(
            category=specific_category,
            probability=3,
            consequence=3,
        )
        return {
            "assessment_type": "single_category",
            "risk": risk_data,
            "matrix": assessor.build_risk_matrix(),
        }

    # Generate full risk register
    register = assessor.generate_risk_register(
        well_depth=well_depth,
        well_type=well_type,
        has_h2s=has_h2s,
        is_offshore=is_offshore,
        has_depleted_zones=has_depleted_zones,
        has_reactive_shales=has_reactive_shales,
        has_abnormal_pressure=has_abnormal_pressure,
    )

    # Summary statistics
    extreme_risks = [r for r in register if r["risk_level"] == "Extreme"]
    high_risks = [r for r in register if r["risk_level"] == "High"]
    medium_risks = [r for r in register if r["risk_level"] == "Medium"]
    low_risks = [r for r in register if r["risk_level"] == "Low"]

    top_risks = register[:3] if register else []

    return {
        "assessment_type": "full_register",
        "well_conditions": {
            "depth_ft": well_depth,
            "well_type": well_type,
            "has_h2s": has_h2s,
            "is_offshore": is_offshore,
            "has_depleted_zones": has_depleted_zones,
            "has_reactive_shales": has_reactive_shales,
            "has_abnormal_pressure": has_abnormal_pressure,
        },
        "summary": {
            "total_risks_assessed": len(register),
            "extreme_count": len(extreme_risks),
            "high_count": len(high_risks),
            "medium_count": len(medium_risks),
            "low_count": len(low_risks),
            "overall_risk_level": (
                "Extreme" if extreme_risks
                else "High" if high_risks
                else "Medium" if medium_risks
                else "Low"
            ),
        },
        "top_risks": [
            {
                "category": r["category"],
                "risk_score": r["risk_score"],
                "risk_level": r["risk_level"],
                "description": r["description"],
                "key_mitigation": r["mitigations"][0] if r["mitigations"] else "N/A",
            }
            for r in top_risks
        ],
        "risk_register": register,
        "risk_matrix": assessor.build_risk_matrix(),
    }
