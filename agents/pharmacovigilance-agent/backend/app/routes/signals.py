"""Signal detection and evaluation endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser, get_current_user, require_any_role
from app.database import get_session
from app.models import Signal, SignalStatus
from app.schemas import SignalDetectionRequest, SignalListResponse, SignalResponse
from app.services.signal_detector import batch_signal_detection, detect_signal

router = APIRouter(prefix="/signals", tags=["signals"])


@router.post("/detect")
async def run_signal_detection(
    request: SignalDetectionRequest,
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    """Run disproportionality analysis for a drug.

    If event_pt is specified, analyzes that specific drug-event pair.
    Otherwise, analyzes all events reported for the drug.
    """
    # For demonstration, use hardcoded database statistics
    # In production, these would come from aggregated case data
    sample_data = _get_sample_database_stats(request.drug_name, request.event_pt)

    if not sample_data:
        return {
            "drug_name": request.drug_name,
            "message": "Insufficient data for signal detection",
            "signals": [],
        }

    results = []
    for pair in sample_data:
        result = detect_signal(
            target_drug_event_count=pair["drug_event_count"],
            target_drug_total=pair["drug_total"],
            target_event_total=pair["event_total"],
            total_reports=pair["total_reports"],
            drug_name=pair["drug_name"],
            event_pt=pair["event_pt"],
        )

        # Save signal if detected
        if result["is_signal"]:
            signal_number = f"SIG-{datetime.utcnow().year}-{uuid.uuid4().hex[:6].upper()}"
            signal = Signal(
                signal_number=signal_number,
                drug_name=pair["drug_name"],
                event_pt=pair["event_pt"],
                status=SignalStatus.DETECTED,
                case_count=pair["drug_event_count"],
                prr=result["prr"]["prr"],
                prr_chi_squared=result["prr"]["chi_squared"],
                ror=result["ror"]["ror"],
                ror_ci_lower=result["ror"]["ror_ci_lower"],
                ror_ci_upper=result["ror"]["ror_ci_upper"],
                ic=result["bcpnn"]["ic"],
                ic025=result["bcpnn"]["ic025"],
                ebgm=result["mgps"]["ebgm"],
                eb05=result["mgps"]["eb05"],
                is_signal=True,
                priority_score=result["priority_score"],
            )
            session.add(signal)

        results.append(result)

    return {
        "drug_name": request.drug_name,
        "signals_detected": sum(1 for r in results if r["is_signal"]),
        "total_pairs_analyzed": len(results),
        "results": results,
    }


@router.get("", response_model=SignalListResponse)
async def list_signals(
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
    status_filter: str | None = None,
    drug_name: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> Any:
    """List detected signals with filtering."""
    query = select(Signal)

    if status_filter:
        query = query.where(Signal.status == status_filter)
    if drug_name:
        query = query.where(Signal.drug_name.ilike(f"%{drug_name}%"))

    count_query = select(func.count()).select_from(query.subquery())
    total = (await session.execute(count_query)).scalar() or 0

    query = query.order_by(Signal.priority_score.desc().nullslast())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await session.execute(query)
    signals = result.scalars().all()

    return SignalListResponse(
        signals=[SignalResponse.model_validate(s) for s in signals],
        total=total,
    )


@router.get("/{signal_id}", response_model=SignalResponse)
async def get_signal(
    signal_id: uuid.UUID,
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Any:
    """Get signal details."""
    signal = await session.get(Signal, signal_id)
    if not signal:
        raise HTTPException(status_code=404, detail="Signal not found")
    return signal


@router.patch("/{signal_id}/evaluate")
async def evaluate_signal(
    signal_id: uuid.UUID,
    evaluation: dict[str, Any],
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    """Update signal evaluation status and notes."""
    signal = await session.get(Signal, signal_id)
    if not signal:
        raise HTTPException(status_code=404, detail="Signal not found")

    new_status = evaluation.get("status")
    if new_status:
        signal.status = new_status

    if evaluation.get("evaluation_notes"):
        signal.evaluation_notes = evaluation["evaluation_notes"]

    if evaluation.get("clinical_plausibility"):
        signal.clinical_plausibility = evaluation["clinical_plausibility"]

    signal.evaluated_by = uuid.UUID(current_user.user_id)
    signal.updated_at = datetime.utcnow()

    return {
        "signal_id": str(signal.id),
        "signal_number": signal.signal_number,
        "status": signal.status.value if hasattr(signal.status, "value") else signal.status,
        "message": "Signal evaluation updated",
    }


def _get_sample_database_stats(
    drug_name: str,
    event_pt: str | None = None,
) -> list[dict[str, Any]]:
    """Get sample database statistics for signal detection.

    In production, this would query aggregated case data from the database.
    """
    sample_stats = {
        "sertraline": [
            {"event_pt": "Hyponatraemia", "drug_event_count": 45, "drug_total": 2500, "event_total": 300, "total_reports": 100000},
            {"event_pt": "SIADH", "drug_event_count": 28, "drug_total": 2500, "event_total": 80, "total_reports": 100000},
            {"event_pt": "Nausea", "drug_event_count": 350, "drug_total": 2500, "event_total": 15000, "total_reports": 100000},
        ],
        "atorvastatin": [
            {"event_pt": "Rhabdomyolysis", "drug_event_count": 85, "drug_total": 5000, "event_total": 200, "total_reports": 100000},
            {"event_pt": "Myalgia", "drug_event_count": 400, "drug_total": 5000, "event_total": 8000, "total_reports": 100000},
            {"event_pt": "Creatine kinase increased", "drug_event_count": 120, "drug_total": 5000, "event_total": 500, "total_reports": 100000},
        ],
        "nivolumab": [
            {"event_pt": "Hepatitis", "drug_event_count": 423, "drug_total": 3000, "event_total": 1200, "total_reports": 100000},
            {"event_pt": "Colitis", "drug_event_count": 280, "drug_total": 3000, "event_total": 800, "total_reports": 100000},
        ],
        "ondansetron": [
            {"event_pt": "QT prolongation", "drug_event_count": 35, "drug_total": 8000, "event_total": 600, "total_reports": 100000},
            {"event_pt": "Torsade de pointes", "drug_event_count": 12, "drug_total": 8000, "event_total": 150, "total_reports": 100000},
        ],
    }

    drug_lower = drug_name.lower()
    pairs = sample_stats.get(drug_lower, [])

    if event_pt:
        pairs = [p for p in pairs if p["event_pt"].lower() == event_pt.lower()]

    # Add drug_name to each pair
    for p in pairs:
        p["drug_name"] = drug_name

    return pairs
