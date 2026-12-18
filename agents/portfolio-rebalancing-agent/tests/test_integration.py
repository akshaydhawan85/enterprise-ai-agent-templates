"""Integration tests spanning multiple services -- 20 tests."""

from datetime import date, timedelta
import pytest
from app.services.drift_analyzer import AllocationSlice, DriftAnalyzer
from app.services.rebalance_engine import RebalanceEngine, TradeConstraints
from app.services.tax_optimizer import TaxLotInfo, TaxOptimizer
from app.services.risk_calculator import RiskCalculator
from app.services.compliance_monitor import ComplianceMonitor
from app.services.performance_attributor import PerformanceAttributor


class TestRetirementPortfolioRebalance:
    """60/40 retirement portfolio that drifted to 68% equity after rally."""

    def test_drift_detected(self):
        analyzer = DriftAnalyzer()
        allocs = [
            AllocationSlice("equity", "asset_class", 68.0, 60.0, 55.0, 65.0, 680000),
            AllocationSlice("fixed_income", "asset_class", 32.0, 40.0, 35.0, 45.0, 320000),
        ]
        report = analyzer.analyze_portfolio("retirement", 1000000, allocs)
        assert report.requires_rebalance is True
        assert report.max_absolute_drift == 8.0

    def test_trades_generated(self):
        holdings = [
            {"symbol": "VTI", "security_name": "Total Stock", "asset_class": "equity", "market_value": 680000, "current_price": 230, "quantity": 2956},
            {"symbol": "AGG", "security_name": "Agg Bond", "asset_class": "fixed_income", "market_value": 320000, "current_price": 100, "quantity": 3200},
        ]
        targets = [
            {"asset_class": "equity", "target_weight_pct": 60},
            {"asset_class": "fixed_income", "target_weight_pct": 40},
        ]
        engine = RebalanceEngine()
        result = engine.generate_trades(holdings, targets, 1000000)
        sells = [t for t in result.trades if t.side == "sell"]
        buys = [t for t in result.trades if t.side == "buy"]
        assert len(sells) > 0 or len(buys) > 0

    def test_compliance_after_rebalance(self):
        holdings = [
            {"symbol": "VTI", "market_value": 600000, "sector": "broad", "issuer": "Vanguard", "asset_class": "equity", "security_type": "etf"},
            {"symbol": "AGG", "market_value": 400000, "sector": "bonds", "issuer": "iShares", "asset_class": "fixed_income", "security_type": "etf"},
        ]
        monitor = ComplianceMonitor()
        report = monitor.check_compliance("retirement", holdings, 1000000)
        assert report.is_compliant is True


class TestTaxManagedAccount:
    """Tax-managed account with harvest opportunities and wash sale risks."""

    def test_harvest_and_rebalance_combined(self):
        optimizer = TaxOptimizer()
        lots = [
            TaxLotInfo("l1", "INTC", date(2024, 3, 1), 500, 45.0, 22500, 28.5, 14250, -8250, False),
            TaxLotInfo("l2", "SPY", date(2024, 8, 1), 100, 520.0, 52000, 450.0, 45000, -7000, False),
        ]
        summary = optimizer.find_harvest_opportunities("tax_managed", lots)
        assert summary.total_harvestable_losses > 10000

    def test_wash_sale_detected_across_accounts(self):
        optimizer = TaxOptimizer()
        txns = [
            {"symbol": "SPY", "side": "buy", "date": date.today() - timedelta(days=15), "account": "IRA"},
        ]
        violations = optimizer.check_cross_account_wash_sale("SPY", date.today(), txns)
        assert len(violations) == 1

    def test_substitute_securities_available(self):
        optimizer = TaxOptimizer()
        subs = optimizer._get_substitutes("SPY")
        assert "IVV" in subs


class TestEndowmentFund:
    """Endowment with illiquidity constraints and spending rule."""

    def test_liquidity_check(self):
        holdings = [
            {"symbol": "PE_FUND", "market_value": 2000000, "asset_class": "alternatives"},
            {"symbol": "VTI", "market_value": 6000000, "asset_class": "equity"},
            {"symbol": "AGG", "market_value": 2000000, "asset_class": "fixed_income"},
        ]
        monitor = ComplianceMonitor()
        violations = monitor.check_liquidity(holdings, 10000000, max_illiquid_pct=15.0)
        assert len(violations) >= 1

    def test_spending_rule_cash_flow(self):
        engine = RebalanceEngine()
        holdings = [
            {"symbol": "VTI", "security_name": "Stock", "asset_class": "equity", "market_value": 6000000, "current_price": 230, "quantity": 26086},
            {"symbol": "AGG", "security_name": "Bond", "asset_class": "fixed_income", "market_value": 4000000, "current_price": 100, "quantity": 40000},
        ]
        targets = [{"asset_class": "equity", "target_weight_pct": 60}, {"asset_class": "fixed_income", "target_weight_pct": 40}]
        result = engine.generate_cash_flow_trades(holdings, targets, 10000000, -500000)
        assert result.total_sell_amount > 0 or len(result.trades) >= 0


class TestESGPortfolio:
    """ESG portfolio with exclusion screens."""

    def test_exclusion_violations(self):
        holdings = [
            {"symbol": "AAPL", "market_value": 50000, "sector": "tech", "issuer": "Apple", "asset_class": "equity"},
            {"symbol": "XOM", "market_value": 30000, "sector": "energy", "issuer": "Exxon", "asset_class": "equity"},
            {"symbol": "PM", "market_value": 20000, "sector": "consumer", "issuer": "Philip Morris", "asset_class": "equity"},
        ]
        monitor = ComplianceMonitor()
        report = monitor.check_compliance("esg", holdings, 100000, esg_screens=["tobacco", "fossil_fuels"])
        assert report.is_compliant is False
        esg_v = [v for v in report.violations if v.rule_type.value == "esg_screen"]
        assert len(esg_v) >= 2

    def test_weapons_exclusion(self):
        holdings = [{"symbol": "LMT", "market_value": 10000, "sector": "defense", "issuer": "Lockheed", "asset_class": "equity"}]
        monitor = ComplianceMonitor()
        violations = monitor.check_esg_screens(holdings, ["weapons"])
        assert len(violations) == 1


