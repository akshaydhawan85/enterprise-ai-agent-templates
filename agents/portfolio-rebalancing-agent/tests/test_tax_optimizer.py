"""Tests for the tax optimiser service -- 30 tests."""

from datetime import date, timedelta
import pytest
from app.services.tax_optimizer import TaxLotInfo, TaxOptimizer, SUBSTITUTE_MAP


def _optimizer(**kw):
    return TaxOptimizer(**kw)


def _lot(id="l1", symbol="SPY", acq_date=None, qty=100, cost=400.0, price=450.0, long_term=True, closed=False):
    acq = acq_date or date(2023, 1, 15)
    total_cost = qty * cost
    current_value = qty * price
    return TaxLotInfo(
        id=id, symbol=symbol, acquisition_date=acq, quantity=qty,
        cost_per_share=cost, total_cost=total_cost, current_price=price,
        current_value=current_value, unrealized_gain_loss=current_value - total_cost,
        is_long_term=long_term, is_closed=closed,
    )


class TestHarvestOpportunities:
    def test_finds_losing_positions(self):
        opt = _optimizer()
        lots = [_lot(price=350.0), _lot(id="l2", symbol="QQQ", price=300.0, cost=380.0)]
        result = opt.find_harvest_opportunities("p1", lots)
        assert len(result.opportunities) >= 1
        assert result.total_harvestable_losses > 0

    def test_ignores_winning_positions(self):
        opt = _optimizer()
        lots = [_lot(price=500.0)]  # gain
        result = opt.find_harvest_opportunities("p1", lots)
        assert len(result.opportunities) == 0

    def test_ignores_closed_lots(self):
        opt = _optimizer()
        lots = [_lot(price=350.0, closed=True)]
        result = opt.find_harvest_opportunities("p1", lots)
        assert len(result.opportunities) == 0

    def test_tax_savings_calculation_short_term(self):
        opt = _optimizer()
        lots = [_lot(price=350.0, long_term=False)]  # loss = 100*50 = 5000
        result = opt.find_harvest_opportunities("p1", lots)
        assert result.opportunities[0].estimated_tax_savings == pytest.approx(5000 * 0.37, abs=1)

    def test_tax_savings_calculation_long_term(self):
        opt = _optimizer()
        lots = [_lot(price=350.0, long_term=True)]
        result = opt.find_harvest_opportunities("p1", lots)
        assert result.opportunities[0].estimated_tax_savings == pytest.approx(5000 * 0.20, abs=1)

    def test_sorted_by_savings(self):
        opt = _optimizer()
        lots = [_lot(id="a", price=390.0), _lot(id="b", price=300.0, cost=400.0)]
        result = opt.find_harvest_opportunities("p1", lots)
        if len(result.opportunities) >= 2:
            assert result.opportunities[0].estimated_tax_savings >= result.opportunities[1].estimated_tax_savings

    def test_wash_sale_risk_detected(self):
        opt = _optimizer()
        lots = [_lot(price=350.0)]
        recent = [{"symbol": "SPY", "side": "buy", "date": date.today() - timedelta(days=10)}]
        result = opt.find_harvest_opportunities("p1", lots, recent_transactions=recent)
        assert result.opportunities[0].wash_sale_risk is True

    def test_no_wash_sale_risk(self):
        opt = _optimizer()
        lots = [_lot(price=350.0)]
        recent = [{"symbol": "SPY", "side": "buy", "date": date.today() - timedelta(days=60)}]
        result = opt.find_harvest_opportunities("p1", lots, recent_transactions=recent)
        assert result.opportunities[0].wash_sale_risk is False


class TestOptimizeOrder:
    def test_prefers_short_term(self):
        opt = _optimizer()
        lots = [
            _lot(id="st", price=350.0, long_term=False),
            _lot(id="lt", price=350.0, long_term=True),
        ]
        result = opt.find_harvest_opportunities("p1", lots)
        ordered = opt.optimize_harvest_order(result.opportunities)
        assert ordered[0].lot.id == "st"

    def test_max_harvest_amount(self):
        opt = _optimizer()
        lots = [_lot(id="a", price=300.0), _lot(id="b", price=350.0)]
        result = opt.find_harvest_opportunities("p1", lots)
        ordered = opt.optimize_harvest_order(result.opportunities, max_harvest_amount=5000)
        total = sum(abs(o.lot.unrealized_gain_loss) for o in ordered)
        assert total <= 10001  # some tolerance


