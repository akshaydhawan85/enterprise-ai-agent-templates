"""Crew orchestrator -- manage crew execution lifecycle.

Responsible for:
- Launching crews asynchronously via FastAPI background tasks
- Tracking execution status transitions: Pending -> Running -> Completed / Failed
- Storing intermediate agent outputs
- Capturing token usage and execution time
- Supporting crew composition customisation
"""

from __future__ import annotations

import asyncio
import json
import time
import traceback
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..crews import CompetitiveIntelCrew, DueDiligenceCrew, MarketResearchCrew, StrategyCrew
from ..database import async_session_factory
from ..models import AgentLog, CrewExecution, CrewType, ExecutionStatus, ResearchProject

settings = get_settings()

# ---------------------------------------------------------------------------
# Crew factory mapping
# ---------------------------------------------------------------------------

_CREW_FACTORIES = {
    CrewType.MARKET_RESEARCH: MarketResearchCrew,
    CrewType.COMPETITIVE_INTEL: CompetitiveIntelCrew,
    CrewType.STRATEGY: StrategyCrew,
    CrewType.DUE_DILIGENCE: DueDiligenceCrew,
}


class CrewOrchestrator:
    """Manages the full lifecycle of crew executions."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def kickoff(
        self,
        project: ResearchProject,
        crew_type: CrewType,
        process_type: str = "sequential",
        parameters: dict | None = None,
    ) -> CrewExecution:
        """Create a CrewExecution record and schedule the crew to run.

        Returns the execution record immediately (status=PENDING).
        The actual crew runs in a background task.
        """
        execution = CrewExecution(
            project_id=project.id,
            crew_type=crew_type,
            process_type=process_type,
            status=ExecutionStatus.PENDING,
            crew_config=json.dumps({
                "industry": project.industry,
                "market": project.market,
                "target_company": project.target_company,
                "process_type": process_type,
                "parameters": parameters or {},
            }),
        )
        self.db.add(execution)
        await self.db.flush()
        await self.db.refresh(execution)

        # Schedule background execution (fire-and-forget)
        asyncio.create_task(
            self._run_crew(execution.id, project, crew_type, process_type, parameters)
        )

        return execution

    async def get_status(self, execution_id: str) -> CrewExecution | None:
        """Retrieve current execution status."""
        result = await self.db.execute(
            select(CrewExecution).where(CrewExecution.id == execution_id)
        )
        return result.scalar_one_or_none()

    async def get_agent_logs(self, execution_id: str) -> list[AgentLog]:
        """Retrieve all agent log entries for an execution."""
        result = await self.db.execute(
            select(AgentLog)
            .where(AgentLog.execution_id == execution_id)
            .order_by(AgentLog.timestamp)
        )
        return list(result.scalars().all())

    async def cancel(self, execution_id: str) -> bool:
        """Cancel a running execution (best effort)."""
        result = await self.db.execute(
            select(CrewExecution).where(CrewExecution.id == execution_id)
        )
        execution = result.scalar_one_or_none()
        if execution and execution.status in (ExecutionStatus.PENDING, ExecutionStatus.RUNNING):
            execution.status = ExecutionStatus.FAILED
            execution.error_message = "Cancelled by user"
            execution.completed_at = datetime.now(timezone.utc)
            await self.db.flush()
            return True
        return False

    # ------------------------------------------------------------------
    # Background execution
    # ------------------------------------------------------------------

    async def _run_crew(
        self,
        execution_id: str,
        project: ResearchProject,
        crew_type: CrewType,
        process_type: str,
        parameters: dict | None,
    ) -> None:
        """Execute the crew in a background task.

        Uses a separate DB session because the calling session may be closed.
        """
        async with async_session_factory() as session:
            try:
                # Mark running
                result = await session.execute(
                    select(CrewExecution).where(CrewExecution.id == execution_id)
                )
                execution = result.scalar_one()
                execution.status = ExecutionStatus.RUNNING
                execution.started_at = datetime.now(timezone.utc)
                await session.commit()

                # Build the crew
                llm = settings.active_llm_model
                factory_cls = _CREW_FACTORIES[crew_type]
                factory = factory_cls(llm=llm, verbose=settings.verbose_agents)

                if crew_type == CrewType.MARKET_RESEARCH:
                    crew = factory.create_crew(industry=project.industry, market=project.market)
                elif crew_type == CrewType.COMPETITIVE_INTEL:
                    competitors = (parameters or {}).get("competitors")
                    crew = factory.create_crew(
                        industry=project.industry,
                        market=project.market,
                        competitors=competitors,
                    )
                elif crew_type == CrewType.STRATEGY:
                    context = (parameters or {}).get("strategic_context")
                    crew = factory.create_crew(
                        industry=project.industry,
                        market=project.market,
                        strategic_context=context,
                    )
                elif crew_type == CrewType.DUE_DILIGENCE:
                    crew = factory.create_crew(
                        industry=project.industry,
                        market=project.market,
                        target_company=project.target_company,
                    )
                else:
                    raise ValueError(f"Unknown crew type: {crew_type}")

                # Execute
                start_time = time.monotonic()
                crew_output = crew.kickoff()
                elapsed = time.monotonic() - start_time

                # Extract result text
                output_text = str(crew_output) if crew_output else ""

                # Log per-task outputs
                for i, task_output in enumerate(crew.tasks):
                    agent_log = AgentLog(
                        execution_id=execution_id,
                        agent_role=task_output.agent.role if task_output.agent else f"Task-{i}",
                        task_description=task_output.description[:500],
                        output=str(task_output.output) if hasattr(task_output, "output") and task_output.output else "",
                        tokens_used=None,
                        execution_time_seconds=None,
                        tool_calls=None,
                    )
                    session.add(agent_log)

                # Update execution record
                execution.status = ExecutionStatus.COMPLETED
                execution.completed_at = datetime.now(timezone.utc)
                execution.execution_time_seconds = round(elapsed, 2)
                execution.result_summary = output_text[:5000]
                await session.commit()

            except Exception as exc:
                # Mark failed
                try:
                    result = await session.execute(
                        select(CrewExecution).where(CrewExecution.id == execution_id)
                    )
                    execution = result.scalar_one()
                    execution.status = ExecutionStatus.FAILED
                    execution.completed_at = datetime.now(timezone.utc)
                    execution.error_message = f"{type(exc).__name__}: {exc}"
                    await session.commit()
                except Exception:
                    pass  # Best-effort error recording
