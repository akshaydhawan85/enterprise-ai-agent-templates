"""Permit application intake and management endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_staff, require_any
from ..database import get_db
from ..models import (
    AuditAction,
    PermitApplication,
    ApplicationStatus,
    User,
)
from ..schemas import (
    AgentRequest,
    AgentResponse,
    ApplicationCreate,
    ApplicationListResponse,
    ApplicationResponse,
    ApplicationUpdate,
)
from ..services.audit_service import AuditService
from ..services.intake_processor import IntakeProcessor
from ..services.agent import PermitAgent

router = APIRouter(prefix="/applications", tags=["applications"])


def _generate_app_number() -> str:
    """Generate a unique application number."""
    import random
    year = datetime.now().year
    seq = random.randint(1, 99999)
    return f"BP-{year}-{seq:05d}"


@router.post("", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
async def create_application(
    data: ApplicationCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new permit application."""
    processor = IntakeProcessor()

    # Run intake process
    intake = processor.process(
        permit_type=data.permit_type,
        building_subtype=data.building_subtype,
        project_description=data.project_description,
        project_valuation=data.project_valuation,
        submitted_documents=data.submitted_documents,
        number_of_stories=data.number_of_stories,
        building_area_sqft=data.building_area_sqft,
    )

    app = PermitApplication(
        application_number=_generate_app_number(),
        permit_type=data.permit_type,
        building_subtype=data.building_subtype,
        status=ApplicationStatus.SUBMITTED,
        is_otc=intake.categorization.is_otc,
        applicant_id=user.id,
        property_address=data.property_address,
        parcel_number=data.parcel_number,
        zoning_district=data.zoning_district,
        lot_area_sqft=data.lot_area_sqft,
        project_description=data.project_description,
        project_valuation=data.project_valuation,
        building_area_sqft=data.building_area_sqft,
        number_of_stories=data.number_of_stories,
        occupancy_group=data.occupancy_group,
        construction_type=data.construction_type,
        number_of_units=data.number_of_units,
        proposed_use=data.proposed_use,
        building_height_ft=data.building_height_ft,
        front_setback_ft=data.front_setback_ft,
        side_setback_ft=data.side_setback_ft,
        rear_setback_ft=data.rear_setback_ft,
        lot_coverage_pct=data.lot_coverage_pct,
        far=data.far,
        parking_spaces=data.parking_spaces,
        submitted_documents=data.submitted_documents or {},
        missing_documents=intake.completeness.missing_documents,
        completeness_score=intake.completeness.completeness_score,
        submitted_at=datetime.now(timezone.utc),
    )

    if not intake.completeness.is_complete:
        app.status = ApplicationStatus.INCOMPLETE

    db.add(app)
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        AuditAction.CREATE, "application", str(app.id),
        user_id=user.id, user_email=user.email,
        details={"permit_type": data.permit_type.value, "is_otc": app.is_otc},
    )

    return app


@router.get("", response_model=ApplicationListResponse)
async def list_applications(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[ApplicationStatus] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List permit applications with pagination and filtering."""
    query = select(PermitApplication)

    # Applicants only see their own
    if user.role.value == "applicant":
        query = query.where(PermitApplication.applicant_id == user.id)

    if status_filter:
        query = query.where(PermitApplication.status == status_filter)

    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    items_q = query.order_by(PermitApplication.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size)
    result = await db.execute(items_q)
    items = list(result.scalars().all())

    return ApplicationListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{application_id}", response_model=ApplicationResponse)
async def get_application(
    application_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a single permit application."""
    result = await db.execute(
        select(PermitApplication).where(PermitApplication.id == application_id)
    )
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    if user.role.value == "applicant" and app.applicant_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    return app


@router.patch("/{application_id}", response_model=ApplicationResponse)
async def update_application(
    application_id: uuid.UUID,
    data: ApplicationUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update a permit application."""
    result = await db.execute(
        select(PermitApplication).where(PermitApplication.id == application_id)
    )
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    update_data = data.model_dump(exclude_unset=True)
    old_status = app.status

    for field_name, value in update_data.items():
        setattr(app, field_name, value)

    # Track status changes
    audit = AuditService(db)
    if "status" in update_data and update_data["status"] != old_status:
        if update_data["status"] == ApplicationStatus.APPROVED:
            app.approved_at = datetime.now(timezone.utc)
        elif update_data["status"] == ApplicationStatus.ISSUED:
            app.issued_at = datetime.now(timezone.utc)

        await audit.log(
            AuditAction.STATUS_CHANGE, "application", str(app.id),
            user_id=user.id, user_email=user.email,
            details={"old_status": old_status.value, "new_status": update_data["status"].value},
        )
    else:
        await audit.log(
            AuditAction.UPDATE, "application", str(app.id),
            user_id=user.id, user_email=user.email,
            details={"fields_updated": list(update_data.keys())},
        )

    return app


@router.post("/{application_id}/analyze", response_model=AgentResponse)
async def analyze_application(
    application_id: uuid.UUID,
    user: User = Depends(require_staff),
    db: AsyncSession = Depends(get_db),
):
    """Run AI analysis on a permit application."""
    result = await db.execute(
        select(PermitApplication).where(PermitApplication.id == application_id)
    )
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    agent = PermitAgent()
    app_data = {
        "permit_type": app.permit_type.value,
        "building_subtype": app.building_subtype.value if app.building_subtype else None,
        "property_address": app.property_address,
        "zoning_district": app.zoning_district.value if app.zoning_district else None,
        "project_description": app.project_description,
        "project_valuation": app.project_valuation,
        "building_area_sqft": app.building_area_sqft,
        "number_of_stories": app.number_of_stories,
        "occupancy_group": app.occupancy_group.value if app.occupancy_group else None,
        "construction_type": app.construction_type.value if app.construction_type else None,
        "proposed_use": app.proposed_use,
        "building_height_ft": app.building_height_ft,
        "front_setback_ft": app.front_setback_ft,
        "side_setback_ft": app.side_setback_ft,
        "rear_setback_ft": app.rear_setback_ft,
        "lot_coverage_pct": app.lot_coverage_pct,
        "far": app.far,
        "parking_spaces": app.parking_spaces,
    }

    analysis = await agent.analyze_application(app_data)

    # Store analysis
    app.ai_analysis = analysis
    audit = AuditService(db)
    await audit.log(
        AuditAction.AI_ANALYSIS, "application", str(app.id),
        user_id=user.id, user_email=user.email,
    )

    return AgentResponse(
        response=analysis.get("response", ""),
        tool_calls=analysis.get("tool_calls", []),
        application_id=application_id,
        analysis=analysis,
    )
