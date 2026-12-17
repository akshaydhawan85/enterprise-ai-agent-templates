"""Tests for the risk calculator service -- 30 tests."""

import math
import pytest
from app.services.risk_calculator import RiskCalculator


def _calc(**kw):
    return RiskCalculator(**kw)


def _prices(n=253, mu=0.0003, sigma=0.01, seed=42):
    import random
    random.seed(seed)
    p = [100.0]
    for _ in range(n - 1):
        p.append(p[-1] * (1 + random.gauss(mu, sigma)))
    return p


class TestDailyReturns:
    def test_log_returns_length(self):
        c = _calc()
        prices = [100, 101, 102, 103]
        returns = c.calculate_daily_returns(prices)
        assert len(returns) == 3

    def test_log_returns_positive(self):
        c = _calc()
        returns = c.calculate_daily_returns([100, 110])
        assert returns[0] > 0

    def test_log_returns_negative(self):
        c = _calc()
        returns = c.calculate_daily_returns([100, 90])
        assert returns[0] < 0

    def test_empty_prices(self):
        c = _calc()
        assert c.calculate_daily_returns([]) == []

    def test_single_price(self):
        c = _calc()
        assert c.calculate_daily_returns([100]) == []

    def test_simple_returns(self):
        c = _calc()
        returns = c.calculate_simple_returns([100, 110, 105])
        assert len(returns) == 2
        assert returns[0] == pytest.approx(0.1, abs=0.001)


class TestParametricVaR:
    def test_var_95_1day(self):
        c = _calc()
        var = c.parametric_var(1000000, 0.01, c.z_95, 1)
        assert var == pytest.approx(16450, abs=100)

    def test_var_99_1day(self):
        c = _calc()
        var = c.parametric_var(1000000, 0.01, c.z_99, 1)
        assert var > c.parametric_var(1000000, 0.01, c.z_95, 1)

    def test_var_10day_greater_than_1day(self):
        c = _calc()
        var_1d = c.parametric_var(1000000, 0.01, c.z_95, 1)
        var_10d = c.parametric_var(1000000, 0.01, c.z_95, 10)
        assert var_10d > var_1d

    def test_var_sqrt_time_scaling(self):
        c = _calc()
        var_1d = c.parametric_var(1000000, 0.01, c.z_95, 1)
        var_10d = c.parametric_var(1000000, 0.01, c.z_95, 10)
        assert var_10d == pytest.approx(var_1d * math.sqrt(10), abs=1)

    def test_zero_volatility(self):
        c = _calc()
        assert c.parametric_var(1000000, 0.0, c.z_95, 1) == 0.0


class TestHistoricalVaR:
    def test_historical_var(self):
        c = _calc()
        returns = [-0.05, -0.03, -0.01, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07]
        var = c.historical_var(returns, 100000, 0.95)
        assert var > 0

    def test_empty_returns(self):
        c = _calc()
        assert c.historical_var([], 100000) == 0.0

    def test_conditional_var_exceeds_var(self):
        c = _calc()
        returns = [-0.08, -0.06, -0.04, -0.02, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06]
        var = c.historical_var(returns, 100000, 0.90)
        cvar = c.conditional_var(returns, 100000, 0.90)
        assert cvar >= var


class TestAnnualisation:
    def test_annualized_return(self):
        c = _calc()
        daily_rets = [0.001] * 252
        ann = c.annualized_return(daily_rets)
        assert ann == pytest.approx(0.252, abs=0.01)

    def test_annualized_volatility(self):
        c = _calc()
        daily_rets = [0.01, -0.01] * 126
        vol = c.annualized_volatility(daily_rets)
        assert vol > 0

    def test_daily_volatility(self):
        c = _calc()
        daily_rets = [0.01, -0.01, 0.005, -0.005]
        assert c.daily_volatility(daily_rets) > 0


