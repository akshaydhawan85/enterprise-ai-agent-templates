"""Tool handler: Analyse portfolio drift from target allocation."""

from __future__ import annotations

from typing import Any, Dict

from app.services.drift_analyzer import AllocationSlice, DriftAnalyzer


async def handle_analyze_drift(params: Dict[str, Any]) -> Dict[str, Any]:
    """Calculate drift for a portfolio and return structured results.

    In production this would load data from the database. Here we accept
    inline data in params for testability and also support portfolio_id lookup.
    """
    portfolio_id = params.get("portfolio_id", "unknown")
    total_value = params.get("total_value", 0.0)
    threshold = params.get("drift_threshold_pct", 5.0)

    allocations_raw = params.get("allocations", [])
    allocations = []
    for a in allocations_raw:
        target = a.get("target_weight", 0.0)
        allocations.append(AllocationSlice(
            name=a.get("name", "unknown"),
            level=a.get("level", "asset_class"),
            current_weight=a.get("current_weight", 0.0),
            target_weight=target,
            lower_band=a.get("lower_band", max(0, target - threshold)),
            upper_band=a.get("upper_band", target + threshold),
            market_value=a.get("market_value", 0.0),
        ))

    analyzer = DriftAnalyzer(default_threshold_pct=threshold)
    report = analyzer.analyze_portfolio(portfolio_id, total_value, allocations)

    return {
        "portfolio_id": report.portfolio_id,
        "total_value": report.total_value,
        "max_absolute_drift": report.max_absolute_drift,
        "max_relative_drift": report.max_relative_drift,
        "urgency_score": report.urgency_score,
        "requires_rebalance": report.requires_rebalance,
        "trigger_reason": report.trigger_reason,
        "drift_items": [
            {
                "name": d.name,
                "level": d.level,
                "current_weight": d.current_weight,
                "target_weight": d.target_weight,
                "absolute_drift": d.absolute_drift,
                "relative_drift": d.relative_drift,
                "direction": d.direction,
                "is_over_threshold": d.is_over_threshold,
                "breach_amount": d.breach_amount,
            }
            for d in report.drift_items
        ],
    }
