"""Tool handler: Calculate portfolio risk metrics."""

from __future__ import annotations

from typing import Any, Dict

from app.services.risk_calculator import RiskCalculator


async def handle_calculate_risk(params: Dict[str, Any]) -> Dict[str, Any]:
    """Calculate VaR, Sharpe, beta, drawdown, and correlation metrics."""
    portfolio_id = params.get("portfolio_id", "unknown")
    portfolio_value = params.get("total_value", 0.0)
    portfolio_prices = params.get("portfolio_prices", [])
    benchmark_prices = params.get("benchmark_prices")
    returns_by_asset = params.get("returns_by_asset")
    risk_free_rate = params.get("risk_free_rate", 0.05)

    calculator = RiskCalculator(risk_free_rate=risk_free_rate)
    result = calculator.calculate_all(
        portfolio_id=portfolio_id,
        portfolio_value=portfolio_value,
        portfolio_prices=portfolio_prices,
        benchmark_prices=benchmark_prices,
        returns_by_asset=returns_by_asset,
    )

    return {
        "portfolio_id": result.portfolio_id,
        "total_value": result.total_value,
        "var_95_1day": result.var_95_1day,
        "var_99_1day": result.var_99_1day,
        "var_95_10day": result.var_95_10day,
        "var_99_10day": result.var_99_10day,
        "sharpe_ratio": result.sharpe_ratio,
        "sortino_ratio": result.sortino_ratio,
        "beta": result.beta,
        "tracking_error": result.tracking_error,
        "information_ratio": result.information_ratio,
        "max_drawdown": result.max_drawdown,
        "annualized_return": result.annualized_return,
        "annualized_volatility": result.annualized_volatility,
        "correlation_matrix": result.correlation_matrix,
        "calculated_at": result.calculated_at.isoformat(),
    }
