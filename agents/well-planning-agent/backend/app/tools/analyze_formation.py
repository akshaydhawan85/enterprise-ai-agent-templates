"""Tool handler: analyze_formation - Pore pressure and fracture gradient analysis."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.formation_analyzer import FormationAnalyzer


async def handle_analyze_formation(
    params: dict[str, Any],
    db: Optional[AsyncSession] = None,
    well_id: Optional[uuid.UUID] = None,
) -> dict[str, Any]:
    """Analyze formation properties and generate mud weight window data.

    Predicts pore pressure using Eaton's method, estimates fracture gradient,
    computes overburden gradient, and optionally performs geomechanical analysis.
    """
    analyzer = FormationAnalyzer()

    total_depth = params["total_depth_ft"]
    interval = params.get("interval_ft", 500.0)
    has_overpressure = params.get("has_overpressure", False)
    overpressure_start = params.get("overpressure_start_ft", total_depth * 0.6)
    planned_mw = params.get("planned_mud_weight_ppg")
    include_geomechanics = params.get("include_geomechanics", False)

    # Generate synthetic formation data (in production, this comes from log data)
    formation_data = FormationAnalyzer.generate_default_formation_data(
        total_depth_ft=total_depth,
        interval_ft=interval,
        has_overpressure=has_overpressure,
        overpressure_start_ft=overpressure_start,
    )

    # Pore pressure prediction
    pp_results = analyzer.analyze_pore_pressure(
        depth_intervals=formation_data,
        method="eaton_sonic",
    )

    # Fracture gradient estimation
    fg_results = analyzer.estimate_fracture_gradient(
        pore_pressure_data=pp_results,
        method="eaton",
    )

    # Combine data for mud weight window
    combined_data = []
    for pp, fg in zip(pp_results, fg_results):
        combined_data.append({
            "depth_ft": pp["depth_ft"],
            "pore_pressure_ppg": pp["pore_pressure_ppg"],
            "fracture_gradient_ppg": fg["fracture_gradient_ppg"],
            "overburden_gradient_ppg": pp["overburden_gradient_ppg"],
            "is_abnormal": pp["is_abnormal"],
        })

    # Generate mud weight window plot data
    window_data = analyzer.generate_mud_weight_window(
        formation_data=combined_data,
        planned_mud_weight=planned_mw,
    )

    result: dict[str, Any] = {
        "formation_data": combined_data,
        "mud_weight_window": window_data,
        "pore_pressure_analysis": {
            "method": "Eaton's Sonic Method",
            "total_points": len(pp_results),
            "abnormal_pressure_detected": any(p["is_abnormal"] for p in pp_results),
            "max_pore_pressure_ppg": max((p["pore_pressure_ppg"] for p in pp_results), default=8.6),
            "min_pore_pressure_ppg": min((p["pore_pressure_ppg"] for p in pp_results), default=8.6),
        },
        "fracture_gradient_analysis": {
            "method": "Eaton's Method",
            "min_frac_gradient_ppg": min((f["fracture_gradient_ppg"] for f in fg_results), default=14.5),
            "max_frac_gradient_ppg": max((f["fracture_gradient_ppg"] for f in fg_results), default=14.5),
        },
    }

    # Optional geomechanical analysis at key depths
    if include_geomechanics:
        geomech_depths = [
            total_depth * 0.25,
            total_depth * 0.5,
            total_depth * 0.75,
            total_depth,
        ]
        geomech_results = []
        for depth in geomech_depths:
            # Find closest formation data point
            closest_pp = min(pp_results, key=lambda x: abs(x["depth_ft"] - depth))
            closest_fg = min(fg_results, key=lambda x: abs(x["depth_ft"] - depth))

            geomech = analyzer.compute_geomechanical_model(
                depth_ft=depth,
                pore_pressure_ppg=closest_pp["pore_pressure_ppg"],
                overburden_ppg=closest_pp["overburden_gradient_ppg"],
            )
            geomech_results.append(geomech)

        result["geomechanical_analysis"] = geomech_results

    return result
