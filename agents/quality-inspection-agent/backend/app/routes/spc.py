"""SPC chart data and analysis API routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_engineer
from ..database import get_db
from ..models import SPCChartConfig, SPCDataPoint, User
from ..schemas import (
    CapabilityRequest, CapabilityResult,
    SPCAnalysisResult, SPCChartConfigCreate, SPCChartConfigOut,
    SPCDataPointCreate, SPCDataPointOut,
)
from ..services.spc_engine import (
    calculate_xbar_r, calculate_xbar_s, calculate_imr,
    calculate_p_chart, calculate_c_chart, calculate_u_chart,
)
from ..services.capability_analyzer import calculate_capability
from ..services.audit_service import log_action

router = APIRouter(prefix="/spc", tags=["SPC"])


@router.post("/charts", response_model=SPCChartConfigOut, status_code=status.HTTP_201_CREATED)
async def create_chart_config(
    data: SPCChartConfigCreate,
    user: Annotated[User, Depends(require_engineer)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    config = SPCChartConfig(
        name=data.name,
        chart_type=data.chart_type,
        part_number=data.part_number,
        characteristic=data.characteristic,
        usl=data.usl,
        lsl=data.lsl,
        target=data.target,
        subgroup_size=data.subgroup_size,
    )
    db.add(config)
    await db.flush()
    await log_action(db, "create", "spc_chart", config.id, user.id, {"name": data.name})
    return config


@router.get("/charts", response_model=list[SPCChartConfigOut])
async def list_chart_configs(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    part_number: str | None = None,
):
    query = select(SPCChartConfig).where(SPCChartConfig.is_active == True)
    if part_number:
        query = query.where(SPCChartConfig.part_number == part_number)
    result = await db.execute(query)
    return list(result.scalars().all())


@router.get("/charts/{chart_id}", response_model=SPCChartConfigOut)
async def get_chart_config(
    chart_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(SPCChartConfig).where(SPCChartConfig.id == chart_id))
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="Chart config not found")
    return config


@router.post("/charts/{chart_id}/data", response_model=SPCDataPointOut, status_code=status.HTTP_201_CREATED)
async def add_data_point(
    chart_id: str,
    data: SPCDataPointCreate,
    user: Annotated[User, Depends(require_engineer)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(SPCChartConfig).where(SPCChartConfig.id == chart_id))
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="Chart config not found")

    values = data.values
    dp = SPCDataPoint(
        chart_config_id=chart_id,
        subgroup_number=data.subgroup_number,
        values=values,
        subgroup_mean=sum(values) / len(values) if values else None,
        subgroup_range=(max(values) - min(values)) if len(values) > 1 else None,
        defective_count=data.defective_count,
        defect_count=data.defect_count,
        sample_size=data.sample_size or len(values),
    )
    db.add(dp)
    await db.flush()
    return dp


@router.get("/charts/{chart_id}/data", response_model=list[SPCDataPointOut])
async def list_data_points(
    chart_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(
        select(SPCDataPoint)
        .where(SPCDataPoint.chart_config_id == chart_id)
        .order_by(SPCDataPoint.subgroup_number)
    )
    return list(result.scalars().all())


@router.post("/charts/{chart_id}/analyze")
async def analyze_chart(
    chart_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Run SPC analysis on all data points for a chart."""
    result = await db.execute(select(SPCChartConfig).where(SPCChartConfig.id == chart_id))
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="Chart config not found")

    dp_result = await db.execute(
        select(SPCDataPoint)
        .where(SPCDataPoint.chart_config_id == chart_id)
        .order_by(SPCDataPoint.subgroup_number)
    )
    data_points = list(dp_result.scalars().all())

    if len(data_points) < 2:
        raise HTTPException(status_code=400, detail="At least 2 data points required for analysis")

    chart_type = config.chart_type.value
    subgroups = [dp.values for dp in data_points]

    if chart_type == "xbar_r":
        spc_result = calculate_xbar_r(subgroups)
    elif chart_type == "xbar_s":
        spc_result = calculate_xbar_s(subgroups)
    elif chart_type == "i_mr":
        flat_values = [v for sg in subgroups for v in sg]
        spc_result = calculate_imr(flat_values)
    elif chart_type == "p_chart":
        defective_counts = [dp.defective_count or 0 for dp in data_points]
        sample_sizes = [dp.sample_size or len(dp.values) for dp in data_points]
        spc_result = calculate_p_chart(defective_counts, sample_sizes)
    elif chart_type == "c_chart":
        defect_counts = [dp.defect_count or 0 for dp in data_points]
        spc_result = calculate_c_chart(defect_counts)
    elif chart_type == "u_chart":
        defect_counts = [dp.defect_count or 0 for dp in data_points]
        sample_sizes = [dp.sample_size or 1 for dp in data_points]
        spc_result = calculate_u_chart(defect_counts, sample_sizes)
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported chart type: {chart_type}")

    # Update config with computed control limits
    config.center_line = spc_result.primary_chart["center_line"]
    config.ucl = spc_result.primary_chart["ucl"]
    config.lcl = spc_result.primary_chart["lcl"]
    await db.flush()

    violations = [
        {"rule": v.rule_number, "name": v.rule_name, "description": v.description, "points": v.points}
        for v in spc_result.violations
    ]

    return {
        "chart_type": spc_result.chart_type,
        "primary_chart": spc_result.primary_chart,
        "secondary_chart": spc_result.secondary_chart,
        "is_in_control": spc_result.is_in_control,
        "violations": violations,
        "sigma_estimate": spc_result.sigma_estimate,
        "recommendations": spc_result.recommendations,
    }


@router.post("/capability", response_model=CapabilityResult)
async def calculate_capability_endpoint(
    data: CapabilityRequest,
    user: Annotated[User, Depends(get_current_user)],
):
    """Calculate process capability indices from measurement data."""
    result = calculate_capability(
        measurements=data.measurements,
        usl=data.usl,
        lsl=data.lsl,
        target=data.target,
        subgroup_size=data.subgroup_size,
    )
    return CapabilityResult(
        cp=result.cp,
        cpk=result.cpk,
        pp=result.pp,
        ppk=result.ppk,
        sigma_level=result.sigma_level,
        dpmo=result.dpmo,
        mean=result.mean,
        std_dev=result.std_dev_overall,
        within_std_dev=result.std_dev_within,
        overall_std_dev=result.std_dev_overall,
        is_normal=result.is_normal,
        normality_p_value=result.normality_p_value,
        benchmark=result.benchmark,
        sample_size=result.sample_size,
    )
