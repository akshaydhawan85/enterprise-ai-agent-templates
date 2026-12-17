"""Brinson-Hood-Beebower performance attribution engine.

Decomposes active return into allocation, selection, and interaction
effects at the asset-class, sector, and geography level.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class AttributionSlice:
    """Attribution for a single asset class / sector."""
    name: str
    portfolio_weight: float
    benchmark_weight: float
    portfolio_return: float
    benchmark_return: float
    allocation_effect: float
    selection_effect: float
    interaction_effect: float
    total_effect: float


@dataclass
class AttributionResult:
    """Complete attribution result."""
    portfolio_id: str
    period_start: date
    period_end: date
    portfolio_return: float
    benchmark_return: float
    active_return: float
    total_allocation_effect: float
    total_selection_effect: float
    total_interaction_effect: float
    slices: List[AttributionSlice]
    residual: float = 0.0


class PerformanceAttributor:
    """Implements Brinson-Hood-Beebower attribution methodology."""

    def __init__(self):
        pass

    # -------------------------------------------------------------------
    # BHB single-period attribution
    # -------------------------------------------------------------------

    def single_period_attribution(
        self,
        portfolio_id: str,
        period_start: date,
        period_end: date,
        portfolio_weights: Dict[str, float],
        benchmark_weights: Dict[str, float],
        portfolio_returns: Dict[str, float],
        benchmark_returns: Dict[str, float],
    ) -> AttributionResult:
        """Run single-period BHB attribution.

        Allocation: (w_p,i - w_b,i) * (R_b,i - R_b_total)
        Selection:  w_b,i * (R_p,i - R_b,i)
        Interaction: (w_p,i - w_b,i) * (R_p,i - R_b,i)
        """
        all_classes = set(list(portfolio_weights.keys()) + list(benchmark_weights.keys()))

        total_benchmark_return = sum(
            benchmark_weights.get(c, 0) / 100 * benchmark_returns.get(c, 0)
            for c in all_classes
        )
        total_portfolio_return = sum(
            portfolio_weights.get(c, 0) / 100 * portfolio_returns.get(c, 0)
            for c in all_classes
        )

        slices: List[AttributionSlice] = []
        total_alloc = 0.0
        total_sel = 0.0
        total_inter = 0.0

        for c in sorted(all_classes):
            wp = portfolio_weights.get(c, 0) / 100
            wb = benchmark_weights.get(c, 0) / 100
            rp = portfolio_returns.get(c, 0)
            rb = benchmark_returns.get(c, 0)

            alloc = (wp - wb) * (rb - total_benchmark_return)
            sel = wb * (rp - rb)
            inter = (wp - wb) * (rp - rb)
            total = alloc + sel + inter

            slices.append(AttributionSlice(
                name=c,
                portfolio_weight=round(wp * 100, 4),
                benchmark_weight=round(wb * 100, 4),
                portfolio_return=round(rp, 6),
                benchmark_return=round(rb, 6),
                allocation_effect=round(alloc, 6),
                selection_effect=round(sel, 6),
                interaction_effect=round(inter, 6),
                total_effect=round(total, 6),
            ))

            total_alloc += alloc
            total_sel += sel
            total_inter += inter

        active_return = total_portfolio_return - total_benchmark_return
        residual = active_return - (total_alloc + total_sel + total_inter)

        return AttributionResult(
            portfolio_id=portfolio_id,
            period_start=period_start,
            period_end=period_end,
            portfolio_return=round(total_portfolio_return, 6),
            benchmark_return=round(total_benchmark_return, 6),
            active_return=round(active_return, 6),
            total_allocation_effect=round(total_alloc, 6),
            total_selection_effect=round(total_sel, 6),
            total_interaction_effect=round(total_inter, 6),
            slices=slices,
            residual=round(residual, 8),
        )

    # -------------------------------------------------------------------
    # Multi-period linking (Carino method)
    # -------------------------------------------------------------------

    def multi_period_attribution(
        self,
        portfolio_id: str,
        period_results: List[AttributionResult],
    ) -> AttributionResult:
        """Link multiple single-period attributions using geometric linking.

        Uses the Carino smoothing algorithm for multi-period linking.
        """
        if not period_results:
            return AttributionResult(
                portfolio_id=portfolio_id,
                period_start=date.today(),
                period_end=date.today(),
                portfolio_return=0,
                benchmark_return=0,
                active_return=0,
                total_allocation_effect=0,
                total_selection_effect=0,
                total_interaction_effect=0,
                slices=[],
            )

        if len(period_results) == 1:
            return period_results[0]

        cum_port = 1.0
        cum_bench = 1.0
        for pr in period_results:
            cum_port *= (1 + pr.portfolio_return)
            cum_bench *= (1 + pr.benchmark_return)

        total_port_return = cum_port - 1
        total_bench_return = cum_bench - 1
        total_active = total_port_return - total_bench_return

        all_classes: set = set()
        for pr in period_results:
            for s in pr.slices:
                all_classes.add(s.name)

        linked_slices: List[AttributionSlice] = []
        total_alloc = 0.0
        total_sel = 0.0
        total_inter = 0.0

        for c in sorted(all_classes):
            alloc_sum = 0.0
            sel_sum = 0.0
            inter_sum = 0.0
            cum = 1.0
            wp_avg = 0.0
            wb_avg = 0.0
            rp_avg = 0.0
            rb_avg = 0.0

            for pr in period_results:
                slice_data = next((s for s in pr.slices if s.name == c), None)
                if slice_data is None:
                    continue

                scale = self._carino_factor(pr.portfolio_return, pr.benchmark_return) * cum
                alloc_sum += slice_data.allocation_effect * scale
                sel_sum += slice_data.selection_effect * scale
                inter_sum += slice_data.interaction_effect * scale
                cum *= (1 + pr.portfolio_return)

                wp_avg += slice_data.portfolio_weight
                wb_avg += slice_data.benchmark_weight
                rp_avg += slice_data.portfolio_return
                rb_avg += slice_data.benchmark_return

            n = len(period_results)
            total_effect = alloc_sum + sel_sum + inter_sum

            linked_slices.append(AttributionSlice(
                name=c,
                portfolio_weight=round(wp_avg / n, 4) if n > 0 else 0,
                benchmark_weight=round(wb_avg / n, 4) if n > 0 else 0,
                portfolio_return=round(rp_avg / n, 6) if n > 0 else 0,
                benchmark_return=round(rb_avg / n, 6) if n > 0 else 0,
                allocation_effect=round(alloc_sum, 6),
                selection_effect=round(sel_sum, 6),
                interaction_effect=round(inter_sum, 6),
                total_effect=round(total_effect, 6),
            ))

            total_alloc += alloc_sum
            total_sel += sel_sum
            total_inter += inter_sum

        return AttributionResult(
            portfolio_id=portfolio_id,
            period_start=period_results[0].period_start,
            period_end=period_results[-1].period_end,
            portfolio_return=round(total_port_return, 6),
            benchmark_return=round(total_bench_return, 6),
            active_return=round(total_active, 6),
            total_allocation_effect=round(total_alloc, 6),
            total_selection_effect=round(total_sel, 6),
            total_interaction_effect=round(total_inter, 6),
            slices=linked_slices,
            residual=round(total_active - (total_alloc + total_sel + total_inter), 8),
        )

    # -------------------------------------------------------------------
    # Sector and geography attribution
    # -------------------------------------------------------------------

    def sector_attribution(
        self,
        portfolio_id: str,
        period_start: date,
        period_end: date,
        holdings: List[Dict[str, Any]],
        benchmark_holdings: List[Dict[str, Any]],
        total_portfolio_value: float,
        total_benchmark_value: float,
    ) -> AttributionResult:
        """Perform BHB attribution at the sector level."""
        port_sector_weights, port_sector_returns = self._aggregate_by_field(
            holdings, "sector", total_portfolio_value
        )
        bench_sector_weights, bench_sector_returns = self._aggregate_by_field(
            benchmark_holdings, "sector", total_benchmark_value
        )
        return self.single_period_attribution(
            portfolio_id, period_start, period_end,
            port_sector_weights, bench_sector_weights,
            port_sector_returns, bench_sector_returns,
        )

    def geography_attribution(
        self,
        portfolio_id: str,
        period_start: date,
        period_end: date,
        holdings: List[Dict[str, Any]],
        benchmark_holdings: List[Dict[str, Any]],
        total_portfolio_value: float,
        total_benchmark_value: float,
    ) -> AttributionResult:
        """Perform BHB attribution at the geography/country level."""
        port_geo_weights, port_geo_returns = self._aggregate_by_field(
            holdings, "country", total_portfolio_value
        )
        bench_geo_weights, bench_geo_returns = self._aggregate_by_field(
            benchmark_holdings, "country", total_benchmark_value
        )
        return self.single_period_attribution(
            portfolio_id, period_start, period_end,
            port_geo_weights, bench_geo_weights,
            port_geo_returns, bench_geo_returns,
        )

    # -------------------------------------------------------------------
    # Utilities
    # -------------------------------------------------------------------

    def decompose_active_return(
        self, result: AttributionResult
    ) -> Dict[str, float]:
        """Decompose active return into its components."""
        return {
            "active_return": result.active_return,
            "allocation_effect": result.total_allocation_effect,
            "selection_effect": result.total_selection_effect,
            "interaction_effect": result.total_interaction_effect,
            "residual": result.residual,
            "sum_of_effects": round(
                result.total_allocation_effect
                + result.total_selection_effect
                + result.total_interaction_effect,
                6,
            ),
        }

    def top_contributors(
        self, result: AttributionResult, n: int = 5
    ) -> List[AttributionSlice]:
        """Return the top N contributors to active return."""
        return sorted(result.slices, key=lambda s: -s.total_effect)[:n]

    def top_detractors(
        self, result: AttributionResult, n: int = 5
    ) -> List[AttributionSlice]:
        """Return the top N detractors from active return."""
        return sorted(result.slices, key=lambda s: s.total_effect)[:n]

    # -------------------------------------------------------------------
    # Private helpers
    # -------------------------------------------------------------------

    def _carino_factor(self, portfolio_return: float, benchmark_return: float) -> float:
        """Carino smoothing factor for multi-period linking."""
        if abs(portfolio_return - benchmark_return) < 1e-10:
            return 1.0
        import math
        if portfolio_return <= -1 or benchmark_return <= -1:
            return 1.0
        lp = math.log(1 + portfolio_return) if portfolio_return > -1 else 0
        lb = math.log(1 + benchmark_return) if benchmark_return > -1 else 0
        if abs(lp - lb) < 1e-10:
            return 1.0
        return (lp - lb) / (portfolio_return - benchmark_return) if abs(portfolio_return - benchmark_return) > 1e-10 else 1.0

    def _aggregate_by_field(
        self,
        holdings: List[Dict[str, Any]],
        field_name: str,
        total_value: float,
    ) -> Tuple[Dict[str, float], Dict[str, float]]:
        """Aggregate holdings into weights and returns by a grouping field."""
        groups: Dict[str, Dict[str, float]] = {}
        for h in holdings:
            key = h.get(field_name, "unknown")
            if key not in groups:
                groups[key] = {"market_value": 0.0, "return_contribution": 0.0}
            groups[key]["market_value"] += h.get("market_value", 0)
            groups[key]["return_contribution"] += h.get("period_return", 0) * h.get("market_value", 0)

        weights: Dict[str, float] = {}
        returns: Dict[str, float] = {}
        for key, data in groups.items():
            w = data["market_value"] / total_value * 100 if total_value > 0 else 0
            r = data["return_contribution"] / data["market_value"] if data["market_value"] > 0 else 0
            weights[key] = round(w, 4)
            returns[key] = round(r, 6)

        return weights, returns
