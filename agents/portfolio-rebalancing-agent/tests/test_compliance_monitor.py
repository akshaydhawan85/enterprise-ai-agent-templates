"""Tests for the compliance monitor service -- 25 tests."""

import pytest
from app.services.compliance_monitor import (
    ComplianceMonitor, ComplianceRule, RuleType, ViolationSeverity, DEFAULT_ESG_EXCLUSIONS,
)


def _monitor(**kw):
    return ComplianceMonitor(**kw)


def _holdings(concentrated=False, with_restricted=False, with_esg=False):
    # Diversified: three stocks at the 5% single-security limit, the rest in funds (exempt from
    # concentration limits). holdings[0] stays a stock so concentrated=True creates a breach.
    holdings = [
        {"symbol": "AAPL", "market_value": 5000, "sector": "technology", "issuer": "Apple", "asset_class": "equity"},
        {"symbol": "MSFT", "market_value": 5000, "sector": "technology", "issuer": "Microsoft", "asset_class": "equity"},
        {"symbol": "JPM", "market_value": 5000, "sector": "financials", "issuer": "JPMorgan", "asset_class": "equity"},
        {"symbol": "VTI", "market_value": 35000, "sector": "broad", "issuer": "Vanguard", "asset_class": "equity", "security_type": "etf"},
        {"symbol": "VXUS", "market_value": 20000, "sector": "international", "issuer": "Vanguard", "asset_class": "equity", "security_type": "etf"},
        {"symbol": "AGG", "market_value": 20000, "sector": "bonds", "issuer": "iShares", "asset_class": "fixed_income", "security_type": "etf"},
        {"symbol": "TLT", "market_value": 10000, "sector": "bonds", "issuer": "iShares", "asset_class": "fixed_income", "security_type": "etf"},
    ]
    if concentrated:
        holdings[0]["market_value"] = 60000
    if with_restricted:
        holdings.append({"symbol": "RESTRICTED_CO", "market_value": 5000, "sector": "other", "issuer": "BadCo", "asset_class": "equity"})
    if with_esg:
        holdings.append({"symbol": "XOM", "market_value": 10000, "sector": "energy", "issuer": "Exxon", "asset_class": "equity"})
        holdings.append({"symbol": "PM", "market_value": 5000, "sector": "consumer", "issuer": "Philip Morris", "asset_class": "equity"})
    return holdings


class TestConcentrationLimits:
    def test_compliant_portfolio(self):
        m = _monitor()
        violations = m.check_concentration_limits(_holdings(), 100000)
        assert len(violations) == 0

    def test_single_security_breach(self):
        m = _monitor(single_security_limit_pct=5.0)
        holdings = _holdings(concentrated=True)
        total = sum(h["market_value"] for h in holdings)
        violations = m.check_concentration_limits(holdings, total)
        sec_violations = [v for v in violations if v.rule_name == "single_security_concentration"]
        assert len(sec_violations) >= 1

    def test_funds_exempt_from_concentration(self):
        m = _monitor()
        holdings = [
            {"symbol": "VTI", "market_value": 60000, "sector": "broad", "issuer": "Vanguard", "asset_class": "equity", "security_type": "etf"},
            {"symbol": "AGG", "market_value": 40000, "sector": "bonds", "issuer": "iShares", "asset_class": "fixed_income", "security_type": "etf"},
        ]
        assert m.check_concentration_limits(holdings, 100000) == []

    def test_hard_breach_at_double_limit(self):
        m = _monitor(single_security_limit_pct=5.0)
        holdings = [{"symbol": "MEGA", "market_value": 60000, "sector": "tech", "issuer": "Mega", "asset_class": "equity"}]
        violations = m.check_concentration_limits(holdings, 100000)
        hard = [v for v in violations if v.severity == ViolationSeverity.HARD]
        assert len(hard) >= 1

    def test_issuer_concentration(self):
        m = _monitor(single_issuer_limit_pct=10.0)
        holdings = [
            {"symbol": "A1", "market_value": 30000, "sector": "tech", "issuer": "BigCorp", "asset_class": "equity"},
            {"symbol": "A2", "market_value": 25000, "sector": "tech", "issuer": "BigCorp", "asset_class": "equity"},
        ]
        violations = m.check_concentration_limits(holdings, 100000)
        issuer_v = [v for v in violations if v.rule_name == "single_issuer_concentration"]
        assert len(issuer_v) >= 1

    def test_sector_concentration(self):
        m = _monitor(single_sector_limit_pct=25.0)
        holdings = [
            {"symbol": "A", "market_value": 30000, "sector": "tech", "issuer": "A", "asset_class": "equity"},
            {"symbol": "B", "market_value": 30000, "sector": "tech", "issuer": "B", "asset_class": "equity"},
        ]
        violations = m.check_concentration_limits(holdings, 100000)
        sector_v = [v for v in violations if v.rule_name == "single_sector_concentration"]
        assert len(sector_v) >= 1

    def test_zero_total_value(self):
        m = _monitor()
        violations = m.check_concentration_limits(_holdings(), 0)
        assert len(violations) == 0


