"""Filing submission and tracking routes."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status

from ..auth import CurrentUser, get_current_user, require_compliance
from ..schemas import FilingCreate, FilingOut, FilingUpdate
from ..services.filing_manager import FilingManager

router = APIRouter(prefix="/api/filings", tags=["filings"])

_filing_manager = FilingManager()


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_filing(
    request: FilingCreate,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Create a new filing."""
    filing = _filing_manager.create_filing(
        report_id=str(request.report_id),
        institution_id=str(request.institution_id),
        filing_type=request.filing_type,
    )
    return {"status": "success", "filing": filing}


@router.get("/{filing_id}")
async def get_filing(
    filing_id: str,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Get filing details."""
    filing = _filing_manager.get_filing(filing_id)
    if filing is None:
        raise HTTPException(status_code=404, detail="Filing not found")
    return {"status": "success", "filing": filing}


@router.put("/{filing_id}/status")
async def update_filing_status(
    filing_id: str,
    update: FilingUpdate,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Update filing status."""
    try:
        filing = _filing_manager.transition_status(
            filing_id, update.status.value, reason=update.amendment_reason
        )
        return {"status": "success", "filing": filing}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{filing_id}/xbrl")
async def generate_xbrl(
    filing_id: str,
    entity_id: str,
    period_end: str,
    report_data: dict[str, Any],
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Generate and attach XBRL instance to a filing."""
    xbrl = _filing_manager.generate_xbrl_instance(entity_id, period_end, report_data)
    filing = _filing_manager.attach_xbrl(filing_id, xbrl)
    validation = _filing_manager.validate_xbrl_instance(xbrl)
    return {"status": "success", "filing": filing, "xbrl_validation": validation}


@router.post("/{filing_id}/submit")
async def submit_filing(
    filing_id: str,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Submit a filing to the regulator."""
    try:
        filing = _filing_manager.submit_filing(filing_id)
        return {"status": "success", "filing": filing}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{filing_id}/amend")
async def amend_filing(
    filing_id: str,
    reason: str,
    updated_data: Optional[dict[str, Any]] = None,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Create an amendment for an accepted filing."""
    try:
        amendment = _filing_manager.create_amendment(filing_id, reason, updated_data)
        return {"status": "success", "amendment": amendment}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/")
async def list_filings(
    institution_id: Optional[str] = None,
    filing_status: Optional[str] = None,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """List filings with optional filters."""
    filings = _filing_manager.list_filings(institution_id=institution_id, status=filing_status)
    return {"status": "success", "filings": filings, "count": len(filings)}
