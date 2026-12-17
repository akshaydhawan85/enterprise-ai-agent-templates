"""Report management and generation routes."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from ..auth import CurrentUser, get_current_user, require_minimum_role
from ..models import UserRole
from ..schemas import (
    AgentRequest,
    AgentResponse,
    CapitalInput,
    CapitalRatiosOut,
    LiquidityInput,
    LiquidityOutput,
    ReportCreate,
    ReportGenerateRequest,
    ReportOut,
    ReportUpdate,
    StressTestRequest,
    StressTestResponse,
)
from ..services.capital_calculator import CapitalCalculator, CapitalComponents
from ..services.liquidity_analyzer import LCRComponents, LiquidityAnalyzer, NSFRComponents
from ..services.report_generator import ReportGenerator
from ..tools.run_stress_test import handle_run_stress_test

router = APIRouter(prefix="/api/reports", tags=["reports"])

_report_generator = ReportGenerator()
_capital_calculator = CapitalCalculator()
_liquidity_analyzer = LiquidityAnalyzer()


@router.post("/generate", response_model=dict)
async def generate_report(
    request: ReportGenerateRequest,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Generate a regulatory report."""
    data = request.data_sources or {}
    result = _report_generator.generate_report(
        report_type=request.report_type.value,
        data=data,
        include_narrative=request.include_narrative,
    )
    return {"status": "success", "report": result}


@router.post("/capital-ratios")
async def calculate_capital_ratios(
    input_data: CapitalInput,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Calculate Basel III/IV capital ratios."""
    result = _capital_calculator.calculate_from_dict(input_data.model_dump())
    return {"status": "success", "capital_ratios": result.to_dict()}


@router.post("/liquidity-metrics")
async def calculate_liquidity(
    input_data: LiquidityInput,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Calculate LCR and NSFR liquidity ratios."""
    result = _liquidity_analyzer.calculate_from_dict(input_data.model_dump())
    return {"status": "success", "liquidity_metrics": result}


@router.post("/stress-test")
async def run_stress_test(
    request: StressTestRequest,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Run a stress test scenario."""
    result = await handle_run_stress_test(
        capital_data=request.custom_parameters or {},
        scenario=request.scenario.value,
        projection_quarters=request.projection_quarters,
    )
    return result


@router.post("/compare-periods")
async def compare_periods(
    current_data: dict[str, Any],
    prior_data: dict[str, Any],
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Compare current vs prior period."""
    variances = _report_generator.compare_periods(current_data, prior_data)
    material = [v for v in variances if v["requires_explanation"]]
    return {
        "variances": variances,
        "material_variances": len(material),
        "total_fields_compared": len(variances),
    }
