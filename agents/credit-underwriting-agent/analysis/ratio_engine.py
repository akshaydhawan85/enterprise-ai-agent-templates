"""
Credit Underwriting Agent — Financial Ratio Engine
Computes 15+ financial ratios from income statement, balance sheet, and cash flow data.
Includes year-over-year trend analysis.
"""

from __future__ import annotations

from typing import Optional

from models.schemas import (
    FinancialRatios,
    FinancialStatement,
    RatioTrend,
)


def _safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Division that returns default when denominator is zero or near-zero."""
    if abs(denominator) < 0.001:
        return default
    return numerator / denominator


class RatioEngine:
    """Computes financial ratios and trend analysis."""

    def compute_ratios(self, stmt: FinancialStatement) -> FinancialRatios:
        """Compute all financial ratios for a single period."""
        inc = stmt.income_statement
        bal = stmt.balance_sheet
        cf = stmt.cash_flow

        # Liquidity
        current_ratio = _safe_divide(bal.total_current_assets, bal.total_current_liabilities)
        quick_ratio = _safe_divide(
            bal.total_current_assets - bal.inventory, bal.total_current_liabilities
        )
        working_capital = bal.total_current_assets - bal.total_current_liabilities

        # Leverage
        total_debt = bal.short_term_debt + bal.current_portion_ltdp + bal.long_term_debt
        debt_to_equity = _safe_divide(total_debt, bal.total_equity)
        leverage_ratio = _safe_divide(bal.total_liabilities, bal.total_equity)
        debt_to_assets = _safe_divide(bal.total_liabilities, bal.total_assets)

        # Coverage
        interest_coverage = _safe_divide(inc.ebit, inc.interest_expense)
        # DSCR = EBITDA / (Interest + Current Portion of LTD)
        total_debt_service = inc.interest_expense + bal.current_portion_ltdp
        dscr = _safe_divide(inc.ebitda, total_debt_service)

        # Efficiency
        dso = _safe_divide(bal.accounts_receivable, inc.revenue) * 365 if inc.revenue > 0 else 0.0
        inventory_turnover = _safe_divide(inc.cost_of_goods_sold, bal.inventory)
        asset_turnover = _safe_divide(inc.revenue, bal.total_assets)

        # Profitability
        gross_margin = _safe_divide(inc.gross_profit, inc.revenue)
        operating_margin = _safe_divide(inc.ebit, inc.revenue)
        net_margin = _safe_divide(inc.net_income, inc.revenue)
        roe = _safe_divide(inc.net_income, bal.total_equity)
        roa = _safe_divide(inc.net_income, bal.total_assets)
        ebitda_margin = _safe_divide(inc.ebitda, inc.revenue)

        return FinancialRatios(
            fiscal_year=stmt.fiscal_year,
            current_ratio=round(current_ratio, 4),
            quick_ratio=round(quick_ratio, 4),
            working_capital=round(working_capital, 2),
            debt_to_equity=round(debt_to_equity, 4),
            leverage_ratio=round(leverage_ratio, 4),
            debt_to_assets=round(debt_to_assets, 4),
            interest_coverage=round(interest_coverage, 4),
            dscr=round(dscr, 4),
            dso=round(dso, 2),
            inventory_turnover=round(inventory_turnover, 4),
            asset_turnover=round(asset_turnover, 4),
            gross_margin=round(gross_margin, 4),
            operating_margin=round(operating_margin, 4),
            net_margin=round(net_margin, 4),
            roe=round(roe, 4),
            roa=round(roa, 4),
            ebitda_margin=round(ebitda_margin, 4),
        )

    def compute_multi_year(
        self, statements: list[FinancialStatement]
    ) -> list[FinancialRatios]:
        """Compute ratios for multiple years, sorted most recent first."""
        ratios = [self.compute_ratios(stmt) for stmt in statements]
        ratios.sort(key=lambda r: r.fiscal_year, reverse=True)
        return ratios

    def analyze_trends(
        self, ratios_list: list[FinancialRatios]
    ) -> list[RatioTrend]:
        """Analyze year-over-year trends for key ratios."""
        if len(ratios_list) < 2:
            return []

        # Ensure sorted most recent first
        sorted_ratios = sorted(ratios_list, key=lambda r: r.fiscal_year, reverse=True)
        current = sorted_ratios[0]
        prior = sorted_ratios[1]

        key_ratios = [
            ("current_ratio", "Current Ratio", True),
            ("quick_ratio", "Quick Ratio", True),
            ("debt_to_equity", "Debt-to-Equity", False),
            ("interest_coverage", "Interest Coverage", True),
            ("dscr", "DSCR", True),
            ("dso", "Days Sales Outstanding", False),
            ("gross_margin", "Gross Margin", True),
            ("operating_margin", "Operating Margin", True),
            ("net_margin", "Net Margin", True),
            ("roe", "Return on Equity", True),
            ("roa", "Return on Assets", True),
            ("leverage_ratio", "Leverage Ratio", False),
            ("ebitda_margin", "EBITDA Margin", True),
        ]

        trends = []
        for attr_name, display_name, higher_is_better in key_ratios:
            current_val = getattr(current, attr_name, 0.0)
            prior_val = getattr(prior, attr_name, 0.0)

            if abs(prior_val) > 0.001:
                change_pct = ((current_val - prior_val) / abs(prior_val)) * 100
            else:
                change_pct = 0.0

            # Determine trend direction
            if abs(change_pct) < 3.0:
                trend = "stable"
            elif higher_is_better:
                trend = "improving" if change_pct > 0 else "deteriorating"
            else:
                trend = "improving" if change_pct < 0 else "deteriorating"

            # Generate assessment
            assessment = self._assess_trend(display_name, current_val, prior_val, change_pct, trend)

            trends.append(RatioTrend(
                ratio_name=display_name,
                current_value=round(current_val, 4),
                prior_value=round(prior_val, 4),
                change_pct=round(change_pct, 2),
                trend=trend,
                assessment=assessment,
            ))

        return trends

    def _assess_trend(
        self,
        name: str,
        current: float,
        prior: float,
        change_pct: float,
        trend: str,
    ) -> str:
        """Generate a brief narrative assessment for a ratio trend."""
        if trend == "stable":
            return f"{name} remained stable at {current:.2f} (vs {prior:.2f} prior year)."
        elif trend == "improving":
            return (
                f"{name} improved to {current:.2f} from {prior:.2f} "
                f"({change_pct:+.1f}%), a positive indicator."
            )
        else:
            return (
                f"{name} deteriorated to {current:.2f} from {prior:.2f} "
                f"({change_pct:+.1f}%), warranting closer monitoring."
            )


# Singleton instance
ratio_engine = RatioEngine()
