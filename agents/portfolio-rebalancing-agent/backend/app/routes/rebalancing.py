"""Rebalancing analysis and execution endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import get_current_user, require_roles
from app.database import get_db
from app.models import (
    Holding,
    Portfolio,
    RebalanceProposal,
    RebalanceStatus,
    RebalanceTrigger,
    TargetAllocation,
    Transaction,
    TradeSide,
    User,
    UserRole,
)
from app.schemas import (
    AgentRequest,
    AgentResponse,
    DriftAnalysis,
    RebalanceProposalCreate,
    RebalanceProposalResponse,
)
from app.services.agent import PortfolioAgent
from app.services.drift_analyzer import AllocationSlice, DriftAnalyzer
from app.services.rebalance_engine import RebalanceEngine

router = APIRouter(prefix="/rebalancing", tags=["rebalancing"])


@router.post("/analyze-drift/{portfolio_id}")
async def analyze_drift(
    portfolio_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Analyse current drift from target allocation."""
    result = await db.execute(
        select(Portfolio)
        .options(selectinload(Portfolio.holdings), selectinload(Portfolio.target_allocations))
        .where(Portfolio.id == portfolio_id)
    )
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    asset_class_values: Dict[str, float] = {}
    for h in portfolio.holdings:
        ac = h.asset_class.value
        asset_class_values[ac] = asset_class_values.get(ac, 0) + h.market_value

    allocations = []
    for ta in portfolio.target_allocations:
        ac = ta.asset_class.value
        current_mv = asset_class_values.get(ac, 0)
        current_weight = (current_mv / portfolio.total_value * 100) if portfolio.total_value > 0 else 0

        allocations.append(AllocationSlice(
            name=ac,
            level="asset_class",
            current_weight=current_weight,
            target_weight=ta.target_weight_pct,
            lower_band=ta.lower_band_pct,
            upper_band=ta.upper_band_pct,
            market_value=current_mv,
        ))

    analyzer = DriftAnalyzer(default_threshold_pct=portfolio.drift_threshold_pct)
    report = analyzer.analyze_portfolio(portfolio_id, portfolio.total_value, allocations)

    return {
        "portfolio_id": report.portfolio_id,
        "total_value": report.total_value,
        "max_absolute_drift": report.max_absolute_drift,
        "urgency_score": report.urgency_score,
        "requires_rebalance": report.requires_rebalance,
        "trigger_reason": report.trigger_reason,
        "drift_items": [
            {
                "name": d.name,
                "current_weight": d.current_weight,
                "target_weight": d.target_weight,
                "absolute_drift": d.absolute_drift,
                "relative_drift": d.relative_drift,
                "direction": d.direction,
                "is_over_threshold": d.is_over_threshold,
            }
            for d in report.drift_items
        ],
    }


@router.post("/propose/{portfolio_id}", response_model=RebalanceProposalResponse)
async def propose_rebalance(
    portfolio_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.PORTFOLIO_MANAGER, UserRole.ADMIN])
    ),
):
    """Generate a rebalancing proposal for a portfolio."""
    result = await db.execute(
        select(Portfolio)
        .options(selectinload(Portfolio.holdings), selectinload(Portfolio.target_allocations))
        .where(Portfolio.id == portfolio_id)
    )
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    holdings_data = [
        {
            "symbol": h.symbol,
            "security_name": h.security_name,
            "asset_class": h.asset_class.value,
            "sector": h.sector,
            "market_value": h.market_value,
            "current_price": h.current_price,
            "quantity": h.quantity,
        }
        for h in portfolio.holdings
    ]

    targets_data = [
        {
            "asset_class": ta.asset_class.value,
            "target_weight_pct": ta.target_weight_pct,
            "lower_band_pct": ta.lower_band_pct,
            "upper_band_pct": ta.upper_band_pct,
        }
        for ta in portfolio.target_allocations
    ]

    engine = RebalanceEngine()
    rebalance_result = engine.generate_trades(
        holdings=holdings_data,
        target_allocations=targets_data,
        total_value=portfolio.total_value,
        cash_balance=portfolio.cash_balance,
    )

    proposal = RebalanceProposal(
        portfolio_id=portfolio_id,
        status=RebalanceStatus.PROPOSED,
        trigger=RebalanceTrigger.DRIFT,
        proposed_trades=[
            {
                "symbol": t.symbol,
                "side": t.side,
                "quantity": t.quantity,
                "estimated_price": t.estimated_price,
                "estimated_amount": t.estimated_amount,
                "priority": t.priority.value,
                "reason": t.reason,
            }
            for t in rebalance_result.trades
        ],
        estimated_costs=rebalance_result.total_estimated_commissions,
        estimated_tax_liability=max(0, rebalance_result.total_tax_impact),
        estimated_tax_savings=abs(min(0, rebalance_result.total_tax_impact)),
        created_by=current_user.id,
    )
    db.add(proposal)
    await db.flush()
    return proposal


@router.post("/approve/{proposal_id}", response_model=RebalanceProposalResponse)
async def approve_proposal(
    proposal_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.PORTFOLIO_MANAGER, UserRole.COMPLIANCE_OFFICER, UserRole.ADMIN])
    ),
):
    """Approve a rebalancing proposal."""
    result = await db.execute(
        select(RebalanceProposal).where(RebalanceProposal.id == proposal_id)
    )
    proposal = result.scalar_one_or_none()
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    if proposal.status != RebalanceStatus.PROPOSED:
        raise HTTPException(status_code=400, detail=f"Cannot approve proposal in {proposal.status.value} status")

    proposal.status = RebalanceStatus.APPROVED
    proposal.approved_by = current_user.id
    await db.flush()
    return proposal


@router.post("/execute/{proposal_id}", response_model=RebalanceProposalResponse)
async def execute_proposal(
    proposal_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.PORTFOLIO_MANAGER, UserRole.ADMIN])
    ),
):
    """Execute an approved rebalancing proposal (create transactions)."""
    result = await db.execute(
        select(RebalanceProposal).where(RebalanceProposal.id == proposal_id)
    )
    proposal = result.scalar_one_or_none()
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    if proposal.status != RebalanceStatus.APPROVED:
        raise HTTPException(status_code=400, detail="Proposal must be approved before execution")

    proposal.status = RebalanceStatus.EXECUTING

    for trade in (proposal.proposed_trades or []):
        txn = Transaction(
            portfolio_id=proposal.portfolio_id,
            proposal_id=proposal.id,
            symbol=trade["symbol"],
            side=TradeSide(trade["side"]),
            quantity=trade["quantity"],
            price=trade["estimated_price"],
            total_amount=trade["estimated_amount"],
        )
        db.add(txn)

    proposal.status = RebalanceStatus.COMPLETED
    proposal.executed_at = datetime.utcnow()
    await db.flush()
    return proposal


@router.get("/proposals/{portfolio_id}", response_model=List[RebalanceProposalResponse])
async def list_proposals(
    portfolio_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all rebalancing proposals for a portfolio."""
    result = await db.execute(
        select(RebalanceProposal)
        .where(RebalanceProposal.portfolio_id == portfolio_id)
        .order_by(RebalanceProposal.created_at.desc())
    )
    return list(result.scalars().all())


@router.post("/agent", response_model=AgentResponse)
async def agent_chat(
    request: AgentRequest,
    current_user: User = Depends(get_current_user),
):
    """Interact with the AI agent for portfolio analysis."""
    agent = PortfolioAgent()
    result = await agent.run(
        user_message=request.message,
        portfolio_id=request.portfolio_id,
        context=request.context,
    )
    return AgentResponse(**result)