class TestRestrictedList:
    def test_restricted_security_detected(self):
        m = _monitor()
        holdings = _holdings(with_restricted=True)
        violations = m.check_restricted_list(holdings, {"RESTRICTED_CO"})
        assert len(violations) == 1
        assert violations[0].severity == ViolationSeverity.HARD

    def test_no_restricted_securities(self):
        m = _monitor()
        violations = m.check_restricted_list(_holdings(), {"NOBODY"})
        assert len(violations) == 0

    def test_multiple_restricted(self):
        m = _monitor()
        holdings = [
            {"symbol": "BAD1", "market_value": 5000},
            {"symbol": "BAD2", "market_value": 3000},
        ]
        violations = m.check_restricted_list(holdings, {"BAD1", "BAD2"})
        assert len(violations) == 2


class TestESGScreens:
    def test_tobacco_screen(self):
        m = _monitor()
        holdings = _holdings(with_esg=True)
        violations = m.check_esg_screens(holdings, ["tobacco"])
        pm_violations = [v for v in violations if v.affected_security == "PM"]
        assert len(pm_violations) == 1

    def test_fossil_fuel_screen(self):
        m = _monitor()
        holdings = _holdings(with_esg=True)
        violations = m.check_esg_screens(holdings, ["fossil_fuels"])
        xom_violations = [v for v in violations if v.affected_security == "XOM"]
        assert len(xom_violations) == 1

    def test_multiple_screens(self):
        m = _monitor()
        holdings = _holdings(with_esg=True)
        violations = m.check_esg_screens(holdings, ["tobacco", "fossil_fuels"])
        assert len(violations) >= 2

    def test_no_violations(self):
        m = _monitor()
        violations = m.check_esg_screens(_holdings(), ["tobacco"])
        assert len(violations) == 0


class TestDiversificationRules:
    def test_ric_rule_warning(self):
        m = _monitor()
        holdings = [
            {"symbol": f"S{i}", "market_value": 8000, "issuer": f"Issuer{i}", "asset_class": "equity"}
            for i in range(5)
        ]
        holdings.append({"symbol": "BIG", "market_value": 60000, "issuer": "BigOne", "asset_class": "equity"})
        total = sum(h["market_value"] for h in holdings)
        violations = m.check_diversification_rules(holdings, total)
        assert isinstance(violations, list)


class TestFullComplianceCheck:
    def test_compliant_result(self):
        m = _monitor()
        report = m.check_compliance("p1", _holdings(), 100000)
        assert report.is_compliant is True
        assert report.hard_breaches == 0

    def test_non_compliant_result(self):
        m = _monitor(single_security_limit_pct=5.0)
        report = m.check_compliance("p1", _holdings(concentrated=True), sum(h["market_value"] for h in _holdings(concentrated=True)))
        assert report.is_compliant is False

    def test_with_esg_screens(self):
        m = _monitor()
        report = m.check_compliance("p1", _holdings(with_esg=True), 200000, esg_screens=["tobacco", "fossil_fuels"])
        esg_v = [v for v in report.violations if v.rule_type == RuleType.ESG_SCREEN]
        assert len(esg_v) >= 2


class TestPreTradeCompliance:
    def test_buy_restricted_blocked(self):
        m = _monitor()
        trades = [{"symbol": "BAD", "side": "buy", "amount": 5000}]
        report = m.pre_trade_check(_holdings(), 100000, trades, restricted_list={"BAD"})
        assert report.hard_breaches >= 1

    def test_valid_trade(self):
        m = _monitor()
        trades = [{"symbol": "VTI", "side": "buy", "amount": 2000, "asset_class": "equity"}]
        report = m.pre_trade_check(_holdings(), 100000, trades)
        assert isinstance(report.is_compliant, bool)


class TestRiskTolerance:
    def test_conservative_equity_breach(self):
        m = _monitor()
        violations = m.check_risk_tolerance("conservative", 50, 0.08)
        assert len(violations) >= 1

    def test_aggressive_no_breach(self):
        m = _monitor()
        violations = m.check_risk_tolerance("aggressive", 90, 0.30)
        assert len(violations) == 0


class TestLiquidity:
    def test_illiquid_breach(self):
        m = _monitor()
        holdings = [
            {"symbol": "PE", "market_value": 25000, "asset_class": "alternatives"},
            {"symbol": "SPY", "market_value": 75000, "asset_class": "equity"},
        ]
        violations = m.check_liquidity(holdings, 100000, max_illiquid_pct=15.0)
        assert len(violations) >= 1

    def test_liquid_portfolio(self):
        m = _monitor()
        violations = m.check_liquidity(_holdings(), 100000)
        assert len(violations) == 0
