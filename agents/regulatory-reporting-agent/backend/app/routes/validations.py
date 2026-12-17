"""Data quality and validation routes."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends

from ..auth import CurrentUser, get_current_user
from ..schemas import ValidationRunRequest, ValidationRunResponse
from ..services.data_validator import DataValidator

router = APIRouter(prefix="/api/validations", tags=["validations"])

_validator = DataValidator()


@router.post("/run")
async def run_validation(
    report_data: dict[str, Any],
    categories: Optional[list[str]] = None,
    prior_data: Optional[dict[str, Any]] = None,
    cross_report_data: Optional[dict[str, Any]] = None,
    xbrl_data: Optional[dict[str, Any]] = None,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Run validation rules on report data."""
    report = _validator.run_all(
        data=report_data,
        prior_data=prior_data,
        cross_report_data=cross_report_data,
        xbrl_data=xbrl_data,
        categories=categories,
    )
    return {"status": "success", "validation": report.to_dict()}


@router.post("/balance-sheet")
async def validate_balance_sheet(
    data: dict[str, Any],
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Validate balance sheet totals."""
    findings = _validator.validate_balance_sheet_totals(data)
    findings.extend(_validator.validate_asset_components(data))
    return {
        "status": "success",
        "results": [f.to_dict() for f in findings],
        "all_passed": all(f.passed for f in findings),
    }


@router.post("/reasonableness")
async def validate_reasonableness(
    data: dict[str, Any],
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Run reasonableness checks on key ratios."""
    findings = _validator.validate_reasonableness(data)
    return {
        "status": "success",
        "results": [f.to_dict() for f in findings],
        "warnings": sum(1 for f in findings if not f.passed),
    }


@router.post("/trend")
async def validate_trend(
    current_data: dict[str, Any],
    prior_data: dict[str, Any],
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Run trend analysis between two periods."""
    findings = _validator.validate_trend(current_data, prior_data)
    return {
        "status": "success",
        "results": [f.to_dict() for f in findings],
        "material_changes": sum(1 for f in findings if not f.passed),
    }
