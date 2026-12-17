"""Tool: Compare current vs prior period for trend analysis."""

from __future__ import annotations

from typing import Any, Optional

from ..services.report_generator import ReportGenerator

_generator = ReportGenerator()


async def handle_compare_periods(
    current_data: dict[str, Any],
    prior_data: dict[str, Any],
    fields: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Compare current vs prior period data for variance analysis.

    Args:
        current_data: Current period report data.
        prior_data: Prior period report data.
        fields: Specific fields to compare. Defaults to key financial metrics.

    Returns:
        Variance analysis with absolute and percentage changes,
        and flags for items requiring explanation.
    """
    variances = _generator.compare_periods(current_data, prior_data, fields)

    material = [v for v in variances if v["requires_explanation"]]
    return {
        "status": "success",
        "comparison": {
            "variances": variances,
            "total_fields_compared": len(variances),
            "material_variances": len(material),
            "material_items": material,
            "threshold_pct": 10.0,
        },
    }


def register(registry: Any) -> None:
    """Register this tool with the registry."""
    registry.register(
        name="compare_periods",
        description=(
            "Compare current period vs prior period regulatory data for trend analysis. "
            "Calculates absolute and percentage changes for key financial metrics and "
            "flags material variances (>10% change) that require management explanation."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "current_data": {
                    "type": "object",
                    "description": "Current period report data.",
                },
                "prior_data": {
                    "type": "object",
                    "description": "Prior period report data.",
                },
                "fields": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Specific fields to compare. Defaults to standard financial metrics.",
                },
            },
            "required": ["current_data", "prior_data"],
        },
        handler=handle_compare_periods,
    )
