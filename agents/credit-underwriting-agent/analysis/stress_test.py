"""
Credit Underwriting Agent — Stress Testing Engine
Runs scenario analysis: revenue decline (-10%, -20%, -30%) and rate shock (+200bps, +400bps).
Evaluates DSCR impact under each scenario.
"""

from __future__ import annotations

from typing import Optional

from config import settings
from models.schemas import (
    FinancialStatement,
    StressScenario,
    StressTestResult,
)


class StressTestEngine:
    """Stress testing for credit underwriting.

    Evaluates borrower resilience under adverse scenarios:
    1. Revenue decline: -10%, -20%, -30%
    2. Interest rate shock: +200bps, +400bps
    3. Combination scenarios
    """

    def __init__(
        self,
        min_dscr: float = 1.0,
        revenue_scenarios: Optional[list[float]] = None,
        rate_scenarios: Optional[list[int]] = None,
    ):
        self.min_dscr = min_dscr
        self.revenue_scenarios = revenue_scenarios or settings.stress_revenue_decline_scenarios
        self.rate_scenarios = rate_scenarios or settings.stress_rate_shock_bps

    def run(
        self,
        application_id: str,
        latest_statement: FinancialStatement,
        proposed_rate: float = 0.065,
        proposed_amount: float = 0.0,
        proposed_term_months: int = 60,
    ) -> StressTestResult:
        """Run all stress test scenarios against the latest financial data."""
        inc = latest_statement.income_statement
        bal = latest_statement.balance_sheet

        # Base case
        base_ebitda = inc.ebitda
        base_interest = inc.interest_expense
        base_debt_service = base_interest + bal.current_portion_ltdp
        if base_debt_service <= 0:
            base_debt_service = max(1.0, base_interest)
        base_dscr = base_ebitda / base_debt_service if base_debt_service > 0 else 0.0

        # Include proposed new debt service
        if proposed_amount > 0 and proposed_term_months > 0:
            annual_new_payment = (proposed_amount / (proposed_term_months / 12))
            new_interest = proposed_amount * proposed_rate
            new_debt_service = annual_new_payment + new_interest
            total_debt_service = base_debt_service + new_debt_service
            base_dscr = base_ebitda / total_debt_service if total_debt_service > 0 else 0.0
        else:
            total_debt_service = base_debt_service
            new_interest = 0.0

        scenarios: list[StressScenario] = []

        # Revenue decline scenarios
        for decline in self.revenue_scenarios:
            stressed_revenue = inc.revenue * (1 + decline)
            # EBITDA drops proportionally (operating leverage)
            # Assume variable costs ~60% of revenue decline, fixed costs remain
            variable_cost_reduction = abs(decline) * inc.cost_of_goods_sold * 0.6
            stressed_ebitda = base_ebitda + (inc.revenue * decline) + variable_cost_reduction

            stressed_dscr = stressed_ebitda / total_debt_service if total_debt_service > 0 else 0.0

            pct_label = f"{int(abs(decline) * 100)}%"
            scenarios.append(StressScenario(
                scenario_name=f"Revenue Decline {pct_label}",
                scenario_type="revenue_decline",
                parameter=decline,
                stressed_revenue=round(stressed_revenue, 2),
                stressed_ebitda=round(stressed_ebitda, 2),
                stressed_dscr=round(stressed_dscr, 4),
                passes_minimum_dscr=stressed_dscr >= self.min_dscr,
                impact_summary=self._revenue_impact_summary(
                    pct_label, base_dscr, stressed_dscr, stressed_ebitda
                ),
            ))

        # Interest rate shock scenarios
        for bps in self.rate_scenarios:
            rate_increase = bps / 10000
            # Additional interest on total floating-rate debt (estimate: 50% of outstanding)
            floating_debt = (bal.long_term_debt + bal.short_term_debt) * 0.5 + proposed_amount
            additional_interest = floating_debt * rate_increase
            stressed_interest = base_interest + new_interest + additional_interest
            stressed_debt_service = total_debt_service + additional_interest

            stressed_dscr = base_ebitda / stressed_debt_service if stressed_debt_service > 0 else 0.0

            scenarios.append(StressScenario(
                scenario_name=f"Rate Shock +{bps}bps",
                scenario_type="rate_shock",
                parameter=float(bps),
                stressed_interest_expense=round(stressed_interest, 2),
                stressed_dscr=round(stressed_dscr, 4),
                passes_minimum_dscr=stressed_dscr >= self.min_dscr,
                impact_summary=self._rate_impact_summary(
                    bps, base_dscr, stressed_dscr, additional_interest
                ),
            ))

        # Combined worst-case: max revenue decline + max rate shock
        worst_decline = min(self.revenue_scenarios)
        worst_bps = max(self.rate_scenarios)
        combined_revenue = inc.revenue * (1 + worst_decline)
        variable_cost_reduction_worst = abs(worst_decline) * inc.cost_of_goods_sold * 0.6
        combined_ebitda = base_ebitda + (inc.revenue * worst_decline) + variable_cost_reduction_worst
        combined_additional_interest = floating_debt * (worst_bps / 10000)
        combined_debt_service = total_debt_service + combined_additional_interest
        combined_dscr = combined_ebitda / combined_debt_service if combined_debt_service > 0 else 0.0

        scenarios.append(StressScenario(
            scenario_name=f"Combined: {int(abs(worst_decline)*100)}% Revenue Decline + {worst_bps}bps Rate Shock",
            scenario_type="combined",
            parameter=worst_decline,
            stressed_revenue=round(combined_revenue, 2),
            stressed_ebitda=round(combined_ebitda, 2),
            stressed_interest_expense=round(base_interest + new_interest + combined_additional_interest, 2),
            stressed_dscr=round(combined_dscr, 4),
            passes_minimum_dscr=combined_dscr >= self.min_dscr,
            impact_summary=self._combined_impact_summary(
                worst_decline, worst_bps, base_dscr, combined_dscr
            ),
        ))

        # Worst case DSCR across all scenarios
        all_dscrs = [s.stressed_dscr for s in scenarios]
        worst_dscr = min(all_dscrs) if all_dscrs else base_dscr
        passes_all = all(s.passes_minimum_dscr for s in scenarios)

        overall = self._overall_assessment(base_dscr, worst_dscr, passes_all, scenarios)

        return StressTestResult(
            application_id=application_id,
            base_case_dscr=round(base_dscr, 4),
            scenarios=scenarios,
            worst_case_dscr=round(worst_dscr, 4),
            passes_all_scenarios=passes_all,
            overall_assessment=overall,
        )

    def _revenue_impact_summary(
        self, pct: str, base_dscr: float, stressed_dscr: float, stressed_ebitda: float
    ) -> str:
        if stressed_dscr >= 1.25:
            return (
                f"Under a {pct} revenue decline, DSCR drops from {base_dscr:.2f}x to {stressed_dscr:.2f}x. "
                f"Borrower maintains adequate debt service coverage."
            )
        elif stressed_dscr >= 1.0:
            return (
                f"Under a {pct} revenue decline, DSCR drops to {stressed_dscr:.2f}x — tight but "
                f"still covering debt service. Monitor closely."
            )
        else:
            return (
                f"CONCERN: Under a {pct} revenue decline, DSCR drops to {stressed_dscr:.2f}x. "
                f"Borrower would be unable to fully service debt obligations."
            )

    def _rate_impact_summary(
        self, bps: int, base_dscr: float, stressed_dscr: float, additional_interest: float
    ) -> str:
        if stressed_dscr >= 1.25:
            return (
                f"A +{bps}bps rate shock adds ${additional_interest:,.0f} in annual interest. "
                f"DSCR: {stressed_dscr:.2f}x — manageable impact."
            )
        elif stressed_dscr >= 1.0:
            return (
                f"A +{bps}bps rate shock adds ${additional_interest:,.0f} in annual interest. "
                f"DSCR: {stressed_dscr:.2f}x — limited cushion remaining."
            )
        else:
            return (
                f"CONCERN: A +{bps}bps rate shock pushes DSCR to {stressed_dscr:.2f}x. "
                f"Recommend fixed-rate structure or interest rate hedge."
            )

    def _combined_impact_summary(
        self, decline: float, bps: int, base_dscr: float, combined_dscr: float
    ) -> str:
        pct = int(abs(decline) * 100)
        if combined_dscr >= 1.0:
            return (
                f"Even under the most adverse combined scenario ({pct}% revenue decline + {bps}bps rate shock), "
                f"DSCR remains at {combined_dscr:.2f}x. Strong resilience."
            )
        else:
            return (
                f"CRITICAL: Combined stress ({pct}% revenue decline + {bps}bps rate shock) "
                f"pushes DSCR to {combined_dscr:.2f}x. Significant default risk under severe stress."
            )

    def _overall_assessment(
        self,
        base_dscr: float,
        worst_dscr: float,
        passes_all: bool,
        scenarios: list[StressScenario],
    ) -> str:
        failed = [s for s in scenarios if not s.passes_minimum_dscr]
        total = len(scenarios)

        if passes_all:
            return (
                f"PASS: Borrower withstands all {total} stress scenarios. "
                f"Base DSCR: {base_dscr:.2f}x, worst-case: {worst_dscr:.2f}x. "
                f"Adequate cushion maintained under adverse conditions."
            )
        elif len(failed) <= 1:
            return (
                f"MARGINAL PASS: Borrower passes {total - len(failed)}/{total} scenarios. "
                f"Base DSCR: {base_dscr:.2f}x, worst-case: {worst_dscr:.2f}x. "
                f"Failed: {', '.join(s.scenario_name for s in failed)}. "
                f"Consider enhanced covenants or collateral."
            )
        else:
            return (
                f"FAIL: Borrower fails {len(failed)}/{total} stress scenarios. "
                f"Base DSCR: {base_dscr:.2f}x, worst-case: {worst_dscr:.2f}x. "
                f"Significant vulnerability to adverse conditions. "
                f"Recommend decline or substantial restructuring."
            )


# Singleton instance
stress_test_engine = StressTestEngine()
