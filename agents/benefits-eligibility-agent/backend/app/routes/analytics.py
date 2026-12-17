"""Program analytics and reporting endpoints."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, get_current_user
from ..database import get_session
from ..models import (
    Application,
    ApplicationStatus,
    Case,
    CaseStatus,
    ProgramDetermination,
    ProgramType,
)
from ..schemas import DashboardAnalytics, ProgramAnalytics

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/dashboard", response_model=DashboardAnalytics)
async def get_dashboard(
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Get dashboard analytics summary."""
    # Total active cases
    stmt = select(func.count(Case.id)).where(Case.status == CaseStatus.ACTIVE)
    result = await session.execute(stmt)
    total_active = result.scalar() or 0

    # Applications this month
    first_of_month = date.today().replace(day=1)
    stmt = select(func.count(Application.id)).where(
        Application.created_at >= datetime(first_of_month.year, first_of_month.month, 1, tzinfo=timezone.utc)
    )
    result = await session.execute(stmt)
    total_apps_mtd = result.scalar() or 0

    # Expedited pending
    stmt = select(func.count(Application.id)).where(
        Application.is_expedited == True,
        Application.status.in_([ApplicationStatus.SUBMITTED, ApplicationStatus.UNDER_REVIEW]),
    )
    result = await session.execute(stmt)
    expedited_pending = result.scalar() or 0

    # Overdue redeterminations
    stmt = select(func.count(Case.id)).where(
        Case.status == CaseStatus.ACTIVE,
        Case.next_redetermination_date < date.today(),
    )
    result = await session.execute(stmt)
    overdue_redets = result.scalar() or 0

    # Per-program analytics
    program_analytics = []
    for prog in ProgramType:
        stmt = select(func.count(ProgramDetermination.id)).where(
            ProgramDetermination.program == prog
        )
        result = await session.execute(stmt)
        total = result.scalar() or 0

        stmt = select(func.count(ProgramDetermination.id)).where(
            ProgramDetermination.program == prog,
            ProgramDetermination.is_eligible == True,
        )
        result = await session.execute(stmt)
        approved = result.scalar() or 0

        denied = total - approved

        stmt = select(func.count(Application.id)).where(
            Application.status.in_([
                ApplicationStatus.SUBMITTED,
                ApplicationStatus.PENDING_VERIFICATION,
                ApplicationStatus.UNDER_REVIEW,
            ])
        )
        result = await session.execute(stmt)
        pending = result.scalar() or 0

        stmt = select(func.avg(ProgramDetermination.monthly_benefit_amount)).where(
            ProgramDetermination.program == prog,
            ProgramDetermination.is_eligible == True,
            ProgramDetermination.monthly_benefit_amount.is_not(None),
        )
        result = await session.execute(stmt)
        avg_benefit = result.scalar()

        program_analytics.append(ProgramAnalytics(
            program=prog,
            total_applications=total,
            approved=approved,
            denied=denied,
            pending=pending,
            approval_rate=round(approved / total * 100, 1) if total > 0 else 0,
            average_benefit=round(avg_benefit, 2) if avg_benefit else None,
        ))

    return DashboardAnalytics(
        total_active_cases=total_active,
        total_applications_mtd=total_apps_mtd,
        programs=program_analytics,
        expedited_pending=expedited_pending,
        overdue_redeterminations=overdue_redets,
    )


@router.get("/programs/{program}", response_model=ProgramAnalytics)
async def get_program_analytics(
    program: ProgramType,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Get detailed analytics for a specific program."""
    stmt = select(func.count(ProgramDetermination.id)).where(
        ProgramDetermination.program == program
    )
    result = await session.execute(stmt)
    total = result.scalar() or 0

    stmt = select(func.count(ProgramDetermination.id)).where(
        ProgramDetermination.program == program,
        ProgramDetermination.is_eligible == True,
    )
    result = await session.execute(stmt)
    approved = result.scalar() or 0

    stmt = select(func.avg(ProgramDetermination.monthly_benefit_amount)).where(
        ProgramDetermination.program == program,
        ProgramDetermination.is_eligible == True,
        ProgramDetermination.monthly_benefit_amount.is_not(None),
    )
    result = await session.execute(stmt)
    avg_benefit = result.scalar()

    return ProgramAnalytics(
        program=program,
        total_applications=total,
        approved=approved,
        denied=total - approved,
        pending=0,
        approval_rate=round(approved / total * 100, 1) if total > 0 else 0,
        average_benefit=round(avg_benefit, 2) if avg_benefit else None,
    )
