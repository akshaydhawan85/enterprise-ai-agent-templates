"""MCP tool handler implementations.

Thin wrappers that delegate to the backend service layer.
These are standalone implementations for the MCP server that
mirror the backend tool implementations.
"""

from __future__ import annotations

import sys
import os
from typing import Any, Optional

# Add backend to path so we can import services
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.report_generator import ReportGenerator
from app.services.data_validator import DataValidator
from app.services.capital_calculator import CapitalCalculator
from app.services.liquidity_analyzer import LiquidityAnalyzer
from app.services.calendar_engine import CalendarEngine
from app.services.filing_manager import FilingManager

_report_generator = ReportGenerator()
_data_validator = DataValidator()
_capital_calculator = CapitalCalculator()
_liquidity_analyzer = LiquidityAnalyzer()
_calendar_engine = CalendarEngine()
_filing_manager = FilingManager()


async def handle_generate_report(
    report_type: str,
    institution_data: dict[str, Any],
    include_narrative: bool = False,
) -> dict[str, Any]:
    """Generate a regulatory report."""
    result = _report_generator.generate_report(report_type, institution_data, include_narrative)
    return {"status": "success", "report": result}


async def handle_validate_data(
    report_data: dict[str, Any],
    categories: Optional[list[str]] = None,
    prior_period_data: Optional[dict[str, Any]] = None,
    cross_report_data: Optional[dict[str, Any]] = None,
    xbrl_data: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Run validation rules on report data."""
    report = _data_validator.run_all(
        data=report_data,
        prior_data=prior_period_data,
        cross_report_data=cross_report_data,
        xbrl_data=xbrl_data,
        categories=categories,
    )
    return {"status": "success", "validation": report.to_dict()}


async def handle_calculate_capital(capital_data: dict[str, Any]) -> dict[str, Any]:
    """Calculate Basel III/IV capital ratios."""
    result = _capital_calculator.calculate_from_dict(capital_data)
    return {"status": "success", "capital_ratios": result.to_dict()}


async def handle_calculate_liquidity(liquidity_data: dict[str, Any]) -> dict[str, Any]:
    """Calculate LCR and NSFR."""
    result = _liquidity_analyzer.calculate_from_dict(liquidity_data)
    return {"status": "success", "liquidity_metrics": result}


async def handle_check_filing_status(
    days_ahead: int = 90,
    report_types: Optional[list[str]] = None,
    include_overdue: bool = True,
) -> dict[str, Any]:
    """Check filing deadlines and status."""
    upcoming = _calendar_engine.get_upcoming_deadlines(days_ahead=days_ahead, report_types=report_types)
    result: dict[str, Any] = {
        "status": "success",
        "upcoming_deadlines": _calendar_engine.deadlines_to_dict(upcoming),
        "total_upcoming": len(upcoming),
    }
    if include_overdue:
        overdue = _calendar_engine.get_overdue_deadlines(report_types=report_types)
        result["overdue_deadlines"] = _calendar_engine.deadlines_to_dict(overdue)
        result["total_overdue"] = len(overdue)
    return result


async def handle_compare_periods(
    current_data: dict[str, Any],
    prior_data: dict[str, Any],
    fields: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Compare current vs prior period."""
    variances = _report_generator.compare_periods(current_data, prior_data, fields)
    material = [v for v in variances if v["requires_explanation"]]
    return {
        "status": "success",
        "comparison": {
            "variances": variances,
            "total_fields_compared": len(variances),
            "material_variances": len(material),
        },
    }


async def handle_generate_narrative(
    report_data: dict[str, Any],
    report_type: str = "FFIEC_031",
    prior_period_data: Optional[dict[str, Any]] = None,
    focus_areas: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Generate management narrative."""
    from app.tools.generate_narrative import handle_generate_narrative as _impl
    return await _impl(report_data, report_type, prior_period_data, focus_areas)


async def handle_run_stress_test(
    capital_data: dict[str, Any],
    scenario: str = "severely_adverse",
    projection_quarters: int = 9,
    custom_parameters: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Run stress test scenario."""
    from app.tools.run_stress_test import handle_run_stress_test as _impl
    return await _impl(capital_data, scenario, projection_quarters, custom_parameters)
