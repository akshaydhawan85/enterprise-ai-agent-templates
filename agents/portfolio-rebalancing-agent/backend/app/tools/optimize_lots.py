"""Tool handler: Select optimal tax lots for sale."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict

from app.services.tax_optimizer import TaxLotInfo, TaxOptimizer


async def handle_optimize_lots(params: Dict[str, Any]) -> Dict[str, Any]:
    """Select optimal tax lots for sale using the specified method."""
    portfolio_id = params.get("portfolio_id", "unknown")
    symbol = params.get("symbol", "")
    quantity = params.get("quantity", 0)
    method = params.get("method", "hifo")
    lots_raw = params.get("tax_lots", [])
    ytd_st_gains = params.get("ytd_short_term_gains", 0.0)
    ytd_lt_gains = params.get("ytd_long_term_gains", 0.0)

    lots = []
    for lot in lots_raw:
        acq = lot.get("acquisition_date")
        if isinstance(acq, str):
            acq = date.fromisoformat(acq)
        lots.append(TaxLotInfo(
            id=lot.get("id", ""),
            symbol=lot.get("symbol", symbol),
            acquisition_date=acq or date.today(),
            quantity=lot.get("quantity", 0),
            cost_per_share=lot.get("cost_per_share", 0),
            total_cost=lot.get("total_cost", 0),
            current_price=lot.get("current_price", 0),
            current_value=lot.get("current_value", 0),
            unrealized_gain_loss=lot.get("unrealized_gain_loss", 0),
            is_long_term=lot.get("is_long_term", False),
        ))

    optimizer = TaxOptimizer()

    if method == "fifo":
        selected = optimizer.select_lots_fifo(lots, quantity)
    elif method == "lifo":
        selected = optimizer.select_lots_lifo(lots, quantity)
    elif method == "hifo":
        selected = optimizer.select_lots_hifo(lots, quantity)
    elif method == "tax_rate_opt":
        selected = optimizer.select_lots_tax_optimized(
            lots, quantity, ytd_st_gains, ytd_lt_gains
        )
    else:
        selected = optimizer.select_lots_hifo(lots, quantity)

    total_cost = sum(lot.cost_per_share * qty for lot, qty in selected)
    total_value = sum(lot.current_price * qty for lot, qty in selected)
    total_gain_loss = total_value - total_cost

    return {
        "portfolio_id": portfolio_id,
        "symbol": symbol,
        "quantity_requested": quantity,
        "method": method,
        "selected_lots": [
            {
                "lot_id": lot.id,
                "acquisition_date": lot.acquisition_date.isoformat(),
                "quantity_selected": qty,
                "cost_per_share": lot.cost_per_share,
                "current_price": lot.current_price,
                "gain_loss": round((lot.current_price - lot.cost_per_share) * qty, 2),
                "is_long_term": lot.is_long_term,
                "holding_period": optimizer.classify_holding_period(lot.acquisition_date),
                "days_to_long_term": optimizer.days_to_long_term(lot.acquisition_date),
            }
            for lot, qty in selected
        ],
        "total_cost_basis": round(total_cost, 2),
        "total_current_value": round(total_value, 2),
        "total_gain_loss": round(total_gain_loss, 2),
        "quantity_filled": sum(qty for _, qty in selected),
    }
