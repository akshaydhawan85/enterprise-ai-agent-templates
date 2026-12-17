"""MCP tool handler implementations.

These are thin wrappers that delegate to the backend service classes.
They are designed to run independently of the FastAPI app so the MCP
server can operate as a standalone process.
"""

from __future__ import annotations

import sys
import os
from typing import Any

# Add backend to path so we can reuse service classes
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.trajectory_planner import TrajectoryPlanner
from app.services.casing_designer import CasingDesigner, get_recommended_casing
from app.services.mud_engineer import MudEngineer
from app.services.cost_estimator import CostEstimator
from app.services.risk_assessor import RiskAssessor
from app.services.formation_analyzer import FormationAnalyzer


async def handle_design_trajectory(params: dict[str, Any]) -> dict[str, Any]:
    """Design a directional well trajectory."""
    planner = TrajectoryPlanner()

    survey_points = planner.compute_survey_points(
        total_depth_md=params["total_depth_md_ft"],
        total_depth_tvd=params.get("total_depth_tvd_ft", params["total_depth_md_ft"]),
        kickoff_depth=params.get("kickoff_depth_ft", 0),
        build_rate=params.get("build_rate", 2.0),
        target_inclination=params.get("target_inclination", 0.0),
        target_azimuth=params.get("target_azimuth", 0.0),
        well_type=params.get("well_type", "vertical"),
    )

    torque_drag = planner.compute_torque_drag(survey_points=survey_points)

    max_inc = max((p["inclination_deg"] for p in survey_points), default=0)
    max_dls = max((p["dogleg_severity"] for p in survey_points), default=0)
    final_pt = survey_points[-1] if survey_points else {}

    return {
        "survey_point_count": len(survey_points),
        "survey_points": survey_points[:20],  # Limit for MCP response size
        "summary": {
            "max_inclination_deg": round(max_inc, 2),
            "max_dls_deg_per_100ft": round(max_dls, 2),
            "total_displacement_ft": round(final_pt.get("vertical_section_ft", 0), 2),
            "final_tvd_ft": final_pt.get("tvd_ft", 0),
        },
        "torque_drag": {
            "hookload_trip_out_lbs": torque_drag["hookload_trip_out_lbs"],
            "hookload_trip_in_lbs": torque_drag["hookload_trip_in_lbs"],
            "surface_torque_ft_lbs": torque_drag["surface_torque_ft_lbs"],
        },
    }


async def handle_design_casing(params: dict[str, Any]) -> dict[str, Any]:
    """Design a casing string with burst/collapse/tension analysis."""
    designer = CasingDesigner()

    result = designer.design_casing_string(
        casing_type=params["casing_type"],
        od_inches=params["od_inches"],
        weight_ppf=params["weight_ppf"],
        grade=params["grade"],
        setting_depth_tvd=params["setting_depth_tvd_ft"],
        mud_weight=params.get("mud_weight_ppg", 10.0),
        pore_pressure=params.get("pore_pressure_ppg", 8.6),
        frac_gradient=params.get("frac_gradient_ppg", 14.5),
    )

    all_pass = result["burst_pass"] and result["collapse_pass"] and result["tension_pass"]
    return {
        "overall_status": "PASS" if all_pass else "FAIL",
        "design": result,
        "recommendation": get_recommended_casing(
            params["casing_type"], params["setting_depth_tvd_ft"],
        ),
    }


async def handle_select_mud(params: dict[str, Any]) -> dict[str, Any]:
    """Select and design a drilling fluid system."""
    engineer = MudEngineer()

    return engineer.design_mud_program(
        mud_type=params["mud_type"],
        mud_weight_ppg=params["mud_weight_ppg"],
        depth_from=params["depth_from_ft"],
        depth_to=params["depth_to_ft"],
        pore_pressure=params.get("pore_pressure_ppg", 8.6),
        frac_gradient=params.get("frac_gradient_ppg", 14.5),
    )


async def handle_estimate_cost(params: dict[str, Any]) -> dict[str, Any]:
    """Generate an AFE cost estimate."""
    estimator = CostEstimator()

    return estimator.generate_afe(
        total_depth_ft=params["total_depth_ft"],
        drilling_days=params["drilling_days"],
        rig_day_rate=params["rig_day_rate_usd"],
        contingency_percent=params.get("contingency_percent", 15.0),
    )


async def handle_assess_risk(params: dict[str, Any]) -> dict[str, Any]:
    """Assess drilling risks and generate risk register."""
    assessor = RiskAssessor()

    register = assessor.generate_risk_register(
        well_depth=params["well_depth_ft"],
        well_type=params.get("well_type", "vertical"),
        has_h2s=params.get("has_h2s", False),
        is_offshore=params.get("is_offshore", False),
        has_depleted_zones=params.get("has_depleted_zones", False),
        has_reactive_shales=params.get("has_reactive_shales", False),
        has_abnormal_pressure=params.get("has_abnormal_pressure", False),
    )

    extreme = [r for r in register if r["risk_level"] == "Extreme"]
    high = [r for r in register if r["risk_level"] == "High"]

    return {
        "total_risks": len(register),
        "extreme_count": len(extreme),
        "high_count": len(high),
        "top_risks": [
            {"category": r["category"], "score": r["risk_score"], "level": r["risk_level"]}
            for r in register[:5]
        ],
        "risk_register": register,
    }


async def handle_analyze_formation(params: dict[str, Any]) -> dict[str, Any]:
    """Analyze formation: pore pressure, frac gradient, mud weight window."""
    analyzer = FormationAnalyzer()

    formation_data = FormationAnalyzer.generate_default_formation_data(
        total_depth_ft=params["total_depth_ft"],
        interval_ft=params.get("interval_ft", 500.0),
        has_overpressure=params.get("has_overpressure", False),
    )

    pp = analyzer.analyze_pore_pressure(depth_intervals=formation_data)
    fg = analyzer.estimate_fracture_gradient(pore_pressure_data=pp)

    combined = []
    for p, f in zip(pp, fg):
        combined.append({
            "depth_ft": p["depth_ft"],
            "pore_pressure_ppg": p["pore_pressure_ppg"],
            "fracture_gradient_ppg": f["fracture_gradient_ppg"],
            "overburden_gradient_ppg": p["overburden_gradient_ppg"],
        })

    window = analyzer.generate_mud_weight_window(
        formation_data=combined,
        planned_mud_weight=params.get("planned_mud_weight_ppg"),
    )

    return {
        "formation_data": combined,
        "mud_weight_window_analysis": window["analysis"],
    }


async def handle_optimize_rop(params: dict[str, Any]) -> dict[str, Any]:
    """Optimize rate of penetration."""
    # Reuse tool handler from backend
    from app.tools.optimize_rop import handle_optimize_rop as _handler
    return await _handler(params)


async def handle_check_regulations(params: dict[str, Any]) -> dict[str, Any]:
    """Check regulatory compliance."""
    from app.tools.check_regulations import handle_check_regulations as _handler
    return await _handler(params)
