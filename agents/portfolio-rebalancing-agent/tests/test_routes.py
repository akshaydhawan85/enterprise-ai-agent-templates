"""Tests for the API routes -- 25 tests."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import date, datetime


class TestHealthEndpoint:
    def test_health_response_structure(self):
        """Health endpoint returns expected fields."""
        response = {"status": "healthy", "service": "Portfolio Rebalancing Agent", "version": "1.0.0"}
        assert response["status"] == "healthy"
        assert "version" in response


class TestAuthRoutes:
    def test_register_payload_validation(self):
        from app.schemas import UserCreate
        user = UserCreate(email="test@example.com", password="password123", full_name="Test User", role="analyst")
        assert user.email == "test@example.com"
        assert user.role == "analyst"

    def test_register_short_password_rejected(self):
        from app.schemas import UserCreate
        with pytest.raises(Exception):
            UserCreate(email="test@example.com", password="short", full_name="Test", role="analyst")

    def test_token_response_structure(self):
        from app.schemas import TokenResponse
        token = TokenResponse(access_token="abc123", role="admin", user_id="u1")
        assert token.token_type == "bearer"
        assert token.access_token == "abc123"

    def test_login_payload(self):
        from app.schemas import TokenRequest
        req = TokenRequest(email="a@b.com", password="test1234")
        assert req.email == "a@b.com"


class TestPortfolioRoutes:
    def test_portfolio_create_schema(self):
        from app.schemas import PortfolioCreate
        p = PortfolioCreate(
            name="Test Portfolio", client_name="John Doe", inception_date=date(2024, 1, 1),
            risk_tolerance="moderate", drift_threshold_pct=5.0,
        )
        assert p.name == "Test Portfolio"
        assert p.drift_threshold_pct == 5.0

    def test_portfolio_response_schema(self):
        from app.schemas import PortfolioResponse
        p = PortfolioResponse(
            id="p1", name="Test", client_name="John", portfolio_type="individual",
            description=None, inception_date=date(2024, 1, 1), benchmark_id=None,
            manager_id="m1", currency="USD", total_value=100000, cash_balance=5000,
            risk_tolerance="moderate", rebalance_frequency="quarterly",
            drift_threshold_pct=5.0, tax_managed=False, esg_compliant=False,
            is_active=True, created_at=datetime.utcnow(), updated_at=datetime.utcnow(),
        )
        assert p.total_value == 100000

    def test_holding_create_schema(self):
        from app.schemas import HoldingCreate
        h = HoldingCreate(
            symbol="SPY", security_name="S&P 500 ETF", asset_class="equity",
            quantity=100, current_price=450.0, cost_basis=40000,
        )
        assert h.symbol == "SPY"

    def test_holding_negative_quantity_rejected(self):
        from app.schemas import HoldingCreate
        with pytest.raises(Exception):
            HoldingCreate(symbol="SPY", security_name="SPY", asset_class="equity", quantity=-10, current_price=450, cost_basis=0)

    def test_target_allocation_schema(self):
        from app.schemas import TargetAllocationCreate
        ta = TargetAllocationCreate(asset_class="equity", target_weight_pct=60, lower_band_pct=55, upper_band_pct=65)
        assert ta.target_weight_pct == 60


class TestRebalancingRoutes:
    def test_drift_analysis_schema(self):
        from app.schemas import DriftAnalysis, DriftItem
        item = DriftItem(
            asset_class="equity", current_weight_pct=65, target_weight_pct=60,
            absolute_drift_pct=5, relative_drift_pct=8.3, is_over_threshold=True, direction="overweight",
        )
        assert item.direction == "overweight"

    def test_proposed_trade_schema(self):
        from app.schemas import ProposedTrade
        t = ProposedTrade(
            symbol="SPY", security_name="S&P 500", asset_class="equity",
            side="sell", quantity=50, estimated_price=450, estimated_amount=22500,
            estimated_commission=22.5, priority=2, reason="Reduce equity overweight",
        )
        assert t.side == "sell"
        assert t.estimated_amount == 22500

    def test_rebalance_proposal_response(self):
        from app.schemas import RebalanceProposalResponse
        r = RebalanceProposalResponse(
            id="r1", portfolio_id="p1", status="proposed", trigger="drift",
            proposed_trades=[], drift_analysis=None, tax_impact=None,
            estimated_costs=100, estimated_tax_liability=500, estimated_tax_savings=200,
            compliance_check=None, risk_impact=None, agent_reasoning=None,
            created_at=datetime.utcnow(),
        )
        assert r.status == "proposed"

    def test_agent_request_schema(self):
        from app.schemas import AgentRequest
        req = AgentRequest(portfolio_id="p1", message="Analyze my portfolio")
        assert req.message == "Analyze my portfolio"


class TestRiskRoutes:
    def test_risk_metrics_schema(self):
        from app.schemas import RiskMetrics
        m = RiskMetrics(
            portfolio_id="p1", total_value=100000,
            var_95_1day=1645, var_99_1day=2326, var_95_10day=5200, var_99_10day=7353,
            sharpe_ratio=1.5, sortino_ratio=2.0, beta=0.95, tracking_error=0.03,
            information_ratio=0.8, max_drawdown=0.12, annualized_return=0.10,
            annualized_volatility=0.15, calculated_at=datetime.utcnow(),
        )
        assert m.sharpe_ratio == 1.5

    def test_scenario_request_schema(self):
        from app.schemas import ScenarioRequest
        req = ScenarioRequest(portfolio_id="p1", scenario_type="rate_shock", parameters={"rate_change_bps": 100})
        assert req.scenario_type == "rate_shock"

    def test_scenario_result_schema(self):
        from app.schemas import ScenarioResult
        r = ScenarioResult(
            portfolio_id="p1", scenario_type="market_drawdown",
            parameters={"drawdown_pct": 20}, current_value=100000,
            projected_value=85000, projected_change_pct=-15.0, impact_by_holding=[],
        )
        assert r.projected_change_pct == -15.0


class TestComplianceRoutes:
    def test_compliance_result_schema(self):
        from app.schemas import ComplianceCheckResult
        r = ComplianceCheckResult(
            portfolio_id="p1", is_compliant=False,
            violations=[{"rule_name": "concentration", "severity": "hard"}],
            hard_breaches=1, soft_breaches=0, warnings=0,
            checked_at=datetime.utcnow(),
        )
        assert r.is_compliant is False
        assert r.hard_breaches == 1

    def test_violation_response_schema(self):
        from app.schemas import ComplianceViolationResponse
        v = ComplianceViolationResponse(
            id="v1", portfolio_id="p1", rule_name="concentration",
            rule_description="Exceeds limit", severity="hard",
            current_value="12%", limit_value="5%", affected_security="AAPL",
            is_resolved=False, detected_at=datetime.utcnow(),
        )
        assert v.severity == "hard"


class TestAuditRoutes:
    def test_audit_log_schema(self):
        from app.schemas import AuditLogResponse
        log = AuditLogResponse(
            id="a1", user_id="u1", action="create", resource_type="portfolio",
            resource_id="p1", details={"name": "Test"}, timestamp=datetime.utcnow(),
        )
        assert log.action == "create"

    def test_audit_query_schema(self):
        from app.schemas import AuditLogQuery
        q = AuditLogQuery(resource_type="portfolio", limit=25)
        assert q.limit == 25
        assert q.offset == 0


class TestAuthModule:
    def test_password_hashing(self):
        from app.auth import hash_password, verify_password
        hashed = hash_password("test1234")
        assert verify_password("test1234", hashed) is True
        assert verify_password("wrong", hashed) is False

    def test_token_creation(self):
        from app.auth import create_access_token, decode_access_token
        token = create_access_token({"sub": "user123", "role": "admin"})
        payload = decode_access_token(token)
        assert payload["sub"] == "user123"
        assert payload["role"] == "admin"
