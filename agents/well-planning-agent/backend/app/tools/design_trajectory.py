"""Tool handler: design_trajectory - Design directional well path."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.trajectory_planner import TrajectoryPlanner


async def handle_design_trajectory(
    params: dict[str, Any],
    db: Optional[AsyncSession] = None,
    well_id: Optional[uuid.UUID] = None,
) -> dict[str, Any]:
    """Design a directional well trajectory with torque/drag analysis.

    Computes survey points using minimum curvature method and analyzes
    torque and drag along the wellbore.
    """
    planner = TrajectoryPlanner()

    well_type = params.get("well_type", "vertical")
    total_depth_md = params["total_depth_md_ft"]
    total_depth_tvd = params.get("total_depth_tvd_ft", total_depth_md)
    kickoff_depth = params.get("kickoff_depth_ft", 0)
    build_rate = params.get("build_rate", 2.0)
    target_inclination = params.get("target_inclination", 0.0)
    target_azimuth = params.get("target_azimuth", 0.0)
    drop_rate = params.get("drop_rate", 0.0)
    turn_rate = params.get("turn_rate", 0.0)

    survey_points = planner.compute_survey_points(
        total_depth_md=total_depth_md,
        total_depth_tvd=total_depth_tvd,
        kickoff_depth=kickoff_depth,
        build_rate=build_rate,
        target_inclination=target_inclination,
        target_azimuth=target_azimuth,
        drop_rate=drop_rate,
        turn_rate=turn_rate,
        well_type=well_type,
    )

    torque_drag = planner.compute_torque_drag(survey_points=survey_points)

    anti_collision = planner.check_anti_collision(
        survey_points=survey_points,
        offset_wells=[],
    )

    # Summary statistics
    max_inc = max((p["inclination_deg"] for p in survey_points), default=0)
    max_dls = max((p["dogleg_severity"] for p in survey_points), default=0)
    final_point = survey_points[-1] if survey_points else {}
    total_displacement = final_point.get("vertical_section_ft", 0)

    return {
        "well_type": well_type,
        "total_depth_md_ft": total_depth_md,
        "total_depth_tvd_ft": total_depth_tvd,
        "survey_point_count": len(survey_points),
        "survey_points": survey_points,
        "summary": {
            "max_inclination_deg": round(max_inc, 2),
            "max_dogleg_severity_deg_per_100ft": round(max_dls, 2),
            "total_horizontal_displacement_ft": round(total_displacement, 2),
            "final_tvd_ft": final_point.get("tvd_ft", 0),
            "final_northing_ft": final_point.get("northing_ft", 0),
            "final_easting_ft": final_point.get("easting_ft", 0),
        },
        "torque_drag": torque_drag,
        "anti_collision": anti_collision,
    }
