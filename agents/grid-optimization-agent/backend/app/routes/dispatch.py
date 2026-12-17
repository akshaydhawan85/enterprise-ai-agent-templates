"""Economic dispatch and unit commitment routes."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, get_current_user, require_dispatcher
from ..database import get_session
from ..models import DispatchPlan, DispatchStatus, Generator, GeneratorStatus
from ..schemas import DispatchApproval, DispatchPlanOut, DispatchRequest
from ..services.audit_service import AuditService
from ..services.economic_dispatch import EconomicDispatcher, GeneratorUnit

router = APIRouter(prefix="/api/dispatch", tags=["dispatch"])


def _generator_to_unit(gen: Generator) -> GeneratorUnit:
    """Convert a DB Generator to a dispatch GeneratorUnit."""
    return GeneratorUnit(
        id=str(gen.id),
        name=gen.name,
        fuel_type=gen.fuel_type.value,
        capacity_mw=gen.capacity_mw,
        min_output_mw=gen.min_output_mw,
        ramp_rate_mw_per_min=gen.ramp_rate_mw_per_min,
        marginal_cost_per_mwh=gen.marginal_cost_per_mwh,
        startup_cost=gen.startup_cost,
        no_load_cost_per_hr=gen.no_load_cost_per_hr,
        min_run_time_hrs=gen.min_run_time_hrs,
        min_down_time_hrs=gen.min_down_time_hrs,
        vom_per_mwh=gen.vom_per_mwh,
        must_run=gen.must_run,
        is_online=gen.status == GeneratorStatus.ONLINE,
    )


@router.post("/optimize", response_model=DispatchPlanOut)
async def run_dispatch(
    body: DispatchRequest,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(require_dispatcher),
):
    """Run economic dispatch optimization and create a dispatch plan."""
    # Load online generators
    stmt = select(Generator).where(
        Generator.status.in_([GeneratorStatus.ONLINE, GeneratorStatus.STARTING])
    )
    result = await session.execute(stmt)
    generators = result.scalars().all()

    if not generators:
        raise HTTPException(status_code=400, detail="No online generators available")

    units = [_generator_to_unit(g) for g in generators]
    dispatcher = EconomicDispatcher(spinning_reserve_pct=body.reserve_margin_pct)

    solution = dispatcher.dispatch(
        units=units,
        total_load_mw=body.total_load_mw,
        period_start=body.period_start,
        period_end=body.period_end,
    )

    # Build schedule JSON
    schedule = {}
    for d in solution.dispatch:
        schedule[d.generator_id] = {
            "name": d.generator_name,
            "fuel_type": d.fuel_type,
            "status": d.status.value,
            "output_mw": d.output_mw,
            "cost": d.total_cost,
        }

    plan = DispatchPlan(
        name=f"Dispatch {body.period_start.strftime('%Y-%m-%d %H:%M')}",
        status=DispatchStatus.DRAFT,
        period_start=body.period_start,
        period_end=body.period_end,
        total_load_mw=solution.total_load_mw,
        total_generation_mw=solution.total_generation_mw,
        total_cost=solution.total_cost,
        reserve_margin_pct=solution.reserve_margin_pct,
        schedule=schedule,
        constraints_satisfied=solution.constraints_satisfied,
        notes="; ".join(solution.violations) if solution.violations else None,
        created_by=user.user_id,
    )
    session.add(plan)
    audit = AuditService(session)
    await audit.log("create", "dispatch_plan", str(plan.id), user.user_id, {
        "load_mw": body.total_load_mw, "cost": solution.total_cost,
    })
    await session.commit()
    await session.refresh(plan)
    return plan


@router.post("/plans/{plan_id}/approve", response_model=DispatchPlanOut)
async def approve_dispatch_plan(
    plan_id: uuid.UUID,
    body: DispatchApproval,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(require_dispatcher),
):
    """Approve or reject a dispatch plan."""
    plan = await session.get(DispatchPlan, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Dispatch plan not found")
    if plan.status != DispatchStatus.DRAFT:
        raise HTTPException(status_code=400, detail=f"Plan is in status {plan.status.value}, cannot approve")

    if body.approved:
        plan.status = DispatchStatus.APPROVED
        plan.approved_by = user.user_id
        plan.approved_at = datetime.utcnow()
    else:
        plan.status = DispatchStatus.SUPERSEDED

    if body.notes:
        plan.notes = (plan.notes or "") + f"\n{body.notes}"

    audit = AuditService(session)
    await audit.log("approve" if body.approved else "reject", "dispatch_plan",
                     str(plan_id), user.user_id, {"approved": body.approved})
    await session.commit()
    await session.refresh(plan)
    return plan


@router.get("/plans", response_model=list[DispatchPlanOut])
async def list_dispatch_plans(
    status_filter: DispatchStatus | None = None,
    limit: int = 20,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """List dispatch plans."""
    stmt = select(DispatchPlan).order_by(DispatchPlan.created_at.desc()).limit(limit)
    if status_filter:
        stmt = stmt.where(DispatchPlan.status == status_filter)
    result = await session.execute(stmt)
    return result.scalars().all()


@router.get("/plans/{plan_id}", response_model=DispatchPlanOut)
async def get_dispatch_plan(
    plan_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Get a dispatch plan by ID."""
    plan = await session.get(DispatchPlan, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Dispatch plan not found")
    return plan
