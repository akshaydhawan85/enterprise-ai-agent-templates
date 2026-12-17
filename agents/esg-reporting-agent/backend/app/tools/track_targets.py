"""Tool: Track progress against ESG targets."""

from __future__ import annotations

from typing import Any

from ..services.target_tracker import TargetTracker

TRACK_TARGETS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "targets": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "target_name": {"type": "string"},
                    "base_year": {"type": "integer"},
                    "base_value": {"type": "number"},
                    "target_year": {"type": "integer"},
                    "target_value": {"type": "number"},
                    "current_value": {"type": "number"},
                    "current_year": {"type": "integer"},
                    "target_type": {"type": "string", "enum": ["absolute", "intensity"]},
                    "unit": {"type": "string"},
                    "sbti_aligned": {"type": "boolean"},
                    "pathway": {"type": "string"},
                },
                "required": ["target_name", "base_year", "base_value", "target_year", "target_value", "current_value"],
            },
            "description": "List of targets to analyze.",
        },
    },
    "required": ["targets"],
}


async def track_targets_handler(input_data: dict[str, Any]) -> dict[str, Any]:
    """Execute target tracking tool."""
    tracker = TargetTracker()
    targets = input_data["targets"]

    portfolio = tracker.analyze_portfolio(targets)

    target_results = []
    for tp in portfolio.targets:
        trajectory_data = [
            {"year": p.year, "required": p.required_value, "actual": p.actual_value, "on_track": p.on_track}
            for p in tp.trajectory
        ]

        target_results.append({
            "name": tp.target_name,
            "type": tp.target_type,
            "base_year": tp.base_year,
            "base_value": tp.base_value,
            "target_year": tp.target_year,
            "target_value": tp.target_value,
            "current_value": tp.current_value,
            "unit": tp.unit,
            "progress_pct": tp.progress_pct,
            "status": tp.status,
            "years_remaining": tp.years_remaining,
            "required_annual_reduction": tp.required_annual_reduction,
            "actual_annual_reduction": tp.actual_annual_reduction,
            "on_trajectory": tp.on_trajectory,
            "gap_to_trajectory": tp.gap_to_trajectory,
            "acceleration_needed": tp.acceleration_needed,
            "carbon_budget_remaining": tp.carbon_budget_remaining,
            "sbti_aligned": tp.sbti_aligned,
            "trajectory": trajectory_data,
        })

    return {
        "total_targets": portfolio.total_targets,
        "on_track": portfolio.on_track_count,
        "at_risk": portfolio.at_risk_count,
        "off_track": portfolio.off_track_count,
        "achieved": portfolio.achieved_count,
        "overall_progress_pct": portfolio.overall_progress_pct,
        "targets": target_results,
    }
