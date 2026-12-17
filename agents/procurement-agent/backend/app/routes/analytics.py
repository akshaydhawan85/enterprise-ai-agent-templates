"""Spend analytics and savings tracking routes."""
from __future__ import annotations

import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_role
from app.database import get_db
from app.models import SpendRecord, User, UserRole, Vendor
from app.schemas import (
    PriceBenchmarkRequest,
    PriceBenchmarkResponse,
    RiskAssessmentRequest,
    RiskAssessmentResponse,
    SpendAnalyticsRequest,
    SpendAnalyticsResponse,
    SpendRecordCreate,
    TCORequest,
    TCOResponse,
)
from app.services.audit_service import log_action
from app.services.spend_analyzer import (
    SpendItem,
    build_spend_cube,
    detect_maverick_spend,
    analyze_tail_spend,
    identify_savings_opportunities,
    calculate_spend_under_management,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.post("/spend", response_model=SpendAnalyticsResponse)
async def analyze_spend(
    body: SpendAnalyticsRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.BUYER, UserRole.CATEGORY_MANAGER, UserRole.CPO, UserRole.ADMIN)),
):
    """Run spend analytics on recorded transactions."""
    query = select(SpendRecord)
    if body.fiscal_year:
        query = query.where(SpendRecord.fiscal_year == body.fiscal_year)
    if body.category:
        query = query.where(SpendRecord.category == body.category)
    if body.business_unit:
        query = query.where(SpendRecord.business_unit == body.business_unit)
    if body.vendor_id:
        query = query.where(SpendRecord.vendor_id == body.vendor_id)

    result = await db.execute(query)
    records = list(result.scalars().all())

    if not records:
        return SpendAnalyticsResponse(
            total_spend=0, spend_by_category={}, spend_by_vendor={},
            spend_by_business_unit={}, maverick_spend=0, maverick_spend_pct=0,
            tail_spend=0, tail_spend_pct=0, spend_under_management=0,
            spend_under_management_pct=0, savings_opportunities=[],
        )

    # Convert to SpendItems, fetching vendor names
    vendor_ids = {r.vendor_id for r in records}
    vendor_result = await db.execute(select(Vendor).where(Vendor.id.in_(vendor_ids)))
    vendor_map = {v.id: v.name for v in vendor_result.scalars().all()}

    items = [
        SpendItem(
            vendor_id=r.vendor_id,
            vendor_name=vendor_map.get(r.vendor_id, r.vendor_id),
            amount=r.amount,
            category=r.category.value if r.category else "other",
            business_unit=r.business_unit or "",
            geography=r.geography or "",
            is_contracted=r.is_contracted,
            is_preferred_vendor=r.is_preferred_vendor,
            fiscal_year=r.fiscal_year or 0,
            fiscal_quarter=r.fiscal_quarter or 0,
        )
        for r in records
    ]

    cube = build_spend_cube(items)
    maverick = detect_maverick_spend(items, cube.total_spend)
    tail = analyze_tail_spend(items)
    savings = identify_savings_opportunities(items, cube, maverick, tail)
    mgmt = calculate_spend_under_management(items)

    await log_action(db, "analyze_spend", "analytics", None, current_user.id, {
        "record_count": len(records), "total_spend": cube.total_spend,
    })

    return SpendAnalyticsResponse(
        total_spend=cube.total_spend,
        spend_by_category=cube.by_category,
        spend_by_vendor=cube.by_vendor,
        spend_by_business_unit=cube.by_business_unit,
        maverick_spend=maverick.total_maverick,
        maverick_spend_pct=maverick.maverick_pct,
        tail_spend=tail.total_tail_spend,
        tail_spend_pct=tail.tail_spend_pct,
        spend_under_management=mgmt["managed_spend"],
        spend_under_management_pct=mgmt["managed_pct"],
        savings_opportunities=[
            {
                "type": o.opportunity_type,
                "description": o.description,
                "category": o.category,
                "estimated_savings": o.estimated_savings,
                "confidence": o.confidence,
            }
            for o in savings[:10]
        ],
    )


@router.post("/spend/record", status_code=201)
async def create_spend_record(
    body: SpendRecordCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.BUYER, UserRole.CATEGORY_MANAGER, UserRole.CPO, UserRole.ADMIN)),
):
    """Record a spend transaction."""
    is_maverick = not body.is_contracted and not body.is_preferred_vendor
    record = SpendRecord(
        vendor_id=body.vendor_id,
        po_id=body.po_id,
        invoice_number=body.invoice_number,
        amount=body.amount,
        currency=body.currency,
        category=body.category,
        subcategory=body.subcategory,
        unspsc_code=body.unspsc_code,
        business_unit=body.business_unit,
        cost_center=body.cost_center,
        geography=body.geography,
        is_contracted=body.is_contracted,
        is_preferred_vendor=body.is_preferred_vendor,
        is_maverick=is_maverick,
        transaction_date=body.transaction_date,
        fiscal_year=body.fiscal_year,
        fiscal_quarter=body.fiscal_quarter,
        budget_amount=body.budget_amount,
    )
    db.add(record)
    await db.flush()
    return {"id": record.id, "is_maverick": is_maverick}