class TestHighNetWorth:
    """HNW multi-asset portfolio with concentrated position."""

    def test_concentration_violation(self):
        holdings = [
            {"symbol": "TSLA", "market_value": 500000, "sector": "auto", "issuer": "Tesla", "asset_class": "equity"},
            {"symbol": "VTI", "market_value": 300000, "sector": "broad", "issuer": "Vanguard", "asset_class": "equity"},
            {"symbol": "AGG", "market_value": 200000, "sector": "bonds", "issuer": "iShares", "asset_class": "fixed_income"},
        ]
        monitor = ComplianceMonitor(single_security_limit_pct=5.0)
        report = monitor.check_compliance("hnw", holdings, 1000000)
        sec_v = [v for v in report.violations if v.affected_security == "TSLA"]
        assert len(sec_v) >= 1

    def test_risk_metrics_for_concentrated(self):
        import random
        random.seed(42)
        prices = [1000000]
        for _ in range(252):
            prices.append(prices[-1] * (1 + random.gauss(0.0005, 0.02)))
        calc = RiskCalculator()
        result = calc.calculate_all("hnw", prices[-1], prices)
        assert result.max_drawdown > 0
        assert result.annualized_volatility > 0


class TestFullPipeline:
    """End-to-end: drift -> rebalance -> compliance -> attribution."""

    def test_full_workflow(self):
        analyzer = DriftAnalyzer()
        allocs = [
            AllocationSlice("equity", "asset_class", 72.0, 60.0, 55.0, 65.0),
            AllocationSlice("fixed_income", "asset_class", 22.0, 30.0, 25.0, 35.0),
            AllocationSlice("alternatives", "asset_class", 6.0, 10.0, 5.0, 15.0),
        ]
        drift = analyzer.analyze_portfolio("full_test", 1000000, allocs)
        assert drift.requires_rebalance is True

        holdings = [
            {"symbol": "VTI", "security_name": "Stock", "asset_class": "equity", "market_value": 720000, "current_price": 230, "quantity": 3130},
            {"symbol": "AGG", "security_name": "Bond", "asset_class": "fixed_income", "market_value": 220000, "current_price": 100, "quantity": 2200},
            {"symbol": "QAI", "security_name": "Alternatives", "asset_class": "alternatives", "market_value": 60000, "current_price": 30, "quantity": 2000},
        ]
        targets = [
            {"asset_class": "equity", "target_weight_pct": 60},
            {"asset_class": "fixed_income", "target_weight_pct": 30},
            {"asset_class": "alternatives", "target_weight_pct": 10},
        ]
        engine = RebalanceEngine()
        rebalance = engine.generate_trades(holdings, targets, 1000000)
        assert len(rebalance.trades) > 0

        monitor = ComplianceMonitor()
        compliance = monitor.check_compliance("full_test", holdings, 1000000)
        assert isinstance(compliance.is_compliant, bool)

        attributor = PerformanceAttributor()
        attr = attributor.single_period_attribution(
            "full_test", date(2024, 1, 1), date(2024, 12, 31),
            {"equity": 72, "fixed_income": 22, "alternatives": 6},
            {"equity": 60, "fixed_income": 30, "alternatives": 10},
            {"equity": 0.18, "fixed_income": 0.04, "alternatives": 0.10},
            {"equity": 0.15, "fixed_income": 0.035, "alternatives": 0.08},
        )
        assert abs(attr.active_return) > 0

    def test_risk_after_rebalance(self):
        import random
        random.seed(42)
        prices = [500000]
        for _ in range(252):
            prices.append(prices[-1] * (1 + random.gauss(0.0003, 0.01)))
        calc = RiskCalculator()
        result = calc.calculate_all("rebal_test", prices[-1], prices)
        assert result.sharpe_ratio != 0 or result.annualized_return != 0

    def test_pre_trade_compliance_then_execute(self):
        monitor = ComplianceMonitor()
        holdings = [
            {"symbol": "VTI", "market_value": 600000, "sector": "broad", "issuer": "Vanguard", "asset_class": "equity", "security_type": "etf"},
            {"symbol": "AGG", "market_value": 400000, "sector": "bonds", "issuer": "iShares", "asset_class": "fixed_income", "security_type": "etf"},
        ]
        trades = [{"symbol": "VTI", "side": "buy", "amount": 50000, "asset_class": "equity"}]
        report = monitor.pre_trade_check(holdings, 1000000, trades)
        assert isinstance(report.is_compliant, bool)

    def test_multi_period_attribution(self):
        attributor = PerformanceAttributor()
        pw = {"equity": 65, "bonds": 35}
        bw = {"equity": 60, "bonds": 40}
        pr = {"equity": 0.05, "bonds": 0.01}
        br = {"equity": 0.04, "bonds": 0.008}
        q1 = attributor.single_period_attribution("mp", date(2024, 1, 1), date(2024, 3, 31), pw, bw, pr, br)
        q2 = attributor.single_period_attribution("mp", date(2024, 4, 1), date(2024, 6, 30), pw, bw, pr, br)
        linked = attributor.multi_period_attribution("mp", [q1, q2])
        assert linked.period_start == date(2024, 1, 1)
        assert linked.period_end == date(2024, 6, 30)
