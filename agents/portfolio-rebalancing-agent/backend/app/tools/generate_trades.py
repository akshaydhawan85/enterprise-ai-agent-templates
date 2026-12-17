"""Tool handler: Generate rebalancing trade list."""

from __future__ import annotations

from typing import Any, Dict

from app.services.rebalance_engine import RebalanceEngine, TradeConstraints


async def handle_generate_trades(params: Dict[str, Any]) -> Dict[str, Any]:
    """Generate optimal rebalancing trades for a portfolio."""
    portfolio_id = params.get("portfolio_id", "unknown")
    holdings = params.get("holdings", [])
    targets = params.get("target_allocations", [])
    total_value = params.get("total_value", 0.0)
    cash_balance = params.get("cash_balance", 0.0)
    tax_lots = params.get("tax_lots")
    include_tax = params.get("include_tax_optimization", True)

    constraints = TradeConstraints(
        min_trade_amount=params.get("min_trade_amount", 1000.0),
        max_turnover_pct=params.get("max_turnover_pct", 25.0),
        restricted_securities=params.get("restricted_securities"),
    )

    engine = RebalanceEngine(constraints=constraints)
    result = engine.generate_trades(
        holdings=holdings,
        target_allocations=targets,
        total_value=total_value,
        cash_balance=cash_balance,
        tax_lots=tax_lots if include_tax else None,
    )

    warnings = engine.validate_proposal(result, total_value)

    return {
        "portfolio_id": portfolio_id,
        "trades": [
            {
                "symbol": t.symbol,
                "security_name": t.security_name,
                "asset_class": t.asset_class,
                "side": t.side,
                "quantity": t.quantity,
                "estimated_price": t.estimated_price,
                "estimated_amount": t.estimated_amount,
                "estimated_commission": t.estimated_commission,
                "tax_impact": t.tax_impact,
                "priority": t.priority.value,
                "reason": t.reason,
            }
            for t in result.trades
        ],
        "summary": {
            "total_buy_amount": result.total_buy_amount,
            "total_sell_amount": result.total_sell_amount,
            "net_cash_impact": result.net_cash_impact,
            "total_commissions": result.total_estimated_commissions,
            "total_tax_impact": result.total_tax_impact,
            "turnover_pct": result.estimated_turnover_pct,
            "pre_drift_score": result.pre_trade_drift_score,
            "post_drift_score": result.post_trade_drift_score,
        },
        "skipped_trades": result.skipped_trades,
        "warnings": warnings,
    }
