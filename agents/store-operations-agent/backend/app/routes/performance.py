"""Store performance analytics, tasks, and traffic routes."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser, get_current_user, require_roles, require_same_store_or_admin
from app.database import get_db
from app.models import PerformanceMetric, Role, Store, Task, TaskStatus, TrafficRecord
from app.schemas import (
    AgentRequest,
    AgentResponse,
    BenchmarkRequest,
    BenchmarkResponse,
    PerformanceMetricCreate,
    PerformanceMetricResponse,
    ScorecardRequest,
    ScorecardResponse,
    TaskCreate,
    TaskResponse,
    TaskUpdate,
    TrafficForecastRequest,
    TrafficForecastResponse,
    TrafficRecordCreate,
    TrafficRecordResponse,
)
from app.services.performance_scorer import PerformanceScorer
from app.services.task_manager import TaskManager
from app.services.traffic_analyzer import TrafficAnalyzer
from app.services.agent import StoreOperationsAgent

router = APIRouter(prefix="/api/performance", tags=["performance"])
task_router = APIRouter(prefix="/api/tasks", tags=["tasks"])
traffic_router = APIRouter(prefix="/api/traffic", tags=["traffic"])
agent_router = APIRouter(prefix="/api/agent", tags=["agent"])


# ---------------------------------------------------------------------------
# Performance metrics
# ---------------------------------------------------------------------------

@router.get("/{store_id}/metrics", response_model=List[PerformanceMetricResponse])
async def list_metrics(
    store_id: uuid.UUID,
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """List daily performance metrics for a store."""
    require_same_store_or_admin(user, store_id)
    stmt = select(PerformanceMetric).where(PerformanceMetric.store_id == store_id)
    if date_from:
        stmt = stmt.where(PerformanceMetric.metric_date >= date_from)
    if date_to:
        stmt = stmt.where(PerformanceMetric.metric_date <= date_to)
    stmt = stmt.order_by(PerformanceMetric.metric_date.desc()).limit(90)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/{store_id}/metrics", response_model=PerformanceMetricResponse, status_code=status.HTTP_201_CREATED)
async def record_metric(
    store_id: uuid.UUID,
    body: PerformanceMetricCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER, Role.STORE_MANAGER])),
):
    """Record a daily performance metric snapshot."""
    require_same_store_or_admin(user, store_id)
    metric = PerformanceMetric(**body.model_dump())
    db.add(metric)
    await db.flush()
    await db.refresh(metric)
    return metric


@router.post("/{store_id}/scorecard", response_model=ScorecardResponse)
async def get_scorecard(
    store_id: uuid.UUID,
    body: ScorecardRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Calculate the store performance scorecard."""
    require_same_store_or_admin(user, store_id)
    scorer = PerformanceScorer(db)
    return await scorer.calculate_scorecard(
        store_id=store_id,
        date_from=body.date_from,
        date_to=body.date_to,
        include_peer_comparison=body.include_peer_comparison,
    )


