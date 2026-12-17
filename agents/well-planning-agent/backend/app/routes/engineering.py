"""Casing, mud, and BHA design routes."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_db
from app.models import CasingDesign, MudProgram, User, Well
from app.schemas import (
    CasingDesignCreate,
    CasingDesignResponse,
    MudProgramCreate,
    MudProgramResponse,
)
from app.services.audit_service import AuditService
from app.services.casing_designer import CasingDesigner
from app.services.mud_engineer import MudEngineer

router = APIRouter(prefix="/wells/{well_id}/engineering", tags=["Engineering"])


# ---------------------------------------------------------------------------
# Casing Design
# ---------------------------------------------------------------------------


@router.post("/casing", response_model=CasingDesignResponse, status_code=status.HTTP_201_CREATED)
async def create_casing_design(
    well_id: uuid.UUID,
    payload: CasingDesignCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CasingDesignResponse:
    """Design a casing string with burst/collapse/tension analysis."""
    result = await db.execute(select(Well).where(Well.id == well_id))
    well = result.scalar_one_or_none()
    if well is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Well not found")

    designer = CasingDesigner()
    design_result = designer.design_casing_string(
        casing_type=payload.casing_type.value,
        od_inches=payload.outer_diameter_in,
        weight_ppf=payload.weight_lb_per_ft,
        grade=payload.grade,
        setting_depth_tvd=payload.setting_depth_tvd_ft,
        mud_weight=10.0,
        pore_pressure=9.0,
        frac_gradient=14.5,
    )

    prev_result = await db.execute(
        select(CasingDesign).where(
            CasingDesign.well_id == well_id,
            CasingDesign.casing_type == payload.casing_type,
            CasingDesign.is_active.is_(True),
        )
    )
    prev_designs = prev_result.scalars().all()
    max_version = 0
    for prev in prev_designs:
        prev.is_active = False
        max_version = max(max_version, prev.version)

    casing = CasingDesign(
        well_id=well_id,
        version=max_version + 1,
        casing_type=payload.casing_type,
        outer_diameter_in=payload.outer_diameter_in,
        weight_lb_per_ft=payload.weight_lb_per_ft,
        grade=payload.grade,
        connection_type=payload.connection_type,
        setting_depth_md_ft=payload.setting_depth_md_ft,
        setting_depth_tvd_ft=payload.setting_depth_tvd_ft,
        top_depth_md_ft=payload.top_depth_md_ft,
        burst_rating_psi=design_result["burst_rating_psi"],
        collapse_rating_psi=design_result["collapse_rating_psi"],
        tensile_rating_lbs=design_result["tensile_rating_lbs"],
        burst_safety_factor=design_result["burst_safety_factor"],
        collapse_safety_factor=design_result["collapse_safety_factor"],
        tension_safety_factor=design_result["tension_safety_factor"],
        cement_top_md_ft=payload.cement_top_md_ft,
        cement_slurry_density_ppg=payload.cement_slurry_density_ppg,
        cement_volume_bbl=design_result.get("cement_volume_bbl"),
        design_details=design_result,
    )
    db.add(casing)
    await db.flush()
    await db.refresh(casing)

    await AuditService.log(
        db, current_user.id, "casing_design", casing.id, "created",
        {"well_id": str(well_id), "type": payload.casing_type.value, "grade": payload.grade},
    )
    return CasingDesignResponse.model_validate(casing)


@router.get("/casing", response_model=list[CasingDesignResponse])
async def list_casing_designs(
    well_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    active_only: bool = True,
) -> list[CasingDesignResponse]:
    """List casing designs for a well."""
    query = select(CasingDesign).where(CasingDesign.well_id == well_id)
    if active_only:
        query = query.where(CasingDesign.is_active.is_(True))
    query = query.order_by(CasingDesign.setting_depth_md_ft)
    result = await db.execute(query)
    casings = result.scalars().all()
    return [CasingDesignResponse.model_validate(c) for c in casings]


# ---------------------------------------------------------------------------
# Mud Program
# ---------------------------------------------------------------------------


@router.post("/mud", response_model=MudProgramResponse, status_code=status.HTTP_201_CREATED)
async def create_mud_program(
    well_id: uuid.UUID,
    payload: MudProgramCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MudProgramResponse:
    """Design a mud program for a hole section."""
    result = await db.execute(select(Well).where(Well.id == well_id))
    well = result.scalar_one_or_none()
    if well is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Well not found")

    mud_eng = MudEngineer()
    mud_result = mud_eng.design_mud_program(
        mud_type=payload.mud_type.value,
        mud_weight_ppg=payload.mud_weight_ppg,
        depth_from=payload.depth_from_ft,
        depth_to=payload.depth_to_ft,
        pore_pressure=payload.pore_pressure_ppg or 8.6,
        frac_gradient=payload.frac_gradient_ppg or 14.5,
    )

    prev_result = await db.execute(
        select(MudProgram).where(
            MudProgram.well_id == well_id,
            MudProgram.hole_section == payload.hole_section,
            MudProgram.is_active.is_(True),
        )
    )
    prev_programs = prev_result.scalars().all()
    max_version = 0
    for prev in prev_programs:
        prev.is_active = False
        max_version = max(max_version, prev.version)

    mud = MudProgram(
        well_id=well_id,
        version=max_version + 1,
        hole_section=payload.hole_section,
        depth_from_ft=payload.depth_from_ft,
        depth_to_ft=payload.depth_to_ft,
        mud_type=payload.mud_type,
        mud_weight_ppg=payload.mud_weight_ppg,
        funnel_viscosity_sec=payload.funnel_viscosity_sec,
        plastic_viscosity_cp=payload.plastic_viscosity_cp,
        yield_point_lb_per_100sqft=payload.yield_point_lb_per_100sqft,
        gel_strength_10s=mud_result["gel_strength_10s"],
        gel_strength_10m=mud_result["gel_strength_10m"],
        filtrate_loss_ml=mud_result["filtrate_loss_ml"],
        ph=payload.ph,
        chlorides_ppm=mud_result["chlorides_ppm"],
        ecd_ppg=mud_result["ecd_ppg"],
        pore_pressure_ppg=payload.pore_pressure_ppg,
        frac_gradient_ppg=payload.frac_gradient_ppg,
        additives=mud_result["additives"],
        properties=mud_result["properties"],
    )
    db.add(mud)
    await db.flush()
    await db.refresh(mud)

    await AuditService.log(
        db, current_user.id, "mud_program", mud.id, "created",
        {"well_id": str(well_id), "section": payload.hole_section, "type": payload.mud_type.value},
    )
    return MudProgramResponse.model_validate(mud)


@router.get("/mud", response_model=list[MudProgramResponse])
async def list_mud_programs(
    well_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    active_only: bool = True,
) -> list[MudProgramResponse]:
    """List mud programs for a well."""
    query = select(MudProgram).where(MudProgram.well_id == well_id)
    if active_only:
        query = query.where(MudProgram.is_active.is_(True))
    query = query.order_by(MudProgram.depth_from_ft)
    result = await db.execute(query)
    muds = result.scalars().all()
    return [MudProgramResponse.model_validate(m) for m in muds]
