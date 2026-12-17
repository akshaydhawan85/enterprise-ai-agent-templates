"""Portfolio risk metrics calculator.

Computes VaR (parametric & historical), Sharpe, Sortino, Beta,
Tracking Error, Information Ratio, Maximum Drawdown, and
correlation matrices.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class RiskMetricsResult:
    """Complete risk metrics for a portfolio."""
    portfolio_id: str
    total_value: float
    var_95_1day: float
    var_99_1day: float
    var_95_10day: float
    var_99_10day: float
    sharpe_ratio: float
    sortino_ratio: float
    beta: float
    tracking_error: float
    information_ratio: float
    max_drawdown: float
    annualized_return: float
    annualized_volatility: float
    correlation_matrix: Optional[Dict[str, Dict[str, float]]] = None
    calculated_at: datetime = field(default_factory=datetime.utcnow)


class RiskCalculator:
    """Computes portfolio-level and security-level risk metrics."""

    def __init__(
        self,
        risk_free_rate: float = 0.05,
        var_confidence_95: float = 1.645,
        var_confidence_99: float = 2.326,
        trading_days_per_year: int = 252,
    ):
        self.risk_free_rate = risk_free_rate
        self.z_95 = var_confidence_95
        self.z_99 = var_confidence_99
        self.trading_days = trading_days_per_year

    # -------------------------------------------------------------------
    # VaR (Value at Risk)
    # -------------------------------------------------------------------

    def parametric_var(
        self,
        portfolio_value: float,
        daily_volatility: float,
        confidence_z: float,
        holding_period_days: int = 1,
    ) -> float:
        """Parametric VaR assuming normal returns.

        VaR = portfolio_value x Z_alpha x sigma x sqrt(t)
        """
        return portfolio_value * confidence_z * daily_volatility * math.sqrt(holding_period_days)

    def historical_var(
        self,
        returns: List[float],
        portfolio_value: float,
        confidence_level: float = 0.95,
    ) -> float:
        """Historical VaR: sort returns and pick the alpha-percentile loss."""
        if not returns:
            return 0.0
        sorted_returns = sorted(returns)
        index = int((1 - confidence_level) * len(sorted_returns))
        index = max(0, min(index, len(sorted_returns) - 1))
        var_return = sorted_returns[index]
        return abs(var_return) * portfolio_value

    def conditional_var(
        self,
        returns: List[float],
        portfolio_value: float,
        confidence_level: float = 0.95,
    ) -> float:
        """Conditional VaR (Expected Shortfall): average loss beyond VaR."""
        if not returns:
            return 0.0
        sorted_returns = sorted(returns)
        cutoff = int((1 - confidence_level) * len(sorted_returns))
        cutoff = max(1, cutoff)
        tail = sorted_returns[:cutoff]
        avg_tail = sum(tail) / len(tail) if tail else 0.0
        return abs(avg_tail) * portfolio_value

    # -------------------------------------------------------------------
    # Returns & Volatility
    # -------------------------------------------------------------------

    def calculate_daily_returns(self, prices: List[float]) -> List[float]:
        """Compute daily log returns from a price series."""
        if len(prices) < 2:
            return []
        returns = []
        for i in range(1, len(prices)):
            if prices[i - 1] > 0:
                returns.append(math.log(prices[i] / prices[i - 1]))
            else:
                returns.append(0.0)
        return returns

    def calculate_simple_returns(self, prices: List[float]) -> List[float]:
        """Compute simple percentage returns from a price series."""
        if len(prices) < 2:
            return []
        return [(prices[i] - prices[i - 1]) / prices[i - 1] if prices[i - 1] != 0 else 0.0 for i in range(1, len(prices))]

    def annualized_return(self, daily_returns: List[float]) -> float:
        """Annualise the mean daily return."""
        if not daily_returns:
            return 0.0
        mean_daily = statistics.mean(daily_returns)
        return mean_daily * self.trading_days

    def annualized_volatility(self, daily_returns: List[float]) -> float:
        """Annualise the standard deviation of daily returns."""
        if len(daily_returns) < 2:
            return 0.0
        return statistics.stdev(daily_returns) * math.sqrt(self.trading_days)

    def daily_volatility(self, daily_returns: List[float]) -> float:
        """Standard deviation of daily returns."""
        if len(daily_returns) < 2:
            return 0.0
        return statistics.stdev(daily_returns)

    # -------------------------------------------------------------------
    # Risk-adjusted returns
    # -------------------------------------------------------------------

    def sharpe_ratio(self, annualized_ret: float, annualized_vol: float) -> float:
        """Sharpe Ratio = (R_p - R_f) / sigma_p."""
        if annualized_vol == 0:
            return 0.0
        return (annualized_ret - self.risk_free_rate) / annualized_vol

    def sortino_ratio(
        self,
        daily_returns: List[float],
        annualized_ret: Optional[float] = None,
    ) -> float:
        """Sortino Ratio = (R_p - R_f) / sigma_downside."""
        if not daily_returns:
            return 0.0
        ar = annualized_ret if annualized_ret is not None else self.annualized_return(daily_returns)
        downside = [r for r in daily_returns if r < 0]
        if not downside:
            return 0.0 if ar <= self.risk_free_rate else float("inf")
        downside_vol = statistics.stdev(downside) * math.sqrt(self.trading_days) if len(downside) > 1 else 0.0
        if downside_vol == 0:
            return 0.0
        return (ar - self.risk_free_rate) / downside_vol

    # -------------------------------------------------------------------
    # Beta & Tracking Error
    # -------------------------------------------------------------------

    def beta(
        self,
        portfolio_returns: List[float],
        market_returns: List[float],
    ) -> float:
        """Beta = Cov(R_p, R_m) / Var(R_m)."""
        n = min(len(portfolio_returns), len(market_returns))
        if n < 2:
            return 1.0
        pr = portfolio_returns[:n]
        mr = market_returns[:n]
        cov = self._covariance(pr, mr)
        var_m = self._variance(mr)
        if var_m == 0:
            return 1.0
        return cov / var_m

    def tracking_error(
        self,
        portfolio_returns: List[float],
        benchmark_returns: List[float],
    ) -> float:
        """Tracking Error = annualised std of active returns."""
        n = min(len(portfolio_returns), len(benchmark_returns))
        if n < 2:
            return 0.0
        active = [portfolio_returns[i] - benchmark_returns[i] for i in range(n)]
        return statistics.stdev(active) * math.sqrt(self.trading_days)

    def information_ratio(
        self,
        portfolio_returns: List[float],
        benchmark_returns: List[float],
    ) -> float:
        """Information Ratio = active_return / tracking_error."""
        n = min(len(portfolio_returns), len(benchmark_returns))
        if n < 2:
            return 0.0
        active = [portfolio_returns[i] - benchmark_returns[i] for i in range(n)]
        te = statistics.stdev(active) * math.sqrt(self.trading_days) if len(active) > 1 else 0.0
        if te == 0:
            return 0.0
        active_return = statistics.mean(active) * self.trading_days
        return active_return / te

    # -------------------------------------------------------------------
    # Drawdown
    # -------------------------------------------------------------------

    def max_drawdown(self, prices: List[float]) -> float:
        """Maximum peak-to-trough decline as a fraction (0 to 1)."""
        if not prices:
            return 0.0
        peak = prices[0]
        max_dd = 0.0
        for price in prices:
            if price > peak:
                peak = price
            if peak > 0:
                dd = (peak - price) / peak
                max_dd = max(max_dd, dd)
        return max_dd

    def drawdown_series(self, prices: List[float]) -> List[float]:
        """Full drawdown series (fraction from peak at each point)."""
        if not prices:
            return []
        series = []
        peak = prices[0]
        for price in prices:
            if price > peak:
                peak = price
            series.append((peak - price) / peak if peak > 0 else 0.0)
        return series

    # -------------------------------------------------------------------
    # Correlation
    # -------------------------------------------------------------------

    def correlation_matrix(
        self,
        returns_by_asset: Dict[str, List[float]],
    ) -> Dict[str, Dict[str, float]]:
        """Pairwise correlation matrix for diversification assessment."""
        assets = list(returns_by_asset.keys())
        matrix: Dict[str, Dict[str, float]] = {}
        for a in assets:
            matrix[a] = {}
            for b in assets:
                corr = self._correlation(returns_by_asset[a], returns_by_asset[b])
                matrix[a][b] = round(corr, 4)
        return matrix

    def portfolio_volatility_from_weights(
        self,
        weights: List[float],
        volatilities: List[float],
        correlation_matrix: List[List[float]],
    ) -> float:
        """Compute portfolio volatility from weights, vols, and correlations."""
        n = len(weights)
        variance = 0.0
        for i in range(n):
            for j in range(n):
                variance += (
                    weights[i] * weights[j]
                    * volatilities[i] * volatilities[j]
                    * correlation_matrix[i][j]
                )
        return math.sqrt(max(0, variance))

    # -------------------------------------------------------------------
    # Full calculation
    # -------------------------------------------------------------------

    def calculate_all(
        self,
        portfolio_id: str,
        portfolio_value: float,
        portfolio_prices: List[float],
        benchmark_prices: Optional[List[float]] = None,
        returns_by_asset: Optional[Dict[str, List[float]]] = None,
    ) -> RiskMetricsResult:
        """Calculate all risk metrics for a portfolio."""
        daily_rets = self.calculate_daily_returns(portfolio_prices)
        ann_ret = self.annualized_return(daily_rets)
        ann_vol = self.annualized_volatility(daily_rets)
        d_vol = self.daily_volatility(daily_rets)

        var_95_1d = self.parametric_var(portfolio_value, d_vol, self.z_95, 1)
        var_99_1d = self.parametric_var(portfolio_value, d_vol, self.z_99, 1)
        var_95_10d = self.parametric_var(portfolio_value, d_vol, self.z_95, 10)
        var_99_10d = self.parametric_var(portfolio_value, d_vol, self.z_99, 10)

        sr = self.sharpe_ratio(ann_ret, ann_vol)
        sort_r = self.sortino_ratio(daily_rets, ann_ret)
        mdd = self.max_drawdown(portfolio_prices)

        b = 1.0
        te = 0.0
        ir = 0.0
        if benchmark_prices:
            bench_rets = self.calculate_daily_returns(benchmark_prices)
            b = self.beta(daily_rets, bench_rets)
            te = self.tracking_error(daily_rets, bench_rets)
            ir = self.information_ratio(daily_rets, bench_rets)

        corr = None
        if returns_by_asset:
            corr = self.correlation_matrix(returns_by_asset)

        return RiskMetricsResult(
            portfolio_id=portfolio_id,
            total_value=portfolio_value,
            var_95_1day=round(var_95_1d, 2),
            var_99_1day=round(var_99_1d, 2),
            var_95_10day=round(var_95_10d, 2),
            var_99_10day=round(var_99_10d, 2),
            sharpe_ratio=round(sr, 4),
            sortino_ratio=round(sort_r, 4),
            beta=round(b, 4),
            tracking_error=round(te, 4),
            information_ratio=round(ir, 4),
            max_drawdown=round(mdd, 4),
            annualized_return=round(ann_ret, 4),
            annualized_volatility=round(ann_vol, 4),
            correlation_matrix=corr,
        )

    # -------------------------------------------------------------------
    # Private helpers
    # -------------------------------------------------------------------

    def _covariance(self, x: List[float], y: List[float]) -> float:
        n = min(len(x), len(y))
        if n < 2:
            return 0.0
        mx = sum(x[:n]) / n
        my = sum(y[:n]) / n
        return sum((x[i] - mx) * (y[i] - my) for i in range(n)) / (n - 1)

    def _variance(self, x: List[float]) -> float:
        if len(x) < 2:
            return 0.0
        m = sum(x) / len(x)
        return sum((xi - m) ** 2 for xi in x) / (len(x) - 1)

    def _correlation(self, x: List[float], y: List[float]) -> float:
        n = min(len(x), len(y))
        if n < 2:
            return 0.0
        cov = self._covariance(x[:n], y[:n])
        sx = math.sqrt(self._variance(x[:n]))
        sy = math.sqrt(self._variance(y[:n]))
        if sx == 0 or sy == 0:
            return 0.0
        return cov / (sx * sy)
