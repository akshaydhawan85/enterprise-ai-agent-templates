"""Risk analytics endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import get_current_user
from app.database import get_db
from app.models import Portfolio, User
from app.schemas import RiskMetrics, ScenarioRequest, ScenarioResult
from app.services.risk_calculator import RiskCalculator
from app.tools.model_scenario import handle_model_scenario

router = APIRouter(prefix="/risk", tags=["risk"])


@router.get("/metrics/{portfolio_id}", response_model=RiskMetrics)
async def get_risk_metrics(
    portfolio_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Calculate risk metrics for a portfolio.

    In production this would fetch historical price data. Here we use
    synthetic data based on holdings for demonstration.
    """
    result = await db.execute(
        select(Portfolio)
        .options(selectinload(Portfolio.holdings))
        .where(Portfolio.id == portfolio_id)
    )
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    import math
    import random
    random.seed(42)
    days = 252
    prices = [portfolio.total_value]
    for _ in range(days):
        daily_ret = random.gauss(0.0003, 0.01)
        prices.append(prices[-1] * (1 + daily_ret))

    bench_prices = [portfolio.total_value]
    for _ in range(days):
        daily_ret = random.gauss(0.0003, 0.009)
        bench_prices.append(bench_prices[-1] * (1 + daily_ret))

    calculator = RiskCalculator()
    risk_result = calculator.calculate_all(
        portfolio_id=portfolio_id,
        portfolio_value=portfolio.total_value,
        portfolio_prices=prices,
        benchmark_prices=bench_prices,
    )

    from datetime import datetime
    return RiskMetrics(
        portfolio_id=risk_result.portfolio_id,
        total_value=risk_result.total_value,
        var_95_1day=risk_result.var_95_1day,
        var_99_1day=risk_result.var_99_1day,
        var_95_10day=risk_result.var_95_10day,
        var_99_10day=risk_result.var_99_10day,
        sharpe_ratio=risk_result.sharpe_ratio,
        sortino_ratio=risk_result.sortino_ratio,
        beta=risk_result.beta,
        tracking_error=risk_result.tracking_error,
        information_ratio=risk_result.information_ratio,
        max_drawdown=risk_result.max_drawdown,
        annualized_return=risk_result.annualized_return,
        annualized_volatility=risk_result.annualized_volatility,
        correlation_matrix=risk_result.correlation_matrix,
        calculated_at=datetime.utcnow(),
    )


@router.post("/scenario", response_model=ScenarioResult)
async def run_scenario(
    request: ScenarioRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Run a what-if scenario analysis."""
    result = await db.execute(
        select(Portfolio)
        .options(selectinload(Portfolio.holdings))
        .where(Portfolio.id == request.portfolio_id)
    )
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    holdings_data = [
        {
            "symbol": h.symbol,
            "asset_class": h.asset_class.value,
            "sector": h.sector,
            "market_value": h.market_value,
        }
        for h in portfolio.holdings
    ]

    scenario_result = await handle_model_scenario({
        "portfolio_id": request.portfolio_id,
        "scenario_type": request.scenario_type,
        "parameters": request.parameters,
        "holdings": holdings_data,
        "total_value": portfolio.total_value,
    })

    return ScenarioResult(
        portfolio_id=scenario_result["portfolio_id"],
        scenario_type=scenario_result["scenario_type"],
        parameters=scenario_result["parameters"],
        current_value=scenario_result["current_value"],
        projected_value=scenario_result["projected_value"],
        projected_change_pct=scenario_result["projected_change_pct"],
        impact_by_holding=scenario_result["impact_by_holding"],
    )
