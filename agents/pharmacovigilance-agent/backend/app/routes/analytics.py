"""Safety analytics, disproportionality, and trend endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser, require_any_role
from app.database import get_session
from app.models import AdverseEvent, Case, CaseDrug, CaseStatus, RegulatoryReport, ReportStatus, Signal, SignalStatus
from app.schemas import AnalyticsSummary, DisproportionalityResult
from app.services.signal_detector import detect_signal

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary", response_model=AnalyticsSummary)
async def get_analytics_summary(
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Any:
    """Get aggregate safety analytics summary."""
    now = datetime.utcnow()

    # Total cases
    total_cases = (await session.execute(select(func.count(Case.id)))).scalar() or 0

    # Serious vs non-serious
    serious_cases = (await session.execute(
        select(func.count(Case.id)).where(Case.is_serious == True)
    )).scalar() or 0
    non_serious_cases = total_cases - serious_cases

    # Open cases (not submitted/closed)
    open_statuses = [CaseStatus.INTAKE, CaseStatus.TRIAGE, CaseStatus.PROCESSING,
                     CaseStatus.MEDICAL_REVIEW, CaseStatus.QUALITY_REVIEW, CaseStatus.FOLLOW_UP]
    open_cases = (await session.execute(
        select(func.count(Case.id)).where(Case.status.in_(open_statuses))
    )).scalar() or 0

    # Submitted cases
    submitted_cases = (await session.execute(
        select(func.count(Case.id)).where(Case.status == CaseStatus.SUBMITTED)
    )).scalar() or 0

    # Overdue cases (past submission deadline)
    overdue_cases = (await session.execute(
        select(func.count(Case.id)).where(
            Case.submission_deadline < now,
            Case.status.notin_([CaseStatus.SUBMITTED, CaseStatus.CLOSED]),
        )
    )).scalar() or 0

    # Cases by status
    status_query = select(Case.status, func.count(Case.id)).group_by(Case.status)
    status_result = await session.execute(status_query)
    cases_by_status = {
        str(row[0].value if hasattr(row[0], "value") else row[0]): row[1]
        for row in status_result.all()
    }

    # Cases by seriousness
    cases_by_seriousness = {
        "serious": serious_cases,
        "non_serious": non_serious_cases,
    }

    # Top drugs (by case count)
    top_drugs_query = (
        select(CaseDrug.drug_name, func.count(CaseDrug.id).label("count"))
        .where(CaseDrug.is_suspect == True)
        .group_by(CaseDrug.drug_name)
        .order_by(func.count(CaseDrug.id).desc())
        .limit(10)
    )
    top_drugs_result = await session.execute(top_drugs_query)
    top_drugs = [{"drug_name": row[0], "count": row[1]} for row in top_drugs_result.all()]

    # Top events (by case count)
    top_events_query = (
        select(AdverseEvent.meddra_pt, func.count(AdverseEvent.id).label("count"))
        .where(AdverseEvent.meddra_pt.isnot(None))
        .group_by(AdverseEvent.meddra_pt)
        .order_by(func.count(AdverseEvent.id).desc())
        .limit(10)
    )
    top_events_result = await session.execute(top_events_query)
    top_events = [{"event_pt": row[0], "count": row[1]} for row in top_events_result.all()]

    # Monthly trend (last 12 months)
    monthly_trend = []
    for i in range(11, -1, -1):
        month_start = (now.replace(day=1) - timedelta(days=30 * i)).replace(day=1)
        month_end = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
        count = (await session.execute(
            select(func.count(Case.id)).where(
                Case.created_at >= month_start,
                Case.created_at < month_end,
            )
        )).scalar() or 0
        monthly_trend.append({
            "month": month_start.strftime("%Y-%m"),
            "count": count,
        })

    # Active signals
    active_signals = (await session.execute(
        select(func.count(Signal.id)).where(
            Signal.status.in_([SignalStatus.DETECTED, SignalStatus.UNDER_EVALUATION])
        )
    )).scalar() or 0

    # Pending reports
    pending_reports = (await session.execute(
        select(func.count(RegulatoryReport.id)).where(
            RegulatoryReport.status.in_([ReportStatus.DRAFT, ReportStatus.PENDING_REVIEW])
        )
    )).scalar() or 0

    return AnalyticsSummary(
        total_cases=total_cases,
        serious_cases=serious_cases,
        non_serious_cases=non_serious_cases,
        open_cases=open_cases,
        submitted_cases=submitted_cases,
        overdue_cases=overdue_cases,
        cases_by_status=cases_by_status,
        cases_by_seriousness=cases_by_seriousness,
        top_drugs=top_drugs,
        top_events=top_events,
        monthly_trend=monthly_trend,
        active_signals=active_signals,
        pending_reports=pending_reports,
    )


@router.get("/disproportionality")
async def run_disproportionality_analysis(
    drug_name: str,
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
    event_pt: str | None = None,
    min_cases: int = Query(3, ge=1),
) -> dict[str, Any]:
    """Run disproportionality analysis for a drug-event pair or all events for a drug."""
    # Get counts from database
    total_reports = (await session.execute(select(func.count(Case.id)))).scalar() or 0

    if total_reports == 0:
        return {
            "drug_name": drug_name,
            "message": "No cases in database for analysis",
            "results": [],
        }

    # Get drug-event pairs
    query = (
        select(
            CaseDrug.drug_name,
            AdverseEvent.meddra_pt,
            func.count(AdverseEvent.id).label("drug_event_count"),
        )
        .join(AdverseEvent, CaseDrug.case_id == AdverseEvent.case_id)
        .where(CaseDrug.drug_name.ilike(f"%{drug_name}%"))
        .where(CaseDrug.is_suspect == True)
    )

    if event_pt:
        query = query.where(AdverseEvent.meddra_pt == event_pt)

    query = (
        query.group_by(CaseDrug.drug_name, AdverseEvent.meddra_pt)
        .having(func.count(AdverseEvent.id) >= min_cases)
    )

    result = await session.execute(query)
    pairs = result.all()

    results = []
    for row in pairs:
        drug_total_q = select(func.count(CaseDrug.id)).where(
            CaseDrug.drug_name == row[0], CaseDrug.is_suspect == True
        )
        drug_total = (await session.execute(drug_total_q)).scalar() or 0

        event_total_q = select(func.count(AdverseEvent.id)).where(
            AdverseEvent.meddra_pt == row[1]
        )
        event_total = (await session.execute(event_total_q)).scalar() or 0

        signal_result = detect_signal(
            target_drug_event_count=row[2],
            target_drug_total=drug_total,
            target_event_total=event_total,
            total_reports=total_reports,
            drug_name=row[0],
            event_pt=row[1],
        )

        results.append({
            "drug_name": row[0],
            "event_pt": row[1],
            "case_count": row[2],
            "prr": signal_result["prr"].get("prr"),
            "ror": signal_result["ror"].get("ror"),
            "ic": signal_result["bcpnn"].get("ic"),
            "ebgm": signal_result["mgps"].get("ebgm"),
            "is_signal": signal_result["is_signal"],
            "priority_score": signal_result["priority_score"],
        })

    results.sort(key=lambda x: x.get("priority_score", 0), reverse=True)

    return {
        "drug_name": drug_name,
        "total_reports_in_db": total_reports,
        "pairs_analyzed": len(results),
        "signals_detected": sum(1 for r in results if r["is_signal"]),
        "results": results,
    }


@router.get("/trends")
async def get_safety_trends(
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
    drug_name: str | None = None,
    months: int = Query(12, ge=1, le=60),
) -> dict[str, Any]:
    """Get safety trend data over time."""
    now = datetime.utcnow()
    trends = []

    for i in range(months - 1, -1, -1):
        month_start = (now.replace(day=1) - timedelta(days=30 * i)).replace(day=1)
        month_end = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)

        base_query = select(func.count(Case.id)).where(
            Case.created_at >= month_start,
            Case.created_at < month_end,
        )

        if drug_name:
            base_query = base_query.join(CaseDrug).where(
                CaseDrug.drug_name.ilike(f"%{drug_name}%")
            )

        total = (await session.execute(base_query)).scalar() or 0

        serious_query = base_query.where(Case.is_serious == True)
        serious = (await session.execute(serious_query)).scalar() or 0

        trends.append({
            "month": month_start.strftime("%Y-%m"),
            "total_cases": total,
            "serious_cases": serious,
            "non_serious_cases": total - serious,
        })

    return {
        "drug_name": drug_name,
        "period_months": months,
        "trends": trends,
    }
