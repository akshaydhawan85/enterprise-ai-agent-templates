"""Tool handler: Identify tax-loss harvesting opportunities."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict

from app.services.tax_optimizer import TaxLotInfo, TaxOptimizer


async def handle_harvest_tax_losses(params: Dict[str, Any]) -> Dict[str, Any]:
    """Find tax-loss harvesting opportunities with wash-sale analysis."""
    portfolio_id = params.get("portfolio_id", "unknown")
    max_harvest = params.get("max_harvest_amount")
    lots_raw = params.get("tax_lots", [])
    recent_txns = params.get("recent_transactions", [])
    ytd_gains = params.get("ytd_realized_gains", 0.0)
    ytd_losses = params.get("ytd_realized_losses", 0.0)

    tax_lots = []
    for lot in lots_raw:
        acq = lot.get("acquisition_date")
        if isinstance(acq, str):
            acq = date.fromisoformat(acq)
        tax_lots.append(TaxLotInfo(
            id=lot.get("id", ""),
            symbol=lot.get("symbol", ""),
            acquisition_date=acq or date.today(),
            quantity=lot.get("quantity", 0),
            cost_per_share=lot.get("cost_per_share", 0),
            total_cost=lot.get("total_cost", 0),
            current_price=lot.get("current_price", 0),
            current_value=lot.get("current_value", 0),
            unrealized_gain_loss=lot.get("unrealized_gain_loss", 0),
            is_long_term=lot.get("is_long_term", False),
            is_closed=lot.get("is_closed", False),
        ))

    optimizer = TaxOptimizer()
    summary = optimizer.find_harvest_opportunities(
        portfolio_id=portfolio_id,
        tax_lots=tax_lots,
        recent_transactions=recent_txns,
        ytd_realized_gains=ytd_gains,
        ytd_realized_losses=ytd_losses,
    )

    opportunities = summary.opportunities
    if max_harvest is not None:
        opportunities = optimizer.optimize_harvest_order(opportunities, max_harvest)

    return {
        "portfolio_id": summary.portfolio_id,
        "total_harvestable_losses": summary.total_harvestable_losses,
        "estimated_tax_savings": summary.estimated_tax_savings,
        "ytd_realized_gains": summary.ytd_realized_gains,
        "ytd_realized_losses": summary.ytd_realized_losses,
        "remaining_loss_deduction": summary.remaining_loss_deduction,
        "opportunities": [
            {
                "lot_id": opp.lot.id,
                "symbol": opp.lot.symbol,
                "acquisition_date": opp.lot.acquisition_date.isoformat(),
                "quantity": opp.lot.quantity,
                "cost_per_share": opp.lot.cost_per_share,
                "current_price": opp.lot.current_price,
                "unrealized_loss": opp.lot.unrealized_gain_loss,
                "is_long_term": opp.lot.is_long_term,
                "estimated_tax_savings": opp.estimated_tax_savings,
                "wash_sale_risk": opp.wash_sale_risk,
                "wash_sale_window_end": opp.wash_sale_window_end.isoformat() if opp.wash_sale_window_end else None,
                "substitute_securities": opp.substitute_securities,
            }
            for opp in opportunities
        ],
    }
