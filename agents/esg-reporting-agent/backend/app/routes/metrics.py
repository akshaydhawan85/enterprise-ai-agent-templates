"""ESG metric management and data collection routes."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, get_current_user, require_analyst_plus
from ..database import get_session
from ..models import AuditAction, DataPoint, ESGCategory, ESGMetric, EmissionScope
from ..schemas import DataPointCreate, DataPointResponse, MetricCreate, MetricResponse
from ..services.audit_service import AuditService
from ..services.carbon_calculator import CarbonCalculator

router = APIRouter(prefix="/metrics", tags=["metrics"])
audit = AuditService()


@router.post("", response_model=MetricResponse, status_code=status.HTTP_201_CREATED)
async def create_metric(
    body: MetricCreate,
    user: CurrentUser = Depends(require_analyst_plus),
    session: AsyncSession = Depends(get_session),
):
    """Create a new ESG metric definition."""
    metric = ESGMetric(
        id=uuid.uuid4(),
        organization_id=user.org_id,
        name=body.name,
        description=body.description,
        category=body.category,
        subcategory=body.subcategory,
        unit=body.unit,
        emission_scope=body.emission_scope,
        framework_references=body.framework_references,
        is_quantitative=body.is_quantitative,
    )
    session.add(metric)
    await session.flush()
    await audit.log_action(
        session, AuditAction.CREATE, "metric", metric.id,
        user.user_id, {"name": body.name},
    )
    return metric


@router.get("", response_model=list[MetricResponse])
async def list_metrics(
    category: Optional[ESGCategory] = None,
    scope: Optional[EmissionScope] = None,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List ESG metrics with optional filtering."""
    query = select(ESGMetric).where(ESGMetric.organization_id == user.org_id)
    if category:
        query = query.where(ESGMetric.category == category)
    if scope:
        query = query.where(ESGMetric.emission_scope == scope)
    result = await session.execute(query)
    return list(result.scalars().all())


@router.get("/{metric_id}", response_model=MetricResponse)
async def get_metric(
    metric_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get a single ESG metric by ID."""
    metric = await session.get(ESGMetric, metric_id)
    if not metric or metric.organization_id != user.org_id:
        raise HTTPException(status_code=404, detail="Metric not found")
    return metric


@router.delete("/{metric_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_metric(
    metric_id: uuid.UUID,
    user: CurrentUser = Depends(require_analyst_plus),
    session: AsyncSession = Depends(get_session),
):
    """Delete an ESG metric."""
    metric = await session.get(ESGMetric, metric_id)
    if not metric or metric.organization_id != user.org_id:
        raise HTTPException(status_code=404, detail="Metric not found")
    await session.delete(metric)
    await audit.log_action(
        session, AuditAction.DELETE, "metric", metric_id, user.user_id,
    )


@router.post("/data-points", response_model=DataPointResponse, status_code=status.HTTP_201_CREATED)
async def create_data_point(
    body: DataPointCreate,
    user: CurrentUser = Depends(require_analyst_plus),
    session: AsyncSession = Depends(get_session),
):
    """Record a new data point for a metric."""
    metric = await session.get(ESGMetric, body.metric_id)
    if not metric or metric.organization_id != user.org_id:
        raise HTTPException(status_code=404, detail="Metric not found")

    dp = DataPoint(
        id=uuid.uuid4(),
        organization_id=user.org_id,
        metric_id=body.metric_id,
        value=body.value,
        unit=body.unit,
        reporting_year=body.reporting_year,
        reporting_period=body.reporting_period,
        source=body.source,
        verified=body.verified,
        verifier=body.verifier,
        notes=body.notes,
        metadata_=body.metadata_,
    )
    session.add(dp)
    await session.flush()
    await audit.log_action(
        session, AuditAction.CREATE, "data_point", dp.id,
        user.user_id, {"metric_id": str(body.metric_id), "value": body.value},
    )
    return dp


@router.get("/data-points/by-year", response_model=list[DataPointResponse])
async def list_data_points_by_year(
    reporting_year: int = Query(...),
    category: Optional[ESGCategory] = None,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List data points for a reporting year."""
    query = (
        select(DataPoint)
        .where(DataPoint.organization_id == user.org_id)
        .where(DataPoint.reporting_year == reporting_year)
    )
    result = await session.execute(query)
    return list(result.scalars().all())


@router.post("/calculate-emissions")
async def calculate_emissions(
    scope: str = Query(..., regex="^scope_[123]$"),
    activities: list[dict[str, Any]] = [],
    user: CurrentUser = Depends(get_current_user),
):
    """Calculate GHG emissions for given activities."""
    calculator = CarbonCalculator()
    if scope == "scope_1":
        result = calculator.calculate_scope_1(activities)
    elif scope == "scope_2":
        result = calculator.calculate_scope_2(activities)
    elif scope == "scope_3":
        result = calculator.calculate_scope_3(activities)
    else:
        raise HTTPException(status_code=400, detail="Invalid scope")

    return {
        "scope": result.scope,
        "total_co2e_tonnes": result.total_co2e_tonnes,
        "methodology": result.methodology,
        "breakdown": [
            {"source": b.source, "co2e_tonnes": b.co2e_tonnes, "details": b.details}
            for b in result.breakdown
        ],
    }
