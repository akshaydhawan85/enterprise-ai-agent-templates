"""Markdown management API routes."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_permission
from app.database import get_session
from app.models import Markdown, MarkdownStatus, Product, AuditAction, User
from app.schemas import (
    MarkdownOut,
    MarkdownScheduleRequest,
    MarkdownScheduleResult,
)
from app.services.audit_service import record_audit
from app.services.markdown_engine import schedule_product_markdown

router = APIRouter(prefix="/markdown", tags=["markdown"])


@router.get("/active", response_model=list[MarkdownOut])
async def list_active_markdowns(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_permission("markdown:read")),
):
    """List all active markdown schedules."""
    result = await session.execute(
        select(Markdown)
        .where(Markdown.status == MarkdownStatus.ACTIVE)
        .order_by(Markdown.start_date.desc())
    )
    return result.scalars().all()


@router.get("/product/{product_id}", response_model=list[MarkdownOut])
async def get_product_markdowns(
    product_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_permission("markdown:read")),
):
    """Get all markdowns for a specific product."""
    result = await session.execute(
        select(Markdown)
        .where(Markdown.product_id == product_id)
        .order_by(Markdown.markdown_number)
    )
    return result.scalars().all()


@router.post("/schedule", response_model=MarkdownScheduleResult)
async def generate_markdown_schedule(
    body: MarkdownScheduleRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_permission("markdown:write")),
):
    """Generate an optimized markdown schedule for a product."""
    result = await schedule_product_markdown(
        product_id=str(body.product_id),
        current_inventory_units=body.current_inventory_units,
        original_price=body.original_price,
        season_exit_date=body.season_exit_date.isoformat(),
        target_sell_through_pct=body.target_sell_through_pct,
        max_markdown_pct=body.max_markdown_pct,
    )

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    await record_audit(
        session=session,
        user_id=user.id,
        action=AuditAction.AGENT_RECOMMENDATION,
        entity_type="markdown",
        entity_id=str(body.product_id),
        details={
            "inventory_units": body.current_inventory_units,
            "original_price": body.original_price,
            "season_exit_date": body.season_exit_date.isoformat(),
        },
    )

    return MarkdownScheduleResult(
        product_id=body.product_id,
        sku=result.get("sku", ""),
        schedule=result.get("schedule", []),
        projected_sell_through_pct=result.get("projected_sell_through_pct", 0),
        projected_revenue=result.get("projected_revenue", 0),
        total_markdown_cost=result.get("total_markdown_cost", 0),
        weeks_of_supply=result.get("weeks_of_supply", 0),
        gmroi=result.get("gmroi", 0),
        aging_analysis=result.get("aging_analysis", {}),
        rationale=result.get("rationale", ""),
    )


@router.post("/schedule/{product_id}/apply")
async def apply_markdown_schedule(
    product_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_permission("markdown:approve")),
):
    """Apply a generated markdown schedule — creates markdown records."""
    # First generate the schedule
    prod_result = await session.execute(
        select(Product).where(Product.id == product_id)
    )
    product = prod_result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    result = await schedule_product_markdown(
        product_id=str(product_id),
        current_inventory_units=100,  # Would come from inventory system
        original_price=product.retail_price,
        season_exit_date="2027-03-31",
        target_sell_through_pct=80.0,
    )

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    # Create markdown records from schedule
    schedule = result.get("schedule", [])
    markdown_phases = {}
    for entry in schedule:
        phase = entry.get("phase", "Regular price")
        md_pct = entry.get("markdown_pct", 0)
        if md_pct > 0 and phase not in markdown_phases:
            markdown_phases[phase] = entry

    created = []
    md_number = 1
    for phase, entry in markdown_phases.items():
        markdown = Markdown(
            product_id=product_id,
            original_price=product.retail_price,
            current_price=entry["price"],
            markdown_pct=entry["markdown_pct"],
            markdown_number=md_number,
            start_date=date.today(),
            season_exit_date=date.fromisoformat("2027-03-31"),
            current_inventory_units=entry.get("remaining_inventory", 0),
            sell_through_pct=entry.get("sell_through_pct", 0),
            target_sell_through_pct=80.0,
            weeks_of_supply=result.get("weeks_of_supply", 0),
            status=MarkdownStatus.PLANNED,
            schedule_json={"phase": phase, "week": entry.get("week")},
            created_by=user.id,
        )
        session.add(markdown)
        created.append({"phase": phase, "price": entry["price"], "markdown_pct": entry["markdown_pct"]})
        md_number += 1

    await session.flush()

    await record_audit(
        session=session,
        user_id=user.id,
        action=AuditAction.CREATE,
        entity_type="markdown",
        entity_id=str(product_id),
        details={"phases_created": len(created), "phases": created},
    )

    return {
        "status": "created",
        "product_id": str(product_id),
        "phases_created": len(created),
        "phases": created,
    }


@router.patch("/{markdown_id}/status")
async def update_markdown_status(
    markdown_id: uuid.UUID,
    new_status: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_permission("markdown:write")),
):
    """Update the status of a markdown (planned -> active -> completed/cancelled)."""
    result = await session.execute(
        select(Markdown).where(Markdown.id == markdown_id)
    )
    markdown = result.scalar_one_or_none()
    if not markdown:
        raise HTTPException(status_code=404, detail="Markdown not found")

    valid_transitions = {
        "planned": ["active", "cancelled"],
        "active": ["completed", "cancelled"],
    }
    current = markdown.status.value
    if new_status not in valid_transitions.get(current, []):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot transition from '{current}' to '{new_status}'",
        )

    markdown.status = MarkdownStatus(new_status)

    await record_audit(
        session=session,
        user_id=user.id,
        action=AuditAction.UPDATE,
        entity_type="markdown",
        entity_id=str(markdown_id),
        details={"old_status": current, "new_status": new_status},
    )

    return {"status": new_status, "markdown_id": str(markdown_id)}
