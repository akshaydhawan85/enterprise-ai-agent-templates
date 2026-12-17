"""Tests for the OECD transfer pricing engine (rules/transfer_pricing.py)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from rules.transfer_pricing import InterquartileRange, TransferPricingEngine


@pytest.fixture
def tp() -> TransferPricingEngine:
    return TransferPricingEngine()


# ---------------------------------------------------------------------------
# InterquartileRange dataclass
# ---------------------------------------------------------------------------
class TestInterquartileRange:
    def test_contains_within_iqr(self):
        iqr = InterquartileRange(
            minimum=Decimal("1"), q1=Decimal("3"), median=Decimal("5"),
            q3=Decimal("7"), maximum=Decimal("10"),
        )
        assert iqr.contains(Decimal("5"))
        assert iqr.contains(Decimal("3"))
        assert iqr.contains(Decimal("7"))

    def test_not_in_iqr_but_in_full_range(self):
        iqr = InterquartileRange(
            minimum=Decimal("1"), q1=Decimal("3"), median=Decimal("5"),
            q3=Decimal("7"), maximum=Decimal("10"),
        )
        assert not iqr.contains(Decimal("2"))
        assert iqr.in_full_range(Decimal("2"))

    def test_outside_full_range(self):
        iqr = InterquartileRange(
            minimum=Decimal("1"), q1=Decimal("3"), median=Decimal("5"),
            q3=Decimal("7"), maximum=Decimal("10"),
        )
        assert not iqr.in_full_range(Decimal("11"))
        assert not iqr.in_full_range(Decimal("0"))


# ---------------------------------------------------------------------------
# Method selection (best method rule)
# ---------------------------------------------------------------------------
class TestMethodSelection:
    def test_tangible_goods_primary_is_cup(self, tp: TransferPricingEngine):
        result = tp.analyze_transaction(
            transaction_type="tangible_goods",
            related_party_country="DE",
            tested_party_country="US",
            transaction_amount=Decimal("5000000"),
        )
        assert result["selected_method"]["primary_method"] == "CUP"

    def test_services_primary_is_cup(self, tp: TransferPricingEngine):
        result = tp.analyze_transaction(
            transaction_type="services",
            related_party_country="UK",
            tested_party_country="SG",
            transaction_amount=Decimal("1000000"),
        )
        assert result["selected_method"]["primary_method"] == "CUP"

    def test_intangibles_primary_is_cup(self, tp: TransferPricingEngine):
        result = tp.analyze_transaction(
            transaction_type="intangibles",
            related_party_country="US",
            tested_party_country="IE",
            transaction_amount=Decimal("10000000"),
        )
        assert result["selected_method"]["primary_method"] == "CUP"

    def test_cost_sharing_primary_is_profit_split(self, tp: TransferPricingEngine):
        result = tp.analyze_transaction(
            transaction_type="cost_sharing",
            related_party_country="US",
            tested_party_country="DE",
            transaction_amount=Decimal("20000000"),
        )
        assert result["selected_method"]["primary_method"] == "profit_split"

    def test_financial_primary_is_cup(self, tp: TransferPricingEngine):
        result = tp.analyze_transaction(
            transaction_type="financial",
            related_party_country="US",
            tested_party_country="SG",
            transaction_amount=Decimal("50000000"),
        )
        assert result["selected_method"]["primary_method"] == "CUP"


# ---------------------------------------------------------------------------
# Benchmark analysis
# ---------------------------------------------------------------------------
class TestBenchmarkAnalysis:
    def test_within_iqr_is_arms_length(self, tp: TransferPricingEngine):
        result = tp.analyze_transaction(
            transaction_type="tangible_goods",
            related_party_country="DE",
            tested_party_country="US",
            transaction_amount=Decimal("1000000"),
            pli="operating_margin",
            tested_pli_value=Decimal("4.0"),
        )
        assert result["tested_party_result"]["within_interquartile_range"] is True
        assert result["tested_party_result"]["compliance_status"] == "arm_s_length"
        assert result["risk_level"] == "low"

    def test_outside_iqr_in_full_range(self, tp: TransferPricingEngine):
        result = tp.analyze_transaction(
            transaction_type="tangible_goods",
            related_party_country="DE",
            tested_party_country="US",
            transaction_amount=Decimal("1000000"),
            pli="operating_margin",
            tested_pli_value=Decimal("1.5"),  # between min (1.0) and q1 (2.5)
        )
        assert result["tested_party_result"]["within_interquartile_range"] is False
        assert result["tested_party_result"]["within_full_range"] is True
        assert result["tested_party_result"]["compliance_status"] == "acceptable_with_documentation"

    def test_outside_full_range_requires_adjustment(self, tp: TransferPricingEngine):
        result = tp.analyze_transaction(
            transaction_type="tangible_goods",
            related_party_country="DE",
            tested_party_country="US",
            transaction_amount=Decimal("1000000"),
            pli="operating_margin",
            tested_pli_value=Decimal("15.0"),  # above max (12.0)
        )
        assert result["tested_party_result"]["within_full_range"] is False
        assert result["tested_party_result"]["compliance_status"] == "adjustment_required"
        assert result["risk_level"] == "high"

    def test_adjustment_computed(self, tp: TransferPricingEngine):
        result = tp.analyze_transaction(
            transaction_type="services",
            related_party_country="US",
            tested_party_country="UK",
            transaction_amount=Decimal("2000000"),
            pli="operating_margin",
            tested_pli_value=Decimal("3.0"),  # below q1 (5.0)
        )
        adj = result["tested_party_result"]["recommended_adjustment"]
        assert adj is not None
        # Adjustment = (median - actual) / 100 * amount = (8.0 - 3.0) / 100 * 2M = 100K
        assert Decimal(adj) == Decimal("100000.00")

    def test_no_pli_value_gives_recommendation(self, tp: TransferPricingEngine):
        result = tp.analyze_transaction(
            transaction_type="tangible_goods",
            related_party_country="DE",
            tested_party_country="US",
            transaction_amount=Decimal("1000000"),
        )
        assert "Provide the tested party" in result["recommendation"]
        assert "tested_party_result" not in result


# ---------------------------------------------------------------------------
# Documentation requirements (BEPS Action 13)
# ---------------------------------------------------------------------------
class TestDocumentation:
    def test_master_and_local_file_required(self, tp: TransferPricingEngine):
        result = tp.analyze_transaction(
            transaction_type="services",
            related_party_country="US",
            tested_party_country="DE",
            transaction_amount=Decimal("1000000"),
        )
        docs = result["documentation_requirements"]
        assert docs["master_file"]["required"] is True
        assert docs["local_file"]["required"] is True

    def test_cbcr_required_above_threshold(self, tp: TransferPricingEngine):
        result = tp.analyze_transaction(
            transaction_type="services",
            related_party_country="US",
            tested_party_country="DE",
            transaction_amount=Decimal("800000000"),
        )
        assert result["documentation_requirements"]["country_by_country_report"]["required"] is True

    def test_cbcr_not_required_below_threshold(self, tp: TransferPricingEngine):
        result = tp.analyze_transaction(
            transaction_type="services",
            related_party_country="US",
            tested_party_country="DE",
            transaction_amount=Decimal("500000"),
        )
        assert result["documentation_requirements"]["country_by_country_report"]["required"] is False


# ---------------------------------------------------------------------------
# Method info
# ---------------------------------------------------------------------------
class TestMethodInfo:
    def test_list_methods_returns_five(self, tp: TransferPricingEngine):
        methods = tp.list_methods()
        assert len(methods) == 5
        codes = {m["code"] for m in methods}
        assert codes == {"CUP", "resale_price", "cost_plus", "TNMM", "profit_split"}

    def test_get_method_info(self, tp: TransferPricingEngine):
        info = tp.get_method_info("TNMM")
        assert info is not None
        assert "Transactional Net Margin" in info["name"]

    def test_unknown_method_returns_none(self, tp: TransferPricingEngine):
        assert tp.get_method_info("FAKE") is None
