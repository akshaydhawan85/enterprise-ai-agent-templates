"""Portfolio CRUD and holdings management endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import get_current_user, require_roles
from app.database import get_db
from app.models import (
    AssetClass,
    Holding,
    Portfolio,
    TargetAllocation,
    User,
    UserRole,
)
from app.schemas import (
    HoldingCreate,
    HoldingResponse,
    PortfolioCreate,
    PortfolioResponse,
    PortfolioSummary,
    TargetAllocationCreate,
    TargetAllocationResponse,
)

router = APIRouter(prefix="/portfolios", tags=["portfolios"])


@router.post("/", response_model=PortfolioResponse, status_code=status.HTTP_201_CREATED)
async def create_portfolio(
    payload: PortfolioCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.PORTFOLIO_MANAGER, UserRole.ADMIN])
    ),
):
    """Create a new portfolio."""
    portfolio = Portfolio(
        name=payload.name,
        client_name=payload.client_name,
        portfolio_type=payload.portfolio_type,
        description=payload.description,
        inception_date=payload.inception_date,
        benchmark_id=payload.benchmark_id,
        manager_id=current_user.id,
        currency=payload.currency,
        risk_tolerance=payload.risk_tolerance,
        rebalance_frequency=payload.rebalance_frequency,
        drift_threshold_pct=payload.drift_threshold_pct,
        tax_managed=payload.tax_managed,
        esg_compliant=payload.esg_compliant,
    )
    db.add(portfolio)
    await db.flush()

    if payload.holdings:
        total_value = sum(h.quantity * h.current_price for h in payload.holdings)
        for h in payload.holdings:
            mv = h.quantity * h.current_price
            holding = Holding(
                portfolio_id=portfolio.id,
                symbol=h.symbol,
                security_name=h.security_name,
                asset_class=AssetClass(h.asset_class),
                sector=h.sector,
                sub_asset_class=h.sub_asset_class,
                quantity=h.quantity,
                current_price=h.current_price,
                market_value=mv,
                weight_pct=(mv / total_value * 100) if total_value > 0 else 0,
                cost_basis=h.cost_basis,
                unrealized_gain_loss=mv - h.cost_basis,
                issuer=h.issuer,
                security_type=h.security_type,
                country=h.country,
                esg_score=h.esg_score,
                is_restricted=h.is_restricted,
            )
            db.add(holding)
        portfolio.total_value = total_value

    if payload.target_allocations:
        for ta in payload.target_allocations:
            alloc = TargetAllocation(
                portfolio_id=portfolio.id,
                asset_class=AssetClass(ta.asset_class),
                sub_asset_class=ta.sub_asset_class,
                sector=ta.sector,
                target_weight_pct=ta.target_weight_pct,
                lower_band_pct=ta.lower_band_pct,
                upper_band_pct=ta.upper_band_pct,
            )
            db.add(alloc)

    await db.flush()
    return portfolio


@router.get("/", response_model=List[PortfolioResponse])
async def list_portfolios(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all portfolios accessible by the current user."""
    if current_user.role == UserRole.ADMIN:
        result = await db.execute(select(Portfolio).where(Portfolio.is_active == True))
    else:
        result = await db.execute(
            select(Portfolio).where(
                Portfolio.manager_id == current_user.id,
                Portfolio.is_active == True,
            )
        )
    return list(result.scalars().all())


@router.get("/{portfolio_id}", response_model=PortfolioSummary)
async def get_portfolio(
    portfolio_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get detailed portfolio with holdings and targets."""
    result = await db.execute(
        select(Portfolio)
        .options(selectinload(Portfolio.holdings), selectinload(Portfolio.target_allocations))
        .where(Portfolio.id == portfolio_id)
    )
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    allocation_by_class = {}
    for h in portfolio.holdings:
        ac = h.asset_class.value
        allocation_by_class[ac] = allocation_by_class.get(ac, 0) + h.weight_pct

    total_ugl = sum(h.unrealized_gain_loss for h in portfolio.holdings)

    return PortfolioSummary(
        portfolio=PortfolioResponse.model_validate(portfolio),
        holdings=[HoldingResponse.model_validate(h) for h in portfolio.holdings],
        target_allocations=[TargetAllocationResponse.model_validate(t) for t in portfolio.target_allocations],
        allocation_by_class=allocation_by_class,
        total_unrealized_gain_loss=total_ugl,
    )


@router.put("/{portfolio_id}", response_model=PortfolioResponse)
async def update_portfolio(
    portfolio_id: str,
    payload: PortfolioCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.PORTFOLIO_MANAGER, UserRole.ADMIN])
    ),
):
    """Update a portfolio's metadata."""
    result = await db.execute(select(Portfolio).where(Portfolio.id == portfolio_id))
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    for field_name in ("name", "client_name", "portfolio_type", "description",
                       "currency", "risk_tolerance", "rebalance_frequency",
                       "drift_threshold_pct", "tax_managed", "esg_compliant"):
        setattr(portfolio, field_name, getattr(payload, field_name))

    await db.flush()
    return portfolio


@router.delete("/{portfolio_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_portfolio(
    portfolio_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
):
    """Soft-delete a portfolio."""
    result = await db.execute(select(Portfolio).where(Portfolio.id == portfolio_id))
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    portfolio.is_active = False
    await db.flush()


@router.post("/{portfolio_id}/holdings", response_model=HoldingResponse, status_code=201)
async def add_holding(
    portfolio_id: str,
    payload: HoldingCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.PORTFOLIO_MANAGER, UserRole.ADMIN])
    ),
):
    """Add a holding to a portfolio."""
    result = await db.execute(select(Portfolio).where(Portfolio.id == portfolio_id))
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    mv = payload.quantity * payload.current_price
    holding = Holding(
        portfolio_id=portfolio_id,
        symbol=payload.symbol,
        security_name=payload.security_name,
        asset_class=AssetClass(payload.asset_class),
        sector=payload.sector,
        sub_asset_class=payload.sub_asset_class,
        quantity=payload.quantity,
        current_price=payload.current_price,
        market_value=mv,
        weight_pct=0,
        cost_basis=payload.cost_basis,
        unrealized_gain_loss=mv - payload.cost_basis,
        issuer=payload.issuer,
        security_type=payload.security_type,
        country=payload.country,
        esg_score=payload.esg_score,
        is_restricted=payload.is_restricted,
    )
    db.add(holding)

    portfolio.total_value += mv
    await db.flush()

    all_holdings = await db.execute(
        select(Holding).where(Holding.portfolio_id == portfolio_id)
    )
    for h in all_holdings.scalars().all():
        h.weight_pct = (h.market_value / portfolio.total_value * 100) if portfolio.total_value > 0 else 0

    await db.flush()
    return holding


@router.get("/{portfolio_id}/holdings", response_model=List[HoldingResponse])
async def list_holdings(
    portfolio_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all holdings for a portfolio."""
    result = await db.execute(
        select(Holding).where(Holding.portfolio_id == portfolio_id)
    )
    return list(result.scalars().all())
