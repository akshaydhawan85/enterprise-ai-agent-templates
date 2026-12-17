"""Tax optimisation engine for tax-loss harvesting and lot selection.

Implements wash sale rule compliance (IRC Section 1091), multiple lot
selection methods (HIFO, FIFO, specific ID, tax-rate optimised), and
tax alpha estimation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Substitute security mappings for wash-sale avoidance
# ---------------------------------------------------------------------------
SUBSTITUTE_MAP: Dict[str, List[str]] = {
    "SPY": ["IVV", "VOO", "SPLG"],
    "IVV": ["SPY", "VOO", "SPLG"],
    "VOO": ["SPY", "IVV", "SPLG"],
    "QQQ": ["QQQM", "VGT", "ONEQ"],
    "AGG": ["BND", "SCHZ", "IUSB"],
    "BND": ["AGG", "SCHZ", "IUSB"],
    "EFA": ["IEFA", "VEA", "SPDW"],
    "VEA": ["IEFA", "EFA", "SPDW"],
    "EEM": ["IEMG", "VWO", "SCHE"],
    "VWO": ["IEMG", "EEM", "SCHE"],
    "VTI": ["ITOT", "SPTM", "SCHB"],
    "ITOT": ["VTI", "SPTM", "SCHB"],
    "TLT": ["VGLT", "SPTL", "BLV"],
    "LQD": ["VCIT", "IGIB", "SPIB"],
    "HYG": ["JNK", "USHY", "SHYG"],
    "GLD": ["IAU", "GLDM", "SGOL"],
    "VNQ": ["IYR", "SCHH", "XLRE"],
}


@dataclass
class TaxLotInfo:
    """In-memory representation of a tax lot."""
    id: str
    symbol: str
    acquisition_date: date
    quantity: float
    cost_per_share: float
    total_cost: float
    current_price: float
    current_value: float
    unrealized_gain_loss: float
    is_long_term: bool
    is_closed: bool = False


@dataclass
class HarvestOpportunity:
    """A single tax-loss harvesting opportunity."""
    lot: TaxLotInfo
    estimated_tax_savings: float
    wash_sale_risk: bool
    wash_sale_window_end: Optional[date]
    substitute_securities: List[str]


@dataclass
class HarvestingSummary:
    """Summary of all harvesting opportunities for a portfolio."""
    portfolio_id: str
    total_harvestable_losses: float
    estimated_tax_savings: float
    opportunities: List[HarvestOpportunity]
    ytd_realized_gains: float
    ytd_realized_losses: float
    remaining_loss_deduction: float


class TaxOptimizer:
    """Handles tax-loss harvesting, lot selection, and wash-sale compliance."""

    def __init__(
        self,
        short_term_rate: float = 0.37,
        long_term_rate: float = 0.20,
        annual_loss_deduction_limit: float = 3000.0,
        wash_sale_window_days: int = 30,
    ):
        self.short_term_rate = short_term_rate
        self.long_term_rate = long_term_rate
        self.annual_loss_deduction_limit = annual_loss_deduction_limit
        self.wash_sale_window_days = wash_sale_window_days

    # -------------------------------------------------------------------
    # Tax-loss harvesting
    # -------------------------------------------------------------------

    def find_harvest_opportunities(
        self,
        portfolio_id: str,
        tax_lots: List[TaxLotInfo],
        recent_transactions: Optional[List[Dict[str, Any]]] = None,
        ytd_realized_gains: float = 0.0,
        ytd_realized_losses: float = 0.0,
        reference_date: Optional[date] = None,
    ) -> HarvestingSummary:
        """Identify all tax-loss harvesting opportunities in the portfolio."""
        ref = reference_date or date.today()
        recent_transactions = recent_transactions or []

        candidates = [
            lot for lot in tax_lots
            if not lot.is_closed and lot.unrealized_gain_loss < 0
        ]

        opportunities: List[HarvestOpportunity] = []
        total_losses = 0.0
        total_savings = 0.0

        for lot in candidates:
            wash_risk = self._check_wash_sale_risk(lot, recent_transactions, ref)
            wash_end = ref + timedelta(days=self.wash_sale_window_days) if wash_risk else None
            substitutes = self._get_substitutes(lot.symbol)
            tax_rate = self.long_term_rate if lot.is_long_term else self.short_term_rate
            savings = abs(lot.unrealized_gain_loss) * tax_rate

            opp = HarvestOpportunity(
                lot=lot,
                estimated_tax_savings=round(savings, 2),
                wash_sale_risk=wash_risk,
                wash_sale_window_end=wash_end,
                substitute_securities=substitutes,
            )
            opportunities.append(opp)
            total_losses += abs(lot.unrealized_gain_loss)
            total_savings += savings

        net_gains = ytd_realized_gains - ytd_realized_losses
        remaining_deduction = max(
            0,
            self.annual_loss_deduction_limit - max(0, -net_gains),
        )

        opportunities.sort(key=lambda o: -o.estimated_tax_savings)

        return HarvestingSummary(
            portfolio_id=portfolio_id,
            total_harvestable_losses=round(total_losses, 2),
            estimated_tax_savings=round(total_savings, 2),
            opportunities=opportunities,
            ytd_realized_gains=round(ytd_realized_gains, 2),
            ytd_realized_losses=round(ytd_realized_losses, 2),
            remaining_loss_deduction=round(remaining_deduction, 2),
        )

    def optimize_harvest_order(
        self,
        opportunities: List[HarvestOpportunity],
        max_harvest_amount: Optional[float] = None,
    ) -> List[HarvestOpportunity]:
        """Order and filter opportunities to maximise tax benefit.

        Prioritises:
        1. Short-term losses (higher tax rate 37% vs 20%).
        2. Larger absolute losses.
        3. Opportunities without wash-sale risk.
        """
        scored = []
        for opp in opportunities:
            score = opp.estimated_tax_savings
            if not opp.lot.is_long_term:
                score *= 1.5
            if not opp.wash_sale_risk:
                score *= 1.2
            scored.append((score, opp))

        scored.sort(key=lambda x: -x[0])

        result = []
        running_total = 0.0
        for _, opp in scored:
            if max_harvest_amount and running_total + abs(opp.lot.unrealized_gain_loss) > max_harvest_amount:
                continue
            result.append(opp)
            running_total += abs(opp.lot.unrealized_gain_loss)

        return result

    # -------------------------------------------------------------------
    # Lot selection
    # -------------------------------------------------------------------

    def select_lots_fifo(self, lots: List[TaxLotInfo], quantity_needed: float) -> List[Tuple[TaxLotInfo, float]]:
        """FIFO: sell oldest lots first (default IRS method)."""
        sorted_lots = sorted(lots, key=lambda l: l.acquisition_date)
        return self._select_from_sorted(sorted_lots, quantity_needed)

    def select_lots_lifo(self, lots: List[TaxLotInfo], quantity_needed: float) -> List[Tuple[TaxLotInfo, float]]:
        """LIFO: sell newest lots first."""
        sorted_lots = sorted(lots, key=lambda l: l.acquisition_date, reverse=True)
        return self._select_from_sorted(sorted_lots, quantity_needed)

    def select_lots_hifo(self, lots: List[TaxLotInfo], quantity_needed: float) -> List[Tuple[TaxLotInfo, float]]:
        """HIFO: sell highest cost basis first (maximise loss / minimise gain)."""
        sorted_lots = sorted(lots, key=lambda l: l.cost_per_share, reverse=True)
        return self._select_from_sorted(sorted_lots, quantity_needed)

    def select_lots_tax_optimized(
        self,
        lots: List[TaxLotInfo],
        quantity_needed: float,
        ytd_short_term_gains: float = 0.0,
        ytd_long_term_gains: float = 0.0,
    ) -> List[Tuple[TaxLotInfo, float]]:
        """Tax-rate optimised: prefer lots that offset highest-rate gains."""
        has_st_gains = ytd_short_term_gains > 0
        has_lt_gains = ytd_long_term_gains > 0

        def lot_priority(lot: TaxLotInfo) -> float:
            if lot.unrealized_gain_loss < 0:
                if not lot.is_long_term and has_st_gains:
                    return -abs(lot.unrealized_gain_loss) * self.short_term_rate * 2
                elif lot.is_long_term and has_lt_gains:
                    return -abs(lot.unrealized_gain_loss) * self.long_term_rate * 2
                else:
                    return -abs(lot.unrealized_gain_loss)
            else:
                if lot.is_long_term:
                    return lot.unrealized_gain_loss * self.long_term_rate
                else:
                    return lot.unrealized_gain_loss * self.short_term_rate

        sorted_lots = sorted(lots, key=lot_priority)
        return self._select_from_sorted(sorted_lots, quantity_needed)

    def select_lots_specific(
        self, lots: List[TaxLotInfo], lot_ids: List[str], quantity_needed: float
    ) -> List[Tuple[TaxLotInfo, float]]:
        """Specific identification: sell user-specified lots."""
        lot_map = {lot.id: lot for lot in lots}
        selected = [lot_map[lid] for lid in lot_ids if lid in lot_map]
        return self._select_from_sorted(selected, quantity_needed)

    # -------------------------------------------------------------------
    # Wash sale
    # -------------------------------------------------------------------

    def check_wash_sale_violation(
        self,
        symbol: str,
        sale_date: date,
        recent_purchases: List[Dict[str, Any]],
    ) -> bool:
        """Check if selling a symbol on sale_date would create a wash sale.

        The 61-day window: 30 days before through 30 days after the sale.
        """
        window_start = sale_date - timedelta(days=self.wash_sale_window_days)
        window_end = sale_date + timedelta(days=self.wash_sale_window_days)

        for purchase in recent_purchases:
            if purchase.get("symbol") != symbol:
                continue
            if purchase.get("side") != "buy":
                continue
            pdate = purchase.get("date")
            if isinstance(pdate, str):
                pdate = date.fromisoformat(pdate)
            if window_start <= pdate <= window_end:
                return True

        return False

    def check_cross_account_wash_sale(
        self,
        symbol: str,
        sale_date: date,
        all_account_transactions: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Check for wash sales across all accounts (IRS requirement)."""
        window_start = sale_date - timedelta(days=self.wash_sale_window_days)
        window_end = sale_date + timedelta(days=self.wash_sale_window_days)

        violations = []
        for txn in all_account_transactions:
            if txn.get("symbol") != symbol or txn.get("side") != "buy":
                continue
            pdate = txn.get("date")
            if isinstance(pdate, str):
                pdate = date.fromisoformat(pdate)
            if window_start <= pdate <= window_end:
                violations.append(txn)

        return violations

    def is_substantially_identical(self, symbol_a: str, symbol_b: str) -> bool:
        """Check if two securities are substantially identical for wash-sale purposes.

        This is a simplified heuristic. In practice this requires legal/compliance review.
        """
        subs_a = set(SUBSTITUTE_MAP.get(symbol_a, []))
        subs_b = set(SUBSTITUTE_MAP.get(symbol_b, []))
        if symbol_b in subs_a or symbol_a in subs_b:
            return False
        return symbol_a == symbol_b

    # -------------------------------------------------------------------
    # Tax alpha estimation
    # -------------------------------------------------------------------

    def estimate_tax_alpha(
        self,
        total_value: float,
        ytd_harvested_losses: float,
        estimated_annual_harvest: float,
        blended_tax_rate: float = 0.30,
    ) -> Dict[str, float]:
        """Estimate annualised tax alpha from active tax management."""
        tax_savings = estimated_annual_harvest * blended_tax_rate
        alpha_bps = (tax_savings / total_value * 10000) if total_value > 0 else 0
        return {
            "total_value": round(total_value, 2),
            "ytd_harvested_losses": round(ytd_harvested_losses, 2),
            "estimated_annual_harvest": round(estimated_annual_harvest, 2),
            "estimated_tax_savings": round(tax_savings, 2),
            "tax_alpha_bps": round(alpha_bps, 1),
            "blended_tax_rate": blended_tax_rate,
        }

    # -------------------------------------------------------------------
    # Holding period
    # -------------------------------------------------------------------

    def classify_holding_period(self, acquisition_date: date, reference_date: Optional[date] = None) -> str:
        """Classify a holding as short-term or long-term based on acquisition date."""
        ref = reference_date or date.today()
        holding_days = (ref - acquisition_date).days
        return "long_term" if holding_days >= 365 else "short_term"

    def days_to_long_term(self, acquisition_date: date, reference_date: Optional[date] = None) -> int:
        """Calculate days remaining until a lot qualifies for long-term treatment."""
        ref = reference_date or date.today()
        lt_date = acquisition_date + timedelta(days=365)
        remaining = (lt_date - ref).days
        return max(0, remaining)

    # -------------------------------------------------------------------
    # Private helpers
    # -------------------------------------------------------------------

    def _check_wash_sale_risk(
        self,
        lot: TaxLotInfo,
        recent_transactions: List[Dict[str, Any]],
        reference_date: date,
    ) -> bool:
        """Check if harvesting this lot has wash-sale risk."""
        window_start = reference_date - timedelta(days=self.wash_sale_window_days)
        for txn in recent_transactions:
            if txn.get("symbol") != lot.symbol:
                continue
            if txn.get("side") != "buy":
                continue
            tdate = txn.get("date")
            if isinstance(tdate, str):
                tdate = date.fromisoformat(tdate)
            if tdate >= window_start:
                return True
        return False

    def _get_substitutes(self, symbol: str) -> List[str]:
        """Return substitute securities for wash-sale avoidance."""
        return SUBSTITUTE_MAP.get(symbol, [])

    def _select_from_sorted(
        self, lots: List[TaxLotInfo], quantity_needed: float
    ) -> List[Tuple[TaxLotInfo, float]]:
        """Select from a pre-sorted list of lots up to quantity_needed."""
        selected: List[Tuple[TaxLotInfo, float]] = []
        remaining = quantity_needed
        for lot in lots:
            if remaining <= 0:
                break
            if lot.is_closed:
                continue
            take = min(lot.quantity, remaining)
            selected.append((lot, take))
            remaining -= take
        return selected
