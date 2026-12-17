"""Fee calculation and payment tracking endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_staff
from ..database import get_db
from ..models import (
    AuditAction,
    FeeCalculation,
    FeeStatus,
    PermitApplication,
    User,
)
from ..schemas import FeeBreakdownResponse, FeeEstimateRequest, FeeEstimateResponse
from ..services.audit_service import AuditService
from ..services.fee_calculator import FeeCalculator

router = APIRouter(prefix="/fees", tags=["fees"])


@router.post("/estimate", response_model=FeeEstimateResponse)
async def estimate_fees(
    data: FeeEstimateRequest,
    user: User = Depends(get_current_user),
):
    """Estimate permit fees without creating a record."""
    calc = FeeCalculator()
    result = calc.calculate(
        permit_type=data.permit_type,
        project_valuation=data.project_valuation,
        building_subtype=data.building_subtype,
        building_area_sqft=data.building_area_sqft,
        is_government=data.is_government,
        is_affordable_housing=data.is_affordable_housing,
        is_solar=data.is_solar,
    )

    return FeeEstimateResponse(
        building_permit_fee=result.building_permit_fee,
        plan_check_fee=result.plan_check_fee,
        electrical_fee=result.electrical_fee,
        plumbing_fee=result.plumbing_fee,
        mechanical_fee=result.mechanical_fee,
        grading_fee=result.grading_fee,
        technology_surcharge=result.technology_surcharge,
        other_fees=result.other_fees,
        total_fees=result.total_fees,
        is_waived=result.is_waived,
        waiver_reason=result.waiver_reason,
        details=result.details,
    )


@router.post("/{application_id}/calculate", response_model=FeeBreakdownResponse)
async def calculate_and_save_fees(
    application_id: uuid.UUID,
    user: User = Depends(require_staff),
    db: AsyncSession = Depends(get_db),
):
    """Calculate and save fees for an application."""
    result = await db.execute(
        select(PermitApplication).where(PermitApplication.id == application_id)
    )
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    calc = FeeCalculator()
    breakdown = calc.calculate(
        permit_type=app.permit_type,
        project_valuation=app.project_valuation,
        building_subtype=app.building_subtype,
    )

    fee = FeeCalculation(
        application_id=application_id,
        status=FeeStatus.ESTIMATED,
        building_permit_fee=breakdown.building_permit_fee,
        plan_check_fee=breakdown.plan_check_fee,
        electrical_fee=breakdown.electrical_fee,
        plumbing_fee=breakdown.plumbing_fee,
        mechanical_fee=breakdown.mechanical_fee,
        grading_fee=breakdown.grading_fee,
        technology_surcharge=breakdown.technology_surcharge,
        total_fees=breakdown.total_fees,
        is_waived=breakdown.is_waived,
        waiver_reason=breakdown.waiver_reason,
        fee_details=breakdown.details,
    )
    db.add(fee)
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        AuditAction.FEE_CALCULATION, "fee", str(fee.id),
        user_id=user.id, user_email=user.email,
        details={"total_fees": breakdown.total_fees, "is_waived": breakdown.is_waived},
    )

    return fee


@router.get("/{application_id}", response_model=list[FeeBreakdownResponse])
async def get_fees(
    application_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get fee records for an application."""
    result = await db.execute(
        select(FeeCalculation).where(FeeCalculation.application_id == application_id)
    )
    return list(result.scalars().all())


@router.post("/{fee_id}/pay", response_model=FeeBreakdownResponse)
async def record_payment(
    fee_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Record payment for a fee."""
    result = await db.execute(select(FeeCalculation).where(FeeCalculation.id == fee_id))
    fee = result.scalar_one_or_none()
    if not fee:
        raise HTTPException(status_code=404, detail="Fee record not found")

    fee.status = FeeStatus.PAID
    fee.paid_amount = fee.total_fees
    fee.paid_at = datetime.now(timezone.utc)

    audit = AuditService(db)
    await audit.log(
        AuditAction.PAYMENT, "fee", str(fee.id),
        user_id=user.id, user_email=user.email,
        details={"paid_amount": fee.paid_amount},
    )

    return fee
