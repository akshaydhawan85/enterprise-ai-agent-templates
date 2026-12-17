"""Tests for the drift analyser service -- 30 tests."""

from datetime import date
from app.services.drift_analyzer import AllocationSlice, DriftAnalyzer, DriftResult


def _make_analyzer(**kw):
    return DriftAnalyzer(**kw)


def _make_slice(name="equity", current=60.0, target=60.0, lower=55.0, upper=65.0, level="asset_class"):
    return AllocationSlice(name=name, level=level, current_weight=current, target_weight=target, lower_band=lower, upper_band=upper)


class TestAbsoluteDrift:
    def test_zero_drift(self):
        a = _make_analyzer()
        assert a.calculate_absolute_drift(60.0, 60.0) == 0.0

    def test_positive_drift(self):
        a = _make_analyzer()
        assert a.calculate_absolute_drift(65.0, 60.0) == 5.0

    def test_negative_drift(self):
        a = _make_analyzer()
        assert a.calculate_absolute_drift(55.0, 60.0) == 5.0

    def test_large_drift(self):
        a = _make_analyzer()
        assert a.calculate_absolute_drift(90.0, 30.0) == 60.0

    def test_fractional_drift(self):
        a = _make_analyzer()
        assert abs(a.calculate_absolute_drift(60.3, 60.1) - 0.2) < 0.001


class TestRelativeDrift:
    def test_zero_drift(self):
        a = _make_analyzer()
        assert a.calculate_relative_drift(60.0, 60.0) == 0.0

    def test_standard_drift(self):
        a = _make_analyzer()
        result = a.calculate_relative_drift(66.0, 60.0)
        assert abs(result - 10.0) < 0.01

    def test_zero_target(self):
        a = _make_analyzer()
        assert a.calculate_relative_drift(5.0, 0.0) == 100.0

    def test_zero_current_zero_target(self):
        a = _make_analyzer()
        assert a.calculate_relative_drift(0.0, 0.0) == 0.0

    def test_underweight_relative(self):
        a = _make_analyzer()
        result = a.calculate_relative_drift(54.0, 60.0)
        assert abs(result - 10.0) < 0.01


class TestDirection:
    def test_overweight(self):
        a = _make_analyzer()
        assert a.determine_direction(65.0, 60.0) == "overweight"

    def test_underweight(self):
        a = _make_analyzer()
        assert a.determine_direction(55.0, 60.0) == "underweight"

    def test_neutral(self):
        a = _make_analyzer()
        assert a.determine_direction(60.005, 60.0) == "neutral"


class TestBandBreach:
    def test_within_bands(self):
        a = _make_analyzer()
        breached, amount = a.check_band_breach(60.0, 55.0, 65.0)
        assert not breached
        assert amount == 0.0

    def test_upper_breach(self):
        a = _make_analyzer()
        breached, amount = a.check_band_breach(68.0, 55.0, 65.0)
        assert breached
        assert abs(amount - 3.0) < 0.01

    def test_lower_breach(self):
        a = _make_analyzer()
        breached, amount = a.check_band_breach(53.0, 55.0, 65.0)
        assert breached
        assert abs(amount - 2.0) < 0.01

    def test_exactly_on_upper_band(self):
        a = _make_analyzer()
        breached, _ = a.check_band_breach(65.0, 55.0, 65.0)
        assert not breached

    def test_exactly_on_lower_band(self):
        a = _make_analyzer()
        breached, _ = a.check_band_breach(55.0, 55.0, 65.0)
        assert not breached


class TestSingleSliceAnalysis:
    def test_within_band(self):
        a = _make_analyzer()
        result = a.analyze_single_slice(_make_slice(current=60.0))
        assert not result.is_over_threshold
        assert result.direction == "neutral"

    def test_overweight_breach(self):
        a = _make_analyzer()
        result = a.analyze_single_slice(_make_slice(current=68.0))
        assert result.is_over_threshold
        assert result.direction == "overweight"
        assert result.absolute_drift == 8.0

    def test_underweight_breach(self):
        a = _make_analyzer()
        result = a.analyze_single_slice(_make_slice(current=50.0))
        assert result.is_over_threshold
        assert result.direction == "underweight"


class TestPortfolioAnalysis:
    def test_no_drift(self):
        a = _make_analyzer()
        allocs = [_make_slice("equity", 60, 60), _make_slice("bonds", 40, 40, 35, 45)]
        report = a.analyze_portfolio("p1", 100000, allocs)
        assert not report.requires_rebalance
        assert report.urgency_score >= 0

    def test_with_breach(self):
        a = _make_analyzer()
        allocs = [_make_slice("equity", 70, 60), _make_slice("bonds", 30, 40, 35, 45)]
        report = a.analyze_portfolio("p1", 100000, allocs)
        assert report.requires_rebalance
        assert report.trigger_reason is not None
        assert report.max_absolute_drift == 10.0

    def test_urgency_increases_with_drift(self):
        a = _make_analyzer()
        small = a.analyze_portfolio("p1", 100000, [_make_slice("eq", 62, 60)])
        large = a.analyze_portfolio("p1", 100000, [_make_slice("eq", 75, 60)])
        assert large.urgency_score > small.urgency_score

    def test_empty_allocations(self):
        a = _make_analyzer()
        report = a.analyze_portfolio("p1", 100000, [])
        assert not report.requires_rebalance
        assert report.urgency_score == 0


class TestCalendarTrigger:
    def test_no_previous_rebalance(self):
        a = _make_analyzer()
        assert a.check_calendar_trigger(None, "quarterly") is True

    def test_quarterly_due(self):
        a = _make_analyzer()
        last = date(2024, 1, 1)
        assert a.check_calendar_trigger(last, "quarterly", date(2024, 5, 1)) is True

    def test_quarterly_not_due(self):
        a = _make_analyzer()
        last = date(2024, 1, 1)
        assert a.check_calendar_trigger(last, "quarterly", date(2024, 2, 15)) is False

    def test_monthly_due(self):
        a = _make_analyzer()
        last = date(2024, 6, 1)
        assert a.check_calendar_trigger(last, "monthly", date(2024, 7, 5)) is True


class TestCashFlowTrigger:
    def test_large_inflow(self):
        a = _make_analyzer()
        assert a.check_cash_flow_trigger(50000, 1000000) is True

    def test_small_inflow(self):
        a = _make_analyzer()
        assert a.check_cash_flow_trigger(1000, 1000000) is False

    def test_zero_portfolio(self):
        a = _make_analyzer()
        assert a.check_cash_flow_trigger(100, 0) is True


class TestComposite:
    def test_composite_score_empty(self):
        a = _make_analyzer()
        assert a.calculate_composite_drift_score([]) == 0.0

    def test_composite_score_positive(self):
        a = _make_analyzer()
        items = [DriftResult("eq", "asset_class", 70, 60, 10, 16.7, True, "overweight", 5.0, 0.5)]
        score = a.calculate_composite_drift_score(items)
        assert 0 < score <= 100
