"""Directional well trajectory planning routes."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_db
from app.models import Trajectory, User, Well
from app.schemas import TrajectoryCreate, TrajectoryResponse
from app.services.audit_service import AuditService
from app.services.trajectory_planner import TrajectoryPlanner

router = APIRouter(prefix="/wells/{well_id}/trajectories", tags=["Trajectory"])


@router.post("", response_model=TrajectoryResponse, status_code=status.HTTP_201_CREATED)
async def create_trajectory(
    well_id: uuid.UUID,
    payload: TrajectoryCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TrajectoryResponse:
    """Design a new well trajectory with computed survey points and torque/drag analysis."""
    result = await db.execute(select(Well).where(Well.id == well_id))
    well = result.scalar_one_or_none()
    if well is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Well not found")

    # Deactivate previous active trajectories
    prev_result = await db.execute(
        select(Trajectory).where(Trajectory.well_id == well_id, Trajectory.is_active.is_(True))
    )
    prev_trajectories = prev_result.scalars().all()
    max_version = 0
    for prev in prev_trajectories:
        prev.is_active = False
        max_version = max(max_version, prev.version)

    planner = TrajectoryPlanner()
    survey_points = planner.compute_survey_points(
        total_depth_md=well.total_depth_md_ft,
        total_depth_tvd=well.total_depth_tvd_ft,
        kickoff_depth=payload.kickoff_depth_ft,
        build_rate=payload.build_rate_deg_per_100ft,
        target_inclination=payload.target_inclination_deg,
        target_azimuth=payload.target_azimuth_deg,
        drop_rate=payload.drop_rate_deg_per_100ft,
        turn_rate=payload.turn_rate_deg_per_100ft,
        well_type=well.well_type.value,
    )

    torque_drag = planner.compute_torque_drag(
        survey_points=survey_points,
        casing_od=9.625,
        drill_pipe_weight=19.5,
        mud_weight=10.0,
    )

    anti_collision = planner.check_anti_collision(
        survey_points=survey_points,
        offset_wells=[],
    )

    trajectory = Trajectory(
        well_id=well_id,
        version=max_version + 1,
        kickoff_depth_ft=payload.kickoff_depth_ft,
        build_rate_deg_per_100ft=payload.build_rate_deg_per_100ft,
        turn_rate_deg_per_100ft=payload.turn_rate_deg_per_100ft,
        drop_rate_deg_per_100ft=payload.drop_rate_deg_per_100ft,
        target_inclination_deg=payload.target_inclination_deg,
        target_azimuth_deg=payload.target_azimuth_deg,
        max_dogleg_severity=payload.max_dogleg_severity,
        survey_points=survey_points,
        torque_drag_results=torque_drag,
        anti_collision_results=anti_collision,
    )
    db.add(trajectory)
    await db.flush()
    await db.refresh(trajectory)

    await AuditService.log(
        db, current_user.id, "trajectory", trajectory.id, "created",
        {"well_id": str(well_id), "version": trajectory.version},
    )
    return TrajectoryResponse.model_validate(trajectory)


@router.get("", response_model=list[TrajectoryResponse])
async def list_trajectories(
    well_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[TrajectoryResponse]:
    """List all trajectory versions for a well."""
    result = await db.execute(
        select(Trajectory).where(Trajectory.well_id == well_id).order_by(Trajectory.version.desc())
    )
    trajectories = result.scalars().all()
    return [TrajectoryResponse.model_validate(t) for t in trajectories]


@router.get("/active", response_model=TrajectoryResponse)
async def get_active_trajectory(
    well_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TrajectoryResponse:
    """Get the active trajectory for a well."""
    result = await db.execute(
        select(Trajectory).where(Trajectory.well_id == well_id, Trajectory.is_active.is_(True))
    )
    trajectory = result.scalar_one_or_none()
    if trajectory is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active trajectory found")
    return TrajectoryResponse.model_validate(trajectory)


@router.get("/{trajectory_id}", response_model=TrajectoryResponse)
async def get_trajectory(
    well_id: uuid.UUID,
    trajectory_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TrajectoryResponse:
    """Get a specific trajectory version."""
    result = await db.execute(
        select(Trajectory).where(Trajectory.id == trajectory_id, Trajectory.well_id == well_id)
    )
    trajectory = result.scalar_one_or_none()
    if trajectory is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trajectory not found")
    return TrajectoryResponse.model_validate(trajectory)
