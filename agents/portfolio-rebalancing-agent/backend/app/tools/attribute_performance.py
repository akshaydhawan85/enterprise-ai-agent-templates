"""Tool handler: Run Brinson performance attribution."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict

from app.services.performance_attributor import PerformanceAttributor


async def handle_attribute_performance(params: Dict[str, Any]) -> Dict[str, Any]:
    """Execute Brinson-Hood-Beebower performance attribution."""
    portfolio_id = params.get("portfolio_id", "unknown")
    period_start_str = params.get("period_start")
    period_end_str = params.get("period_end")

    period_start = date.fromisoformat(period_start_str) if period_start_str else date.today()
    period_end = date.fromisoformat(period_end_str) if period_end_str else date.today()

    portfolio_weights = params.get("portfolio_weights", {})
    benchmark_weights = params.get("benchmark_weights", {})
    portfolio_returns = params.get("portfolio_returns", {})
    benchmark_returns = params.get("benchmark_returns", {})

    attributor = PerformanceAttributor()
    result = attributor.single_period_attribution(
        portfolio_id=portfolio_id,
        period_start=period_start,
        period_end=period_end,
        portfolio_weights=portfolio_weights,
        benchmark_weights=benchmark_weights,
        portfolio_returns=portfolio_returns,
        benchmark_returns=benchmark_returns,
    )

    decomposition = attributor.decompose_active_return(result)
    top_contrib = attributor.top_contributors(result, n=3)
    top_detract = attributor.top_detractors(result, n=3)

    return {
        "portfolio_id": result.portfolio_id,
        "period_start": result.period_start.isoformat(),
        "period_end": result.period_end.isoformat(),
        "portfolio_return": result.portfolio_return,
        "benchmark_return": result.benchmark_return,
        "active_return": result.active_return,
        "total_allocation_effect": result.total_allocation_effect,
        "total_selection_effect": result.total_selection_effect,
        "total_interaction_effect": result.total_interaction_effect,
        "residual": result.residual,
        "decomposition": decomposition,
        "slices": [
            {
                "name": s.name,
                "portfolio_weight": s.portfolio_weight,
                "benchmark_weight": s.benchmark_weight,
                "portfolio_return": s.portfolio_return,
                "benchmark_return": s.benchmark_return,
                "allocation_effect": s.allocation_effect,
                "selection_effect": s.selection_effect,
                "interaction_effect": s.interaction_effect,
                "total_effect": s.total_effect,
            }
            for s in result.slices
        ],
        "top_contributors": [s.name for s in top_contrib],
        "top_detractors": [s.name for s in top_detract],
    }
