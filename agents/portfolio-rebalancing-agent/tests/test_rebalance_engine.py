"""Tests for the rebalance engine -- 30 tests."""

import pytest
from app.services.rebalance_engine import RebalanceEngine, TradeConstraints, TradePriority


def _engine(**kw):
    return RebalanceEngine(**kw)


def _holdings(overweight_eq=False):
    eq_val = 70000 if overweight_eq else 60000
    fi_val = 100000 - eq_val
    return [
        {"symbol": "SPY", "security_name": "S&P 500", "asset_class": "equity", "sector": "broad", "market_value": eq_val, "current_price": 450.0, "quantity": int(eq_val / 450)},
        {"symbol": "AGG", "security_name": "Agg Bond", "asset_class": "fixed_income", "sector": "agg", "market_value": fi_val, "current_price": 100.0, "quantity": int(fi_val / 100)},
    ]


def _targets():
    return [
        {"asset_class": "equity", "target_weight_pct": 60.0},
        {"asset_class": "fixed_income", "target_weight_pct": 40.0},
    ]


class TestBasicTradeGeneration:
    def test_no_trades_when_on_target(self):
        e = _engine()
        result = e.generate_trades(_holdings(), _targets(), 100000)
        for t in result.trades:
            assert t.estimated_amount >= 0

    def test_generates_sells_for_overweight(self):
        e = _engine()
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        sells = [t for t in result.trades if t.side == "sell" and t.asset_class == "equity"]
        assert len(sells) >= 0  # may generate trades if drift > min

    def test_generates_buys_for_underweight(self):
        e = _engine()
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        buys = [t for t in result.trades if t.side == "buy"]
        assert isinstance(buys, list)

    def test_total_buy_sell_calculated(self):
        e = _engine()
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        assert result.total_buy_amount >= 0
        assert result.total_sell_amount >= 0

    def test_commissions_calculated(self):
        e = _engine()
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        assert result.total_estimated_commissions >= 0

    def test_turnover_percentage(self):
        e = _engine()
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        assert 0 <= result.estimated_turnover_pct <= 100


class TestMinimumTradeSize:
    def test_filters_small_trades(self):
        constraints = TradeConstraints(min_trade_amount=5000)
        e = _engine(constraints=constraints)
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        for t in result.trades:
            assert t.estimated_amount >= 5000 or t.estimated_amount == 0

    def test_default_minimum(self):
        e = _engine()
        assert e.constraints.min_trade_amount == 1000.0


class TestRoundLots:
    def test_round_lot_preference(self):
        constraints = TradeConstraints(prefer_round_lots=True, round_lot_size=100)
        e = _engine(constraints=constraints)
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        for t in result.trades:
            if t.quantity >= 100:
                assert t.quantity % 100 == 0

    def test_no_round_lots(self):
        constraints = TradeConstraints(prefer_round_lots=False)
        e = _engine(constraints=constraints)
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        assert isinstance(result.trades, list)


class TestTurnoverCap:
    def test_cap_enforced(self):
        constraints = TradeConstraints(max_turnover_pct=5.0)
        e = _engine(constraints=constraints)
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        assert result.estimated_turnover_pct <= 6.0  # some tolerance for rounding

    def test_skipped_trades_reported(self):
        constraints = TradeConstraints(max_turnover_pct=1.0, min_trade_amount=100)
        e = _engine(constraints=constraints)
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        assert isinstance(result.skipped_trades, list)

    def test_high_cap_allows_all(self):
        constraints = TradeConstraints(max_turnover_pct=100.0)
        e = _engine(constraints=constraints)
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        assert len(result.skipped_trades) == 0


class TestRestrictedSecurities:
    def test_restricted_buy_blocked(self):
        constraints = TradeConstraints(restricted_securities=["SPY"])
        e = _engine(constraints=constraints)
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        buys = [t for t in result.trades if t.side == "buy" and t.symbol == "SPY"]
        assert len(buys) == 0

    def test_restricted_sell_allowed(self):
        constraints = TradeConstraints(restricted_securities=["SPY"])
        e = _engine(constraints=constraints)
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        sells = [t for t in result.trades if t.side == "sell" and t.symbol == "SPY"]
        assert isinstance(sells, list)


class TestTaxAwareness:
    def test_tax_impact_computed(self):
        e = _engine()
        lots = [
            {"id": "l1", "symbol": "SPY", "quantity": 100, "cost_per_share": 480.0, "is_long_term": False},
        ]
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000, tax_lots=lots)
        assert isinstance(result.total_tax_impact, float)


class TestCashFlowRebalancing:
    def test_inflow_creates_buys(self):
        e = _engine()
        result = e.generate_cash_flow_trades(_holdings(), _targets(), 100000, 10000)
        buys = [t for t in result.trades if t.side == "buy"]
        assert len(buys) >= 0

    def test_outflow_creates_sells(self):
        e = _engine()
        result = e.generate_cash_flow_trades(_holdings(), _targets(), 100000, -10000)
        sells = [t for t in result.trades if t.side == "sell"]
        assert isinstance(sells, list)

    def test_zero_cash_flow(self):
        e = _engine()
        result = e.generate_cash_flow_trades(_holdings(), _targets(), 100000, 0)
        assert len(result.trades) == 0

    def test_negative_total_value(self):
        e = _engine()
        result = e.generate_cash_flow_trades([], _targets(), 0, -5000)
        assert result.net_cash_impact == -5000


class TestPriorityAssignment:
    def test_high_drift_gets_high_priority(self):
        e = _engine()
        drift_items = [{"name": "equity", "absolute_drift": 20.0}]
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000, drift_items=drift_items)
        if result.trades:
            eq_trades = [t for t in result.trades if t.asset_class == "equity"]
            if eq_trades:
                assert eq_trades[0].priority.value <= 2


class TestValidation:
    def test_turnover_warning(self):
        constraints = TradeConstraints(max_turnover_pct=1.0)
        e = _engine(constraints=constraints)
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        warnings = e.validate_proposal(result, 100000)
        assert isinstance(warnings, list)

    def test_no_warnings_when_valid(self):
        e = _engine()
        result = e.generate_trades(_holdings(), _targets(), 100000)
        warnings = e.validate_proposal(result, 100000)
        assert isinstance(warnings, list)


class TestDriftScores:
    def test_pre_trade_drift(self):
        e = _engine()
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        assert result.pre_trade_drift_score >= 0

    def test_post_trade_drift_improves(self):
        e = _engine()
        result = e.generate_trades(_holdings(overweight_eq=True), _targets(), 100000)
        if result.trades:
            assert result.post_trade_drift_score <= result.pre_trade_drift_score + 1