@router.post("/{store_id}/benchmark", response_model=BenchmarkResponse)
async def benchmark_store(
    store_id: uuid.UUID,
    body: BenchmarkRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Benchmark a store against its district or region peers."""
    require_same_store_or_admin(user, store_id)
    scorer = PerformanceScorer(db)
    return await scorer.benchmark(
        store_id=store_id,
        comparison_group=body.comparison_group,
        date_from=body.date_from,
        date_to=body.date_to,
    )


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

@task_router.get("/{store_id}", response_model=List[TaskResponse])
async def list_tasks(
    store_id: uuid.UUID,
    status_filter: Optional[TaskStatus] = Query(None, alias="status"),
    category: Optional[str] = Query(None),
    assigned_to: Optional[uuid.UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """List tasks for a store."""
    require_same_store_or_admin(user, store_id)
    stmt = select(Task).where(Task.store_id == store_id)
    if status_filter:
        stmt = stmt.where(Task.status == status_filter)
    if category:
        stmt = stmt.where(Task.category == category)
    if assigned_to:
        stmt = stmt.where(Task.assigned_to == assigned_to)
    stmt = stmt.order_by(Task.priority.desc(), Task.due_date)
    result = await db.execute(stmt)
    return result.scalars().all()


@task_router.post("/{store_id}", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
    store_id: uuid.UUID,
    body: TaskCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER, Role.STORE_MANAGER, Role.ASSISTANT_MANAGER])),
):
    """Create a new task."""
    require_same_store_or_admin(user, store_id)
    task_mgr = TaskManager(db)
    scored = task_mgr.compute_priority_score(body)
    task = Task(
        **body.model_dump(),
        urgency_score=scored["urgency"],
        impact_score=scored["impact"],
    )
    db.add(task)
    await db.flush()
    await db.refresh(task)
    return task


@task_router.patch("/{store_id}/{task_id}", response_model=TaskResponse)
async def update_task(
    store_id: uuid.UUID,
    task_id: uuid.UUID,
    body: TaskUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Update a task (status, assignment, etc.)."""
    require_same_store_or_admin(user, store_id)
    result = await db.execute(select(Task).where(Task.id == task_id, Task.store_id == store_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    updates = body.model_dump(exclude_unset=True)
    if "status" in updates and updates["status"] == TaskStatus.COMPLETED:
        updates["completed_at"] = datetime.now(timezone.utc)
    for field, value in updates.items():
        setattr(task, field, value)
    await db.flush()
    await db.refresh(task)
    return task


@task_router.post("/{store_id}/generate")
async def generate_daily_tasks(
    store_id: uuid.UUID,
    target_date: date = Query(default=None),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER, Role.STORE_MANAGER])),
):
    """Auto-generate daily tasks for a store."""
    require_same_store_or_admin(user, store_id)
    task_mgr = TaskManager(db)
    tasks = await task_mgr.generate_daily_tasks(store_id=store_id, target_date=target_date or date.today())
    return {"tasks_generated": len(tasks), "tasks": [t.title for t in tasks]}


# ---------------------------------------------------------------------------
# Traffic
# ---------------------------------------------------------------------------

@traffic_router.get("/{store_id}/records", response_model=List[TrafficRecordResponse])
async def list_traffic_records(
    store_id: uuid.UUID,
    record_date: Optional[date] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """List hourly traffic records for a store."""
    require_same_store_or_admin(user, store_id)
    stmt = select(TrafficRecord).where(TrafficRecord.store_id == store_id)
    if record_date:
        stmt = stmt.where(TrafficRecord.record_date == record_date)
    stmt = stmt.order_by(TrafficRecord.record_date.desc(), TrafficRecord.hour).limit(200)
    result = await db.execute(stmt)
    return result.scalars().all()


@traffic_router.post("/{store_id}/records", response_model=TrafficRecordResponse, status_code=status.HTTP_201_CREATED)
async def record_traffic(
    store_id: uuid.UUID,
    body: TrafficRecordCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER, Role.STORE_MANAGER])),
):
    """Record hourly traffic data."""
    require_same_store_or_admin(user, store_id)
    record = TrafficRecord(**body.model_dump())
    db.add(record)
    await db.flush()
    await db.refresh(record)
    return record


@traffic_router.post("/{store_id}/forecast", response_model=TrafficForecastResponse)
async def forecast_traffic(
    store_id: uuid.UUID,
    body: TrafficForecastRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Forecast customer traffic by hour for a given date."""
    require_same_store_or_admin(user, store_id)
    analyzer = TrafficAnalyzer(db)
    return await analyzer.forecast(
        store_id=store_id,
        forecast_date=body.forecast_date,
        include_staffing_overlay=body.include_staffing_overlay,
    )


# ---------------------------------------------------------------------------
# AI Agent
# ---------------------------------------------------------------------------

@agent_router.post("/chat", response_model=AgentResponse)
async def agent_chat(
    body: AgentRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Send a message to the Store Operations AI Agent."""
    agent = StoreOperationsAgent(db)
    return await agent.invoke(
        message=body.message,
        store_id=body.store_id or user.store_id,
        user=user,
        conversation_id=body.conversation_id,
    )