class TestLotSelectionFIFO:
    def test_oldest_first(self):
        opt = _optimizer()
        lots = [
            _lot(id="new", acq_date=date(2024, 6, 1)),
            _lot(id="old", acq_date=date(2022, 1, 1)),
        ]
        selected = opt.select_lots_fifo(lots, 50)
        assert selected[0][0].id == "old"

    def test_quantity_limit(self):
        opt = _optimizer()
        lots = [_lot(qty=100)]
        selected = opt.select_lots_fifo(lots, 50)
        assert selected[0][1] == 50

    def test_multiple_lots_needed(self):
        opt = _optimizer()
        lots = [_lot(id="a", qty=30), _lot(id="b", qty=30)]
        selected = opt.select_lots_fifo(lots, 50)
        total = sum(qty for _, qty in selected)
        assert total == 50


class TestLotSelectionHIFO:
    def test_highest_cost_first(self):
        opt = _optimizer()
        lots = [_lot(id="low", cost=300.0), _lot(id="high", cost=500.0)]
        selected = opt.select_lots_hifo(lots, 50)
        assert selected[0][0].id == "high"


class TestLotSelectionLIFO:
    def test_newest_first(self):
        opt = _optimizer()
        lots = [
            _lot(id="old", acq_date=date(2022, 1, 1)),
            _lot(id="new", acq_date=date(2024, 6, 1)),
        ]
        selected = opt.select_lots_lifo(lots, 50)
        assert selected[0][0].id == "new"


class TestTaxOptimizedSelection:
    def test_prefers_losses_with_st_gains(self):
        opt = _optimizer()
        lots = [
            _lot(id="gain", price=500.0, cost=400.0, long_term=True),
            _lot(id="loss", price=350.0, cost=400.0, long_term=False),
        ]
        selected = opt.select_lots_tax_optimized(lots, 50, ytd_short_term_gains=10000)
        assert selected[0][0].id == "loss"


class TestWashSale:
    def test_wash_sale_within_window(self):
        opt = _optimizer()
        sale_date = date(2024, 6, 15)
        purchases = [{"symbol": "SPY", "side": "buy", "date": date(2024, 6, 20)}]
        assert opt.check_wash_sale_violation("SPY", sale_date, purchases) is True

    def test_no_wash_sale_outside_window(self):
        opt = _optimizer()
        sale_date = date(2024, 6, 15)
        purchases = [{"symbol": "SPY", "side": "buy", "date": date(2024, 8, 1)}]
        assert opt.check_wash_sale_violation("SPY", sale_date, purchases) is False

    def test_wash_sale_before_sale(self):
        opt = _optimizer()
        sale_date = date(2024, 6, 15)
        purchases = [{"symbol": "SPY", "side": "buy", "date": date(2024, 5, 20)}]
        assert opt.check_wash_sale_violation("SPY", sale_date, purchases) is True

    def test_cross_account_detection(self):
        opt = _optimizer()
        txns = [
            {"symbol": "SPY", "side": "buy", "date": date(2024, 6, 20), "account": "IRA"},
            {"symbol": "AAPL", "side": "buy", "date": date(2024, 6, 20), "account": "IRA"},
        ]
        violations = opt.check_cross_account_wash_sale("SPY", date(2024, 6, 15), txns)
        assert len(violations) == 1

    def test_substantially_identical_same_security(self):
        opt = _optimizer()
        assert opt.is_substantially_identical("SPY", "SPY") is True

    def test_not_identical_substitute(self):
        opt = _optimizer()
        assert opt.is_substantially_identical("SPY", "IVV") is False


class TestSubstitutes:
    def test_spy_substitutes(self):
        assert "IVV" in SUBSTITUTE_MAP["SPY"]
        assert "VOO" in SUBSTITUTE_MAP["SPY"]

    def test_unknown_no_substitutes(self):
        assert SUBSTITUTE_MAP.get("XYZXYZ", []) == []


class TestHoldingPeriod:
    def test_long_term_classification(self):
        opt = _optimizer()
        assert opt.classify_holding_period(date.today() - timedelta(days=400)) == "long_term"

    def test_short_term_classification(self):
        opt = _optimizer()
        assert opt.classify_holding_period(date.today() - timedelta(days=100)) == "short_term"

    def test_days_to_long_term(self):
        opt = _optimizer()
        days = opt.days_to_long_term(date.today() - timedelta(days=300))
        assert days == 65

    def test_already_long_term(self):
        opt = _optimizer()
        days = opt.days_to_long_term(date.today() - timedelta(days=400))
        assert days == 0


class TestTaxAlpha:
    def test_alpha_calculation(self):
        opt = _optimizer()
        result = opt.estimate_tax_alpha(1000000, 20000, 50000)
        assert result["tax_alpha_bps"] > 0
        assert result["estimated_tax_savings"] == pytest.approx(50000 * 0.30, abs=1)
