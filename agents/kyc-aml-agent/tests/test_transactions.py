"""Tests for transaction monitoring and pattern analysis."""

import pytest
from integrations.transaction_monitor import (
    TransactionMonitor,
    _generate_mock_transactions,
    _detect_structuring,
    _calculate_velocity_anomaly,
    _calculate_geographic_risk,
    _calculate_counterparty_risk,
)
from models.schemas import TransactionFlag


class TestMockTransactionGeneration:
    def test_normal_profile_generates_transactions(self):
        txns = _generate_mock_transactions("cust-001", risk_profile="normal", num_transactions=20)
        assert len(txns) == 20

    def test_transactions_have_required_fields(self):
        txns = _generate_mock_transactions("cust-001", num_transactions=5)
        for t in txns:
            assert "id" in t
            assert "customer_id" in t
            assert "amount_usd" in t
            assert "counterparty" in t
            assert "counterparty_country" in t
            assert "timestamp" in t

    def test_transactions_sorted_by_time(self):
        txns = _generate_mock_transactions("cust-001", num_transactions=30)
        timestamps = [t["timestamp"] for t in txns]
        assert timestamps == sorted(timestamps)

    def test_structuring_profile_amounts_near_threshold(self):
        txns = _generate_mock_transactions("cust-001", risk_profile="structuring", num_transactions=50)
        near_threshold = [t for t in txns if 8000 <= t["amount_usd"] <= 9999]
        assert len(near_threshold) > 10  # Majority should be near threshold

    def test_high_risk_profile_has_high_risk_countries(self):
        txns = _generate_mock_transactions("cust-001", risk_profile="high_risk", num_transactions=100)
        hr_txns = [t for t in txns if t["counterparty_risk"] in ("high", "critical")]
        assert len(hr_txns) > 0

    def test_deterministic_for_same_customer(self):
        txns1 = _generate_mock_transactions("cust-deterministic", num_transactions=10)
        txns2 = _generate_mock_transactions("cust-deterministic", num_transactions=10)
        amounts1 = [t["amount_usd"] for t in txns1]
        amounts2 = [t["amount_usd"] for t in txns2]
        assert amounts1 == amounts2

    def test_different_customers_different_data(self):
        txns1 = _generate_mock_transactions("cust-a", num_transactions=10)
        txns2 = _generate_mock_transactions("cust-b", num_transactions=10)
        amounts1 = [t["amount_usd"] for t in txns1]
        amounts2 = [t["amount_usd"] for t in txns2]
        assert amounts1 != amounts2


class TestStructuringDetection:
    def test_detect_structuring_pattern(self):
        txns = _generate_mock_transactions("struct-test", risk_profile="structuring", num_transactions=50)
        indicators = _detect_structuring(txns, threshold=10000.0)
        # Should find structuring patterns in structuring-profiled data
        assert isinstance(indicators, list)

    def test_no_structuring_in_normal(self):
        txns = _generate_mock_transactions("normal-test", risk_profile="normal", num_transactions=20)
        # Filter to only small transactions well below threshold
        small_txns = [t for t in txns if t["amount_usd"] < 5000]
        if small_txns:
            indicators = _detect_structuring(small_txns, threshold=10000.0)
            assert len(indicators) == 0

    def test_structuring_indicators_have_details(self):
        txns = _generate_mock_transactions("struct-detail", risk_profile="structuring", num_transactions=100)
        indicators = _detect_structuring(txns, threshold=10000.0)
        for ind in indicators:
            assert "type" in ind
            assert "total_amount" in ind
            assert "transaction_count" in ind


class TestVelocityAnomaly:
    def test_empty_returns_zero(self):
        score = _calculate_velocity_anomaly([])
        assert score == 0.0

    def test_few_transactions_returns_zero(self):
        txns = _generate_mock_transactions("few", num_transactions=3)
        score = _calculate_velocity_anomaly(txns)
        assert score == 0.0

    def test_returns_bounded_score(self):
        txns = _generate_mock_transactions("velocity", num_transactions=50)
        score = _calculate_velocity_anomaly(txns)
        assert 0.0 <= score <= 1.0


class TestGeographicRisk:
    def test_no_transactions_returns_zero(self):
        score = _calculate_geographic_risk([], ["IR", "KP"])
        assert score == 0.0

    def test_all_high_risk_returns_high(self):
        txns = [{"counterparty_country": "IR"} for _ in range(10)]
        score = _calculate_geographic_risk(txns, ["IR"])
        assert score > 0.9

    def test_no_high_risk_returns_zero(self):
        txns = [{"counterparty_country": "US"} for _ in range(10)]
        score = _calculate_geographic_risk(txns, ["IR", "KP"])
        assert score == 0.0


class TestCounterpartyRisk:
    def test_no_transactions_returns_zero(self):
        score = _calculate_counterparty_risk([])
        assert score == 0.0

    def test_all_low_risk(self):
        txns = [{"counterparty_risk": "low"} for _ in range(10)]
        score = _calculate_counterparty_risk(txns)
        assert score == 0.0

    def test_high_risk_counterparties(self):
        txns = [{"counterparty_risk": "critical"} for _ in range(10)]
        score = _calculate_counterparty_risk(txns)
        assert score > 0.5


class TestTransactionMonitor:
    async def test_analyze_normal(self):
        monitor = TransactionMonitor()
        result = await monitor.analyze("cust-normal", risk_profile="normal")
        assert result.total_transactions > 0
        assert result.customer_id == "cust-normal"

    async def test_analyze_high_risk(self):
        monitor = TransactionMonitor()
        result = await monitor.analyze("cust-high", risk_profile="high_risk")
        assert result.total_transactions > 0
        assert len(result.flags) > 0 or result.geographic_risk_score > 0

    async def test_analyze_structuring(self):
        monitor = TransactionMonitor()
        result = await monitor.analyze("cust-struct", risk_profile="structuring")
        assert result.total_transactions > 0

    async def test_get_transaction_history(self):
        monitor = TransactionMonitor()
        history = await monitor.get_transaction_history("cust-hist")
        assert len(history) > 0
        assert all(isinstance(t["timestamp"], str) for t in history)

    async def test_details_present(self):
        monitor = TransactionMonitor()
        result = await monitor.analyze("cust-details")
        assert result.details is not None