class TestSharpe:
    def test_positive_sharpe(self):
        c = _calc(risk_free_rate=0.02)
        sr = c.sharpe_ratio(0.10, 0.15)
        assert sr == pytest.approx(0.533, abs=0.01)

    def test_negative_sharpe(self):
        c = _calc(risk_free_rate=0.05)
        sr = c.sharpe_ratio(0.03, 0.15)
        assert sr < 0

    def test_zero_volatility_sharpe(self):
        c = _calc()
        assert c.sharpe_ratio(0.10, 0.0) == 0.0


class TestSortino:
    def test_positive_sortino(self):
        c = _calc()
        returns = [0.01, -0.005, 0.02, -0.003, 0.015, -0.001]
        s = c.sortino_ratio(returns)
        assert isinstance(s, float)

    def test_all_positive_returns(self):
        c = _calc()
        returns = [0.01, 0.02, 0.015, 0.005]
        s = c.sortino_ratio(returns, 0.0)
        # no downside -> should be inf or 0 depending on return vs rf
        assert s == 0.0 or s == float("inf")


class TestBeta:
    def test_beta_with_market(self):
        c = _calc()
        port = _prices(100, 0.001, 0.012)
        bench = _prices(100, 0.0008, 0.01, seed=99)
        port_ret = c.calculate_daily_returns(port)
        bench_ret = c.calculate_daily_returns(bench)
        b = c.beta(port_ret, bench_ret)
        assert 0 < b < 3

    def test_beta_short_series(self):
        c = _calc()
        assert c.beta([0.01], [0.01]) == 1.0


class TestTrackingError:
    def test_positive_te(self):
        c = _calc()
        port_ret = [0.01, -0.005, 0.02, -0.01]
        bench_ret = [0.008, -0.003, 0.015, -0.008]
        te = c.tracking_error(port_ret, bench_ret)
        assert te > 0

    def test_identical_returns(self):
        c = _calc()
        ret = [0.01, -0.005, 0.02]
        te = c.tracking_error(ret, ret)
        assert te == 0.0


class TestInfoRatio:
    def test_positive_ir(self):
        c = _calc()
        port_ret = [0.012, -0.003, 0.022, -0.008]
        bench_ret = [0.008, -0.003, 0.015, -0.008]
        ir = c.information_ratio(port_ret, bench_ret)
        assert ir > 0


class TestMaxDrawdown:
    def test_no_drawdown(self):
        c = _calc()
        assert c.max_drawdown([100, 101, 102, 103]) == 0.0

    def test_full_drawdown(self):
        c = _calc()
        dd = c.max_drawdown([100, 80, 60, 70])
        assert dd == pytest.approx(0.40, abs=0.01)

    def test_empty_prices(self):
        c = _calc()
        assert c.max_drawdown([]) == 0.0

    def test_drawdown_series_length(self):
        c = _calc()
        series = c.drawdown_series([100, 90, 95, 80, 100])
        assert len(series) == 5


class TestCorrelation:
    def test_self_correlation(self):
        c = _calc()
        ret = {"A": [0.01, -0.005, 0.02, -0.01, 0.015]}
        matrix = c.correlation_matrix(ret)
        assert matrix["A"]["A"] == pytest.approx(1.0, abs=0.001)

    def test_two_assets(self):
        c = _calc()
        ret = {
            "A": [0.01, -0.005, 0.02, -0.01, 0.015],
            "B": [0.008, -0.003, 0.015, -0.008, 0.012],
        }
        matrix = c.correlation_matrix(ret)
        assert -1 <= matrix["A"]["B"] <= 1

    def test_portfolio_volatility(self):
        c = _calc()
        vol = c.portfolio_volatility_from_weights([0.6, 0.4], [0.15, 0.05], [[1.0, 0.3], [0.3, 1.0]])
        assert vol > 0


class TestFullCalculation:
    def test_all_metrics(self):
        c = _calc()
        prices = _prices()
        bench = _prices(seed=99)
        result = c.calculate_all("p1", 100000, prices, bench)
        assert result.var_95_1day > 0
        assert result.var_99_1day > result.var_95_1day
        assert isinstance(result.sharpe_ratio, float)
        assert isinstance(result.beta, float)
        assert 0 <= result.max_drawdown <= 1
