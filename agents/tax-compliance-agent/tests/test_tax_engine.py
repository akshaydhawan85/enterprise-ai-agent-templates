"""Tests for the multi-jurisdiction tax rules engine (rules/engine.py)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from rules.engine import TaxRulesEngine


@pytest.fixture
def engine() -> TaxRulesEngine:
    return TaxRulesEngine()


# ---------------------------------------------------------------------------
# Jurisdiction info
# ---------------------------------------------------------------------------
class TestJurisdictionInfo:
    def test_us_fed_exists(self, engine: TaxRulesEngine):
        info = engine.get_jurisdiction_info("US-FED")
        assert info["code"] == "US-FED"
        assert info["country_code"] == "US"
        assert "corporate_income" in info["tax_types"]

    def test_uk_exists(self, engine: TaxRulesEngine):
        info = engine.get_jurisdiction_info("UK")
        assert info["name"] == "United Kingdom"
        assert info["country_code"] == "GB"

    def test_germany_exists(self, engine: TaxRulesEngine):
        info = engine.get_jurisdiction_info("DE")
        assert "KStG" in str(info.get("tax_types", {})) or info["code"] == "DE"

    def test_singapore_exists(self, engine: TaxRulesEngine):
        info = engine.get_jurisdiction_info("SG")
        assert info["code"] == "SG"

    def test_unknown_jurisdiction(self, engine: TaxRulesEngine):
        info = engine.get_jurisdiction_info("XX")
        assert "error" in info

    def test_all_state_jurisdictions(self, engine: TaxRulesEngine):
        for code in ("US-CA", "US-NY", "US-TX", "US-DE", "US-IL"):
            info = engine.get_jurisdiction_info(code)
            assert "error" not in info, f"{code} not found"
            assert info["country_code"] == "US"

    def test_state_parent_codes(self, engine: TaxRulesEngine):
        for code in ("US-CA", "US-NY", "US-TX", "US-DE", "US-IL"):
            info = engine.get_jurisdiction_info(code)
            assert info.get("parent_code") == "US-FED"


# ---------------------------------------------------------------------------
# Tax rate calculation
# ---------------------------------------------------------------------------
class TestTaxCalculation:
    def test_us_fed_corporate_rate(self, engine: TaxRulesEngine):
        result = engine.calculate_tax(
            jurisdiction_code="US-FED",
            tax_type="corporate_income",
            taxable_income=Decimal("1000000"),
        )
        assert "error" not in result
        assert result["rate_details"]["statutory_rate"] == "21"
        liability = Decimal(result["net_tax_liability"])
        assert liability == Decimal("210000.00")

    def test_us_ca_corporate_rate(self, engine: TaxRulesEngine):
        result = engine.calculate_tax(
            jurisdiction_code="US-CA",
            tax_type="corporate_income",
            taxable_income=Decimal("500000"),
        )
        expected = (Decimal("500000") * Decimal("8.84") / Decimal("100")).quantize(Decimal("0.01"))
        assert Decimal(result["net_tax_liability"]) == expected

    def test_us_ny_corporate_rate(self, engine: TaxRulesEngine):
        result = engine.calculate_tax(
            jurisdiction_code="US-NY",
            tax_type="corporate_income",
            taxable_income=Decimal("1000000"),
        )
        assert Decimal(result["net_tax_liability"]) == Decimal("72500.00")

    def test_uk_corporate_rate(self, engine: TaxRulesEngine):
        result = engine.calculate_tax(
            jurisdiction_code="UK",
            tax_type="corporate_income",
            taxable_income=Decimal("2000000"),
        )
        assert Decimal(result["net_tax_liability"]) == Decimal("500000.00")

    def test_de_combined_rate(self, engine: TaxRulesEngine):
        result = engine.calculate_tax(
            jurisdiction_code="DE",
            tax_type="corporate_income",
            taxable_income=Decimal("1000000"),
        )
        assert Decimal(result["net_tax_liability"]) == Decimal("298300.00")

    def test_sg_corporate_rate(self, engine: TaxRulesEngine):
        result = engine.calculate_tax(
            jurisdiction_code="SG",
            tax_type="corporate_income",
            taxable_income=Decimal("1000000"),
        )
        assert Decimal(result["net_tax_liability"]) == Decimal("170000.00")

    def test_deductions_reduce_taxable_income(self, engine: TaxRulesEngine):
        result = engine.calculate_tax(
            jurisdiction_code="US-FED",
            tax_type="corporate_income",
            taxable_income=Decimal("1000000"),
            deductions={"depreciation": Decimal("200000")},
        )
        assert result["adjusted_taxable_income"] == "800000"
        assert Decimal(result["net_tax_liability"]) == Decimal("168000.00")

    def test_credits_reduce_tax(self, engine: TaxRulesEngine):
        result = engine.calculate_tax(
            jurisdiction_code="US-FED",
            tax_type="corporate_income",
            taxable_income=Decimal("1000000"),
            credits={"foreign_tax_credit": Decimal("50000")},
        )
        assert Decimal(result["net_tax_liability"]) == Decimal("160000.00")

    def test_credits_cannot_go_negative(self, engine: TaxRulesEngine):
        result = engine.calculate_tax(
            jurisdiction_code="US-FED",
            tax_type="corporate_income",
            taxable_income=Decimal("100000"),
            credits={"huge_credit": Decimal("999999")},
        )
        assert Decimal(result["net_tax_liability"]) == Decimal("0.00")

    def test_unknown_jurisdiction_returns_error(self, engine: TaxRulesEngine):
        result = engine.calculate_tax(
            jurisdiction_code="ZZ",
            tax_type="corporate_income",
            taxable_income=Decimal("100000"),
        )
        assert "error" in result

    def test_authority_citation_present(self, engine: TaxRulesEngine):
        result = engine.calculate_tax(
            jurisdiction_code="US-FED",
            tax_type="corporate_income",
            taxable_income=Decimal("1000000"),
        )
        assert "IRC" in result.get("authority", "")

    def test_us_tx_margin_tax(self, engine: TaxRulesEngine):
        result = engine.calculate_tax(
            jurisdiction_code="US-TX",
            tax_type="corporate_income",
            taxable_income=Decimal("5000000"),
        )
        assert Decimal(result["net_tax_liability"]) == Decimal("37500.00")

    def test_us_il_combined_rate(self, engine: TaxRulesEngine):
        result = engine.calculate_tax(
            jurisdiction_code="US-IL",
            tax_type="corporate_income",
            taxable_income=Decimal("1000000"),
        )
        assert Decimal(result["net_tax_liability"]) == Decimal("95000.00")


# ---------------------------------------------------------------------------
# Rule search
# ---------------------------------------------------------------------------
class TestRuleSearch:
    def test_search_gilti(self, engine: TaxRulesEngine):
        results = engine.search_rules("US-FED", "GILTI")
        assert len(results) > 0
        refs = [r["citation_ref"] for r in results]
        assert any("951A" in ref for ref in refs)

    def test_search_transfer_pricing(self, engine: TaxRulesEngine):
        results = engine.search_rules("US-FED", "transfer pricing")
        assert len(results) >= 2  # statute + regulation

    def test_search_by_authority_type(self, engine: TaxRulesEngine):
        results = engine.search_rules("US-FED", "transfer pricing", "regulation")
        assert all(r["authority_type"] == "regulation" for r in results)

    def test_search_uk_rd(self, engine: TaxRulesEngine):
        results = engine.search_rules("UK", "R&D")
        assert len(results) > 0

    def test_search_de_participation_exemption(self, engine: TaxRulesEngine):
        results = engine.search_rules("DE", "participation exemption")
        assert any("KStG" in r["citation_ref"] for r in results)

    def test_search_sg_startup(self, engine: TaxRulesEngine):
        results = engine.search_rules("SG", "startup exemption")
        assert len(results) > 0

    def test_search_oecd_beps(self, engine: TaxRulesEngine):
        results = engine.search_rules("INTL", "BEPS")
        assert len(results) > 0
        assert any("OECD" in r["citation_ref"] for r in results)

    def test_search_case_law(self, engine: TaxRulesEngine):
        results = engine.search_rules("US-FED", "Altera cost sharing")
        assert any("case_law" == r["authority_type"] for r in results)

    def test_no_results_for_unknown_topic(self, engine: TaxRulesEngine):
        results = engine.search_rules("US-FED", "quantum flux capacitor")
        assert len(results) == 0
