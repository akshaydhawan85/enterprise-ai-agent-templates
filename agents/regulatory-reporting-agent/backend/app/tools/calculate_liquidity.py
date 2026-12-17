"""Tool: Calculate LCR and NSFR liquidity ratios."""

from __future__ import annotations

from typing import Any

from ..services.liquidity_analyzer import LiquidityAnalyzer

_analyzer = LiquidityAnalyzer()


async def handle_calculate_liquidity(liquidity_data: dict[str, Any]) -> dict[str, Any]:
    """Calculate LCR and NSFR from liquidity data.

    Args:
        liquidity_data: HQLA components, cash flow data, and funding sources.

    Returns:
        LCR ratio, NSFR ratio, HQLA breakdown, and compliance status.
    """
    result = _analyzer.calculate_from_dict(liquidity_data)
    return {
        "status": "success",
        "liquidity_metrics": result,
    }


def register(registry: Any) -> None:
    """Register this tool with the registry."""
    registry.register(
        name="calculate_liquidity",
        description=(
            "Calculate Liquidity Coverage Ratio (LCR) and Net Stable Funding Ratio (NSFR). "
            "Classifies HQLA by level (1, 2A, 2B) with appropriate haircuts and caps, "
            "calculates stressed cash outflows and inflows, and evaluates compliance "
            "with the 100% minimum requirement."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "liquidity_data": {
                    "type": "object",
                    "description": "Liquidity components: cash, central_bank_reserves, government_bonds, gse_bonds, aa_corporate_bonds, bbb_corporate_bonds, public_equities, rmbs, retail_stable_deposits, retail_less_stable_deposits, wholesale_operational, wholesale_non_operational, committed_facilities_drawdown, other_outflows, maturing_secured_lending, maturing_unsecured_receivables, other_inflows, capital_nsfr, stable_retail_deposits_nsfr, less_stable_retail_deposits_nsfr, wholesale_funding_gt1yr, wholesale_funding_lt1yr, gov_bonds_lt1yr, unencumbered_equities, residential_mortgages, corporate_loans, other_assets_nsfr, off_balance_sheet_nsfr.",
                },
            },
            "required": ["liquidity_data"],
        },
        handler=handle_calculate_liquidity,
    )
