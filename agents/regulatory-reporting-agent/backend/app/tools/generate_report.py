"""Tool: Generate a specific regulatory report."""

from __future__ import annotations

from typing import Any

from ..services.report_generator import ReportGenerator

_generator = ReportGenerator()


async def handle_generate_report(
    report_type: str,
    institution_data: dict[str, Any],
    include_narrative: bool = False,
) -> dict[str, Any]:
    """Generate a regulatory report from institution data.

    Args:
        report_type: FFIEC_031, FFIEC_041, FFIEC_051, FR_Y9C, or FR_2052A.
        institution_data: Raw financial data for the reporting period.
        include_narrative: Whether to flag for AI narrative generation.

    Returns:
        Generated report with schedules, derived fields, and quality score.
    """
    result = _generator.generate_report(report_type, institution_data, include_narrative)
    return {
        "status": "success",
        "report": result,
    }


def register(registry: Any) -> None:
    """Register this tool with the registry."""
    registry.register(
        name="generate_report",
        description=(
            "Generate a regulatory report (Call Report FFIEC 031/041/051, FR Y-9C, FR 2052a). "
            "Accepts institution financial data and produces schedules, derived fields, "
            "capital ratios, and a data quality score."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "report_type": {
                    "type": "string",
                    "description": "Report type: FFIEC_031, FFIEC_041, FFIEC_051, FR_Y9C, FR_2052A",
                    "enum": ["FFIEC_031", "FFIEC_041", "FFIEC_051", "FR_Y9C", "FR_2052A"],
                },
                "institution_data": {
                    "type": "object",
                    "description": "Raw financial data including balance sheet, income statement, and capital fields.",
                },
                "include_narrative": {
                    "type": "boolean",
                    "description": "Whether to generate AI narrative commentary.",
                    "default": False,
                },
            },
            "required": ["report_type", "institution_data"],
        },
        handler=handle_generate_report,
    )
