"""Tool: Calculate regulatory capital ratios."""

from __future__ import annotations

from typing import Any

from ..services.capital_calculator import CapitalCalculator

_calculator = CapitalCalculator()


async def handle_calculate_capital(capital_data: dict[str, Any]) -> dict[str, Any]:
    """Calculate Basel III/IV regulatory capital ratios.

    Args:
        capital_data: Balance sheet and capital components including
            common_stock, retained_earnings, goodwill, RWA, etc.

    Returns:
        CET1, Tier 1, Total Capital ratios, leverage ratio,
        buffer requirements, and surplus/deficit analysis.
    """
    result = _calculator.calculate_from_dict(capital_data)
    return {
        "status": "success",
        "capital_ratios": result.to_dict(),
    }


def register(registry: Any) -> None:
    """Register this tool with the registry."""
    registry.register(
        name="calculate_capital",
        description=(
            "Calculate Basel III/IV regulatory capital ratios including CET1, "
            "Tier 1, Total Capital, leverage ratio, and risk-weighted assets. "
            "Evaluates compliance with minimum requirements and buffer requirements "
            "(conservation buffer, countercyclical buffer, G-SIB surcharge, stress capital buffer)."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "capital_data": {
                    "type": "object",
                    "description": "Capital components: common_stock, retained_earnings, aoci, goodwill, intangible_assets, deferred_tax_assets, preferred_stock_at1, subordinated_debt_at1, subordinated_debt_t2, loan_loss_reserves, total_rwa, total_exposure, government_bonds, bank_exposures, mortgage_exposures, corporate_exposures, subprime_exposures, is_gsib, gsib_surcharge_pct, countercyclical_buffer_pct, stress_capital_buffer_pct.",
                },
            },
            "required": ["capital_data"],
        },
        handler=handle_calculate_capital,
    )
