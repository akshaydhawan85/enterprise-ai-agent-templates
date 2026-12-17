"""Tool: Run validation rules on report data."""

from __future__ import annotations

from typing import Any, Optional

from ..services.data_validator import DataValidator

_validator = DataValidator()


async def handle_validate_data(
    report_data: dict[str, Any],
    categories: Optional[list[str]] = None,
    prior_period_data: Optional[dict[str, Any]] = None,
    cross_report_data: Optional[dict[str, Any]] = None,
    xbrl_data: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Run validation rules on report data.

    Args:
        report_data: Current period report data to validate.
        categories: Optional filter for validation categories.
        prior_period_data: Prior period data for trend analysis.
        cross_report_data: Another report for inter-report checks.
        xbrl_data: XBRL instance data for taxonomy validation.

    Returns:
        Validation results with quality score.
    """
    report = _validator.run_all(
        data=report_data,
        prior_data=prior_period_data,
        cross_report_data=cross_report_data,
        xbrl_data=xbrl_data,
        categories=categories,
    )
    return {
        "status": "success",
        "validation": report.to_dict(),
    }


def register(registry: Any) -> None:
    """Register this tool with the registry."""
    registry.register(
        name="validate_data",
        description=(
            "Run data quality validation rules on regulatory report data. "
            "Supports intra-report, inter-report, trend analysis, reasonableness, "
            "XBRL taxonomy, and calculation validations. Returns pass/fail results "
            "and an overall quality score."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "report_data": {
                    "type": "object",
                    "description": "Current period report data to validate.",
                },
                "categories": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional category filter: intra_report, inter_report, trend_analysis, reasonableness, xbrl, calculation.",
                },
                "prior_period_data": {
                    "type": "object",
                    "description": "Prior period data for trend analysis.",
                },
                "cross_report_data": {
                    "type": "object",
                    "description": "Another report's data for inter-report validation.",
                },
                "xbrl_data": {
                    "type": "object",
                    "description": "XBRL instance data for taxonomy checks.",
                },
            },
            "required": ["report_data"],
        },
        handler=handle_validate_data,
    )
