"""Rebalancing engine that generates optimal trade lists.

Minimises tracking error, tax impact, and trading costs while respecting
constraints such as minimum trade size, round lots, max turnover, and
sector neutrality.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class TradePriority(int, Enum):
    COMPLIANCE_VIOLATION = 1
    LARGE_DRIFT = 2
    MODERATE_DRIFT = 3
    MINOR_DRIFT = 4
    CASH_OPTIMISATION = 5


@dataclass
class TradeConstraints:
    """Constraints governing trade generation."""
    min_trade_amount: float = 1000.0
    round_lot_size: int = 100
    prefer_round_lots: bool = True
    max_turnover_pct: float = 25.0
    maintain_sector_neutrality: bool = False
    esg_tilt: Optional[Dict[str, float]] = None
    restricted_securities: Optional[List[str]] = None
    max_single_trade_pct: float = 10.0


@dataclass
class TradeProposal:
    """A single proposed trade."""
    symbol: str
    security_name: str
    asset_class: str
    side: str  # "buy" | "sell"
    quantity: float
    estimated_price: float
    estimated_amount: float
    estimated_commission: float
    tax_impact: float
    priority: TradePriority
    reason: str
    lot_ids: List[str] = field(default_factory=list)


@dataclass
class RebalanceResult:
    """Complete rebalancing proposal output."""
    trades: List[TradeProposal]
    total_buy_amount: float
    total_sell_amount: float
    net_cash_impact: float
    total_estimated_commissions: float
    total_tax_impact: float
    estimated_turnover_pct: float
    pre_trade_drift_score: float
    post_trade_drift_score: float
    skipped_trades: List[Dict[str, Any]]


class RebalanceEngine:
    """Generates optimal rebalancing trade proposals."""

    def __init__(
        self,
        constraints: Optional[TradeConstraints] = None,
        commission_rate: float = 0.001,  # 10bps
    ):
        self.constraints = constraints or TradeConstraints()
        self.commission_rate = commission_rate

    def generate_trades(
        self,
        holdings: List[Dict[str, Any]],
        target_allocations: List[Dict[str, Any]],
        total_value: float,
        cash_balance: float = 0.0,
        tax_lots: Optional[List[Dict[str, Any]]] = None,
        drift_items: Optional[List[Dict[str, Any]]] = None,
    ) -> RebalanceResult:
        """Generate the optimal set of rebalancing trades.

        Algorithm:
        1. Calculate desired changes per asset class / security.
        2. Filter out trades below minimum threshold.
        3. Apply round-lot preference.
        4. Order by priority (compliance > large drift > minor).
        5. Enforce turnover cap.
        6. Calculate tax impact for sells.
        """
        desired_changes = self._calculate_desired_changes(
            holdings, target_allocations, total_value
        )

        raw_trades = self._build_raw_trades(desired_changes, holdings, total_value)

        if tax_lots:
            raw_trades = self._apply_tax_awareness(raw_trades, tax_lots)

        filtered_trades = self._filter_below_minimum(raw_trades)

        if self.constraints.prefer_round_lots:
            filtered_trades = self._apply_round_lots(filtered_trades)

        prioritised = self._assign_priorities(filtered_trades, drift_items)

        capped, skipped = self._enforce_turnover_cap(prioritised, total_value)

        if self.constraints.restricted_securities:
            capped = self._remove_restricted(capped)

        total_buy = sum(t.estimated_amount for t in capped if t.side == "buy")
        total_sell = sum(t.estimated_amount for t in capped if t.side == "sell")
        total_comm = sum(t.estimated_commission for t in capped)
        total_tax = sum(t.tax_impact for t in capped)
        net_cash = total_sell - total_buy - total_comm
        turnover = (total_buy + total_sell) / (2 * total_value) * 100 if total_value > 0 else 0.0

        post_drift = self._estimate_post_trade_drift(holdings, target_allocations, capped, total_value)
        pre_drift = self._estimate_pre_trade_drift(holdings, target_allocations, total_value)

        return RebalanceResult(
            trades=sorted(capped, key=lambda t: t.priority.value),
            total_buy_amount=round(total_buy, 2),
            total_sell_amount=round(total_sell, 2),
            net_cash_impact=round(net_cash, 2),
            total_estimated_commissions=round(total_comm, 2),
            total_tax_impact=round(total_tax, 2),
            estimated_turnover_pct=round(turnover, 2),
            pre_trade_drift_score=round(pre_drift, 2),
            post_trade_drift_score=round(post_drift, 2),
            skipped_trades=skipped,
        )

    def generate_cash_flow_trades(
        self,
        holdings: List[Dict[str, Any]],
        target_allocations: List[Dict[str, Any]],
        total_value: float,
        cash_flow: float,
    ) -> RebalanceResult:
        """Generate trades to deploy a cash inflow/outflow optimally.

        For inflows: direct cash to the most underweight positions.
        For outflows: sell from the most overweight positions.
        """
        new_total = total_value + cash_flow
        if new_total <= 0:
            return RebalanceResult(
                trades=[], total_buy_amount=0, total_sell_amount=0,
                net_cash_impact=cash_flow, total_estimated_commissions=0,
                total_tax_impact=0, estimated_turnover_pct=0,
                pre_trade_drift_score=0, post_trade_drift_score=0,
                skipped_trades=[],
            )

        current_weights = self._compute_current_weights(holdings, total_value)
        target_map = self._build_target_map(target_allocations)

        deviations: List[Tuple[str, float]] = []
        for ac, tw in target_map.items():
            cw = current_weights.get(ac, 0.0)
            deviation = tw - cw
            deviations.append((ac, deviation))

        if cash_flow > 0:
            deviations.sort(key=lambda x: -x[1])
        else:
            deviations.sort(key=lambda x: x[1])

        trades: List[TradeProposal] = []
        remaining = abs(cash_flow)

        for ac, dev in deviations:
            if remaining <= 0:
                break
            desired_amount = abs(dev) / 100 * new_total
            trade_amount = min(remaining, desired_amount)
            if trade_amount < self.constraints.min_trade_amount:
                continue

            matching = [h for h in holdings if h.get("asset_class") == ac]
            if not matching and cash_flow > 0:
                trades.append(TradeProposal(
                    symbol=f"ETF_{ac.upper()}",
                    security_name=f"{ac} ETF",
                    asset_class=ac,
                    side="buy",
                    quantity=0,
                    estimated_price=0,
                    estimated_amount=round(trade_amount, 2),
                    estimated_commission=round(trade_amount * self.commission_rate, 2),
                    tax_impact=0,
                    priority=TradePriority.CASH_OPTIMISATION,
                    reason=f"Deploy cash to underweight {ac}",
                ))
            elif matching:
                h = matching[0]
                price = h.get("current_price", 1.0)
                qty = math.floor(trade_amount / price) if price > 0 else 0
                if self.constraints.prefer_round_lots and qty >= self.constraints.round_lot_size:
                    qty = (qty // self.constraints.round_lot_size) * self.constraints.round_lot_size
                actual_amount = qty * price

                side = "buy" if cash_flow > 0 else "sell"
                trades.append(TradeProposal(
                    symbol=h.get("symbol", "UNKNOWN"),
                    security_name=h.get("security_name", ""),
                    asset_class=ac,
                    side=side,
                    quantity=qty,
                    estimated_price=price,
                    estimated_amount=round(actual_amount, 2),
                    estimated_commission=round(actual_amount * self.commission_rate, 2),
                    tax_impact=0,
                    priority=TradePriority.CASH_OPTIMISATION,
                    reason=f"{'Deploy' if cash_flow > 0 else 'Raise'} cash via {ac}",
                ))
                trade_amount = actual_amount

            remaining -= trade_amount

        total_buy = sum(t.estimated_amount for t in trades if t.side == "buy")
        total_sell = sum(t.estimated_amount for t in trades if t.side == "sell")

        return RebalanceResult(
            trades=trades,
            total_buy_amount=round(total_buy, 2),
            total_sell_amount=round(total_sell, 2),
            net_cash_impact=round(total_sell - total_buy, 2),
            total_estimated_commissions=round(sum(t.estimated_commission for t in trades), 2),
            total_tax_impact=0,
            estimated_turnover_pct=round((total_buy + total_sell) / (2 * new_total) * 100, 2) if new_total > 0 else 0,
            pre_trade_drift_score=0,
            post_trade_drift_score=0,
            skipped_trades=[],
        )

    def validate_proposal(self, result: RebalanceResult, total_value: float) -> List[str]:
        """Validate a rebalance proposal against constraints. Returns list of warnings."""
        warnings: List[str] = []
        if result.estimated_turnover_pct > self.constraints.max_turnover_pct:
            warnings.append(
                f"Turnover {result.estimated_turnover_pct:.1f}% exceeds limit of {self.constraints.max_turnover_pct:.1f}%"
            )
        for t in result.trades:
            if total_value > 0 and t.estimated_amount / total_value * 100 > self.constraints.max_single_trade_pct:
                warnings.append(
                    f"Trade {t.symbol} ({t.estimated_amount:.0f}) exceeds max single trade limit"
                )
        return warnings

    # -----------------------------------------------------------------------
    # Private helpers
    # -----------------------------------------------------------------------

    def _calculate_desired_changes(
        self,
        holdings: List[Dict[str, Any]],
        targets: List[Dict[str, Any]],
        total_value: float,
    ) -> Dict[str, float]:
        """Calculate desired dollar changes per asset class."""
        current_weights = self._compute_current_weights(holdings, total_value)
        target_map = self._build_target_map(targets)

        changes: Dict[str, float] = {}
        for ac in set(list(current_weights.keys()) + list(target_map.keys())):
            cw = current_weights.get(ac, 0.0)
            tw = target_map.get(ac, 0.0)
            diff_pct = tw - cw
            changes[ac] = diff_pct / 100.0 * total_value

        return changes

    def _build_raw_trades(
        self,
        desired_changes: Dict[str, float],
        holdings: List[Dict[str, Any]],
        total_value: float,
    ) -> List[TradeProposal]:
        """Build initial trade list from desired changes."""
        trades: List[TradeProposal] = []
        holdings_by_class: Dict[str, List[Dict[str, Any]]] = {}
        for h in holdings:
            ac = h.get("asset_class", "unknown")
            holdings_by_class.setdefault(ac, []).append(h)

        for ac, change_amount in desired_changes.items():
            if abs(change_amount) < 1.0:
                continue

            side = "buy" if change_amount > 0 else "sell"
            abs_amount = abs(change_amount)

            ac_holdings = holdings_by_class.get(ac, [])
            if not ac_holdings:
                trades.append(TradeProposal(
                    symbol=f"ETF_{ac.upper()}",
                    security_name=f"{ac} ETF",
                    asset_class=ac,
                    side=side,
                    quantity=0,
                    estimated_price=0,
                    estimated_amount=round(abs_amount, 2),
                    estimated_commission=round(abs_amount * self.commission_rate, 2),
                    tax_impact=0,
                    priority=TradePriority.MINOR_DRIFT,
                    reason=f"Rebalance {ac}: {'increase' if side == 'buy' else 'decrease'} allocation",
                ))
                continue

            per_holding = abs_amount / len(ac_holdings)
            for h in ac_holdings:
                price = h.get("current_price", 1.0)
                qty = math.floor(per_holding / price) if price > 0 else 0
                if qty == 0 and per_holding > 0:
                    qty = 1
                actual_amount = qty * price
                commission = actual_amount * self.commission_rate

                trades.append(TradeProposal(
                    symbol=h.get("symbol", "UNKNOWN"),
                    security_name=h.get("security_name", ""),
                    asset_class=ac,
                    side=side,
                    quantity=qty,
                    estimated_price=price,
                    estimated_amount=round(actual_amount, 2),
                    estimated_commission=round(commission, 2),
                    tax_impact=0,
                    priority=TradePriority.MINOR_DRIFT,
                    reason=f"Rebalance {ac}: {'buy' if side == 'buy' else 'sell'} {h.get('symbol', '')}",
                ))

        return trades

    def _apply_tax_awareness(
        self, trades: List[TradeProposal], tax_lots: List[Dict[str, Any]]
    ) -> List[TradeProposal]:
        """Adjust sell trades to prefer losses and long-term gains."""
        lots_by_symbol: Dict[str, List[Dict[str, Any]]] = {}
        for lot in tax_lots:
            symbol = lot.get("symbol", "")
            lots_by_symbol.setdefault(symbol, []).append(lot)

        for trade in trades:
            if trade.side != "sell":
                continue
            symbol_lots = lots_by_symbol.get(trade.symbol, [])
            if not symbol_lots:
                continue

            sorted_lots = sorted(symbol_lots, key=lambda l: l.get("cost_per_share", 0), reverse=True)
            total_gain_loss = 0.0
            lot_ids = []
            remaining_qty = trade.quantity

            for lot in sorted_lots:
                if remaining_qty <= 0:
                    break
                lot_qty = min(lot.get("quantity", 0), remaining_qty)
                cost = lot.get("cost_per_share", 0) * lot_qty
                value = trade.estimated_price * lot_qty
                total_gain_loss += value - cost
                lot_ids.append(lot.get("id", ""))
                remaining_qty -= lot_qty

            is_long_term = any(lot.get("is_long_term", False) for lot in sorted_lots)
            tax_rate = 0.20 if is_long_term else 0.37
            trade.tax_impact = round(max(0, total_gain_loss) * tax_rate, 2)
            if total_gain_loss < 0:
                trade.tax_impact = round(total_gain_loss * tax_rate, 2)
            trade.lot_ids = lot_ids

        return trades

    def _filter_below_minimum(self, trades: List[TradeProposal]) -> List[TradeProposal]:
        """Remove trades below the minimum trade amount."""
        return [t for t in trades if t.estimated_amount >= self.constraints.min_trade_amount]

    def _apply_round_lots(self, trades: List[TradeProposal]) -> List[TradeProposal]:
        """Round quantities to nearest round lot when beneficial."""
        lot_size = self.constraints.round_lot_size
        for trade in trades:
            if trade.quantity >= lot_size and trade.estimated_price > 0:
                rounded = round(trade.quantity / lot_size) * lot_size
                if rounded > 0:
                    trade.quantity = rounded
                    trade.estimated_amount = round(rounded * trade.estimated_price, 2)
                    trade.estimated_commission = round(trade.estimated_amount * self.commission_rate, 2)
        return trades

    def _assign_priorities(
        self,
        trades: List[TradeProposal],
        drift_items: Optional[List[Dict[str, Any]]],
    ) -> List[TradeProposal]:
        """Assign priority based on drift magnitude and compliance status."""
        drift_map: Dict[str, float] = {}
        if drift_items:
            for d in drift_items:
                drift_map[d.get("name", "")] = d.get("absolute_drift", 0.0)

        for trade in trades:
            drift = drift_map.get(trade.asset_class, 0.0)
            if drift > 15:
                trade.priority = TradePriority.COMPLIANCE_VIOLATION
            elif drift > 10:
                trade.priority = TradePriority.LARGE_DRIFT
            elif drift > 5:
                trade.priority = TradePriority.MODERATE_DRIFT
            else:
                trade.priority = TradePriority.MINOR_DRIFT

        return trades

    def _enforce_turnover_cap(
        self, trades: List[TradeProposal], total_value: float
    ) -> Tuple[List[TradeProposal], List[Dict[str, Any]]]:
        """Cap total turnover at the configured maximum percentage."""
        max_turnover_amount = total_value * self.constraints.max_turnover_pct / 100.0
        sorted_trades = sorted(trades, key=lambda t: t.priority.value)
        accepted: List[TradeProposal] = []
        skipped: List[Dict[str, Any]] = []
        running_total = 0.0

        for trade in sorted_trades:
            if running_total + trade.estimated_amount <= max_turnover_amount:
                accepted.append(trade)
                running_total += trade.estimated_amount
            else:
                skipped.append({
                    "symbol": trade.symbol,
                    "side": trade.side,
                    "amount": trade.estimated_amount,
                    "reason": "Exceeds turnover cap",
                })

        return accepted, skipped

    def _remove_restricted(self, trades: List[TradeProposal]) -> List[TradeProposal]:
        """Remove buy trades for restricted securities."""
        restricted = set(self.constraints.restricted_securities or [])
        return [
            t for t in trades
            if not (t.side == "buy" and t.symbol in restricted)
        ]

    def _compute_current_weights(
        self, holdings: List[Dict[str, Any]], total_value: float
    ) -> Dict[str, float]:
        """Compute current weight percentage per asset class."""
        weights: Dict[str, float] = {}
        for h in holdings:
            ac = h.get("asset_class", "unknown")
            mv = h.get("market_value", 0.0)
            weights[ac] = weights.get(ac, 0.0) + mv
        if total_value > 0:
            return {k: v / total_value * 100 for k, v in weights.items()}
        return weights

    def _build_target_map(self, targets: List[Dict[str, Any]]) -> Dict[str, float]:
        """Build a simple asset_class -> target_weight_pct map."""
        m: Dict[str, float] = {}
        for t in targets:
            ac = t.get("asset_class", "unknown")
            m[ac] = m.get(ac, 0.0) + t.get("target_weight_pct", 0.0)
        return m

    def _estimate_pre_trade_drift(
        self,
        holdings: List[Dict[str, Any]],
        targets: List[Dict[str, Any]],
        total_value: float,
    ) -> float:
        """Sum of absolute drifts before trades."""
        cw = self._compute_current_weights(holdings, total_value)
        tm = self._build_target_map(targets)
        return sum(abs(cw.get(ac, 0) - tm.get(ac, 0)) for ac in set(list(cw.keys()) + list(tm.keys())))

    def _estimate_post_trade_drift(
        self,
        holdings: List[Dict[str, Any]],
        targets: List[Dict[str, Any]],
        trades: List[TradeProposal],
        total_value: float,
    ) -> float:
        """Estimate total drift after executing proposed trades."""
        adjustments: Dict[str, float] = {}
        for t in trades:
            sign = 1 if t.side == "buy" else -1
            adjustments[t.asset_class] = adjustments.get(t.asset_class, 0) + sign * t.estimated_amount

        cw = self._compute_current_weights(holdings, total_value)
        tm = self._build_target_map(targets)
        new_total = total_value
        post_weights: Dict[str, float] = {}
        for ac in set(list(cw.keys()) + list(adjustments.keys())):
            old_mv = cw.get(ac, 0) / 100 * total_value
            adj = adjustments.get(ac, 0)
            post_weights[ac] = (old_mv + adj) / new_total * 100 if new_total > 0 else 0

        return sum(abs(post_weights.get(ac, 0) - tm.get(ac, 0)) for ac in set(list(post_weights.keys()) + list(tm.keys())))
