"""Tests for XBRL generation: US GAAP XBRL and UK iXBRL CT600 (xbrl/generator.py)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import date
from decimal import Decimal

import pytest

from xbrl.generator import UK_CT600_TAGS, US_GAAP_TAX_TAGS, XBRLGenerator


@pytest.fixture
def generator() -> XBRLGenerator:
    return XBRLGenerator()


# ---------------------------------------------------------------------------
# Taxonomy tag reference data
# ---------------------------------------------------------------------------
class TestUSGAAPTags:
    def test_sixteen_tags_defined(self):
        assert len(US_GAAP_TAX_TAGS) == 16

    def test_each_tag_has_required_fields(self):
        required = {"tag", "label", "type", "period"}
        for key, info in US_GAAP_TAX_TAGS.items():
            assert required.issubset(info.keys()), f"Missing fields in {key}: {required - info.keys()}"

    def test_tag_prefixed_with_us_gaap(self):
        for key, info in US_GAAP_TAX_TAGS.items():
            tag = info["tag"]
            assert tag.startswith("us-gaap:"), f"Tag {key} does not start with us-gaap: prefix"

    def test_period_types_valid(self):
        for key, info in US_GAAP_TAX_TAGS.items():
            assert info["period"] in ("duration", "instant"), f"Invalid period type for {key}"

    def test_balance_debit_or_credit(self):
        for key, info in US_GAAP_TAX_TAGS.items():
            assert info.get("balance") in ("debit", "credit", None), f"Invalid balance for {key}"

    def test_monetary_and_percent_types(self):
        monetary_count = sum(
            1 for info in US_GAAP_TAX_TAGS.values()
            if "monetaryItemType" in info["type"]
        )
        percent_count = sum(
            1 for info in US_GAAP_TAX_TAGS.values()
            if "percentItemType" in info["type"]
        )
        assert monetary_count >= 14
        assert percent_count >= 1

    def test_key_tags_present(self):
        expected_keys = [
            "income_tax_expense_benefit",
            "current_income_tax_expense_benefit",
            "deferred_income_tax_expense_benefit",
            "current_federal_tax_expense_benefit",
            "deferred_tax_assets_net",
            "deferred_tax_liabilities_net",
            "unrecognized_tax_benefits",
            "income_loss_before_income_taxes",
        ]
        for k in expected_keys:
            assert k in US_GAAP_TAX_TAGS, f"Missing key tag: {k}"


class TestUKCT600Tags:
    def test_eight_tags_defined(self):
        assert len(UK_CT600_TAGS) == 8

    def test_each_tag_has_box_number(self):
        for key, info in UK_CT600_TAGS.items():
            assert "ct600_box" in info, f"Missing ct600_box in {key}"

    def test_tag_prefixed(self):
        for key, info in UK_CT600_TAGS.items():
            tag = info["tag"]
            assert tag.startswith("uk-gaap:") or tag.startswith("uk-ct:"), (
                f"Tag {key} missing uk- prefix: {tag}"
            )

    def test_known_box_numbers(self):
        boxes = {info["ct600_box"] for info in UK_CT600_TAGS.values()}
        expected = {"145", "155", "315", "430", "440", "510", "660", "370"}
        assert boxes == expected

    def test_key_tags_present(self):
        expected = [
            "turnover",
            "trading_profits",
            "total_profits",
            "corporation_tax_chargeable",
            "marginal_relief",
            "tax_payable",
            "rd_enhanced_expenditure",
            "group_relief_claimed",
        ]
        for k in expected:
            assert k in UK_CT600_TAGS, f"Missing UK tag: {k}"


# ---------------------------------------------------------------------------
# US GAAP XBRL instance generation
# ---------------------------------------------------------------------------
class TestUSGAAPGeneration:
    def test_generates_xml_string(self, generator: XBRLGenerator):
        xml_str = generator.generate_us_gaap_instance(
            entity_name="Test Corp",
            entity_cik="0001234567",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={"income_tax_expense_benefit": Decimal("5000000")},
        )
        assert isinstance(xml_str, str)
        assert "<?xml" in xml_str

    def test_contains_entity_info(self, generator: XBRLGenerator):
        xml_str = generator.generate_us_gaap_instance(
            entity_name="Acme Inc",
            entity_cik="0009876543",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={"income_tax_expense_benefit": Decimal("100000")},
        )
        assert "Acme Inc" in xml_str
        assert "0009876543" in xml_str

    def test_contains_period_dates(self, generator: XBRLGenerator):
        xml_str = generator.generate_us_gaap_instance(
            entity_name="Test Corp",
            entity_cik="0001234567",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={},
        )
        assert "2025-01-01" in xml_str
        assert "2025-12-31" in xml_str

    def test_contains_schema_ref(self, generator: XBRLGenerator):
        xml_str = generator.generate_us_gaap_instance(
            entity_name="Test Corp",
            entity_cik="0001234567",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={},
        )
        assert "us-gaap-2024.xsd" in xml_str

    def test_duration_context_created(self, generator: XBRLGenerator):
        xml_str = generator.generate_us_gaap_instance(
            entity_name="Test Corp",
            entity_cik="0001234567",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={"income_tax_expense_benefit": Decimal("100000")},
        )
        assert "FY_Duration" in xml_str
        assert "startDate" in xml_str
        assert "endDate" in xml_str

    def test_instant_context_created(self, generator: XBRLGenerator):
        xml_str = generator.generate_us_gaap_instance(
            entity_name="Test Corp",
            entity_cik="0001234567",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={"deferred_tax_assets_net": Decimal("750000")},
        )
        assert "FY_Instant" in xml_str
        assert "instant" in xml_str.lower()

    def test_monetary_unit_created(self, generator: XBRLGenerator):
        xml_str = generator.generate_us_gaap_instance(
            entity_name="Test Corp",
            entity_cik="0001234567",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            currency="USD",
            line_items={"income_tax_expense_benefit": Decimal("100000")},
        )
        assert "iso4217:USD" in xml_str
        assert "U_USD" in xml_str

    def test_percent_unit_created(self, generator: XBRLGenerator):
        xml_str = generator.generate_us_gaap_instance(
            entity_name="Test Corp",
            entity_cik="0001234567",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={"effective_income_tax_rate_reconciliation": Decimal("0.21")},
        )
        assert "U_Pure" in xml_str
        assert "xbrli:pure" in xml_str

    def test_fact_values_rendered(self, generator: XBRLGenerator):
        xml_str = generator.generate_us_gaap_instance(
            entity_name="Test Corp",
            entity_cik="0001234567",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={
                "income_tax_expense_benefit": Decimal("5000000"),
                "current_federal_tax_expense_benefit": Decimal("3000000"),
                "deferred_tax_assets_net": Decimal("1200000"),
            },
        )
        assert "5000000" in xml_str
        assert "3000000" in xml_str
        assert "1200000" in xml_str

    def test_unknown_line_items_skipped(self, generator: XBRLGenerator):
        xml_str = generator.generate_us_gaap_instance(
            entity_name="Test Corp",
            entity_cik="0001234567",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={
                "income_tax_expense_benefit": Decimal("100000"),
                "totally_bogus_tag": Decimal("999999"),
            },
        )
        assert "100000" in xml_str
        assert "999999" not in xml_str

    def test_custom_currency(self, generator: XBRLGenerator):
        xml_str = generator.generate_us_gaap_instance(
            entity_name="Test Corp",
            entity_cik="0001234567",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            currency="EUR",
            line_items={"income_tax_expense_benefit": Decimal("100000")},
        )
        assert "iso4217:EUR" in xml_str
        assert "U_EUR" in xml_str

    def test_full_16_line_items(self, generator: XBRLGenerator):
        """Generate with all 16 taxonomy tags populated."""
        items = {key: Decimal(str((i + 1) * 100000)) for i, key in enumerate(US_GAAP_TAX_TAGS)}
        xml_str = generator.generate_us_gaap_instance(
            entity_name="Full Corp",
            entity_cik="0001111111",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items=items,
        )
        # Every tag should appear
        for key, info in US_GAAP_TAX_TAGS.items():
            assert info["tag"] in xml_str, f"Tag {info['tag']} not in output"


# ---------------------------------------------------------------------------
# UK iXBRL CT600 generation
# ---------------------------------------------------------------------------
class TestUKiXBRLGeneration:
    def test_generates_html_string(self, generator: XBRLGenerator):
        html = generator.generate_uk_ixbrl(
            entity_name="UK Test Ltd",
            company_number="12345678",
            utr="1234567890",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={"turnover": Decimal("10000000")},
        )
        assert isinstance(html, str)
        assert "<?xml" in html
        assert "<html" in html

    def test_contains_entity_info(self, generator: XBRLGenerator):
        html = generator.generate_uk_ixbrl(
            entity_name="Brit Holdings plc",
            company_number="99887766",
            utr="0987654321",
            period_start=date(2025, 4, 1),
            period_end=date(2026, 3, 31),
            line_items={"turnover": Decimal("5000000")},
        )
        assert "Brit Holdings plc" in html
        assert "99887766" in html
        assert "0987654321" in html

    def test_contains_period_dates(self, generator: XBRLGenerator):
        html = generator.generate_uk_ixbrl(
            entity_name="UK Ltd",
            company_number="12345678",
            utr="1234567890",
            period_start=date(2025, 4, 1),
            period_end=date(2026, 3, 31),
            line_items={},
        )
        assert "2025-04-01" in html
        assert "2026-03-31" in html

    def test_contains_ixbrl_namespaces(self, generator: XBRLGenerator):
        html = generator.generate_uk_ixbrl(
            entity_name="UK Ltd",
            company_number="12345678",
            utr="1234567890",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={},
        )
        assert "xmlns:ix=" in html
        assert "xmlns:uk-gaap=" in html
        assert "xmlns:uk-ct=" in html

    def test_contains_hmrc_schema(self, generator: XBRLGenerator):
        html = generator.generate_uk_ixbrl(
            entity_name="UK Ltd",
            company_number="12345678",
            utr="1234567890",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={},
        )
        assert "xbrl.hmrc.gov.uk" in html
        assert "ct-2024.xsd" in html

    def test_ix_non_fraction_tags_rendered(self, generator: XBRLGenerator):
        html = generator.generate_uk_ixbrl(
            entity_name="UK Ltd",
            company_number="12345678",
            utr="1234567890",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={
                "turnover": Decimal("10000000"),
                "trading_profits": Decimal("3000000"),
                "corporation_tax_chargeable": Decimal("750000"),
            },
        )
        assert "ix:nonFraction" in html
        assert "10000000" in html
        assert "3000000" in html
        assert "750000" in html

    def test_ct600_box_numbers_in_output(self, generator: XBRLGenerator):
        html = generator.generate_uk_ixbrl(
            entity_name="UK Ltd",
            company_number="12345678",
            utr="1234567890",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={
                "turnover": Decimal("10000000"),
                "tax_payable": Decimal("500000"),
            },
        )
        assert "145" in html  # turnover box
        assert "510" in html  # tax payable box

    def test_table_structure(self, generator: XBRLGenerator):
        html = generator.generate_uk_ixbrl(
            entity_name="UK Ltd",
            company_number="12345678",
            utr="1234567890",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={"turnover": Decimal("5000000")},
        )
        assert "<table" in html
        assert "Description" in html
        assert "CT600 Box" in html

    def test_disclaimer_present(self, generator: XBRLGenerator):
        html = generator.generate_uk_ixbrl(
            entity_name="UK Ltd",
            company_number="12345678",
            utr="1234567890",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={},
        )
        assert "review purposes" in html
        assert "verification" in html.lower()

    def test_gbp_currency(self, generator: XBRLGenerator):
        html = generator.generate_uk_ixbrl(
            entity_name="UK Ltd",
            company_number="12345678",
            utr="1234567890",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            currency="GBP",
            line_items={"turnover": Decimal("5000000")},
        )
        assert "iso4217:GBP" in html
        assert "U_GBP" in html

    def test_unknown_line_items_skipped(self, generator: XBRLGenerator):
        html = generator.generate_uk_ixbrl(
            entity_name="UK Ltd",
            company_number="12345678",
            utr="1234567890",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={
                "turnover": Decimal("5000000"),
                "nonexistent_tag": Decimal("999"),
            },
        )
        assert "5000000" in html
        assert ">999</ix:nonFraction>" not in html  # bare "999" also matches the w3.org/1999 namespace URLs

    def test_full_8_line_items(self, generator: XBRLGenerator):
        items = {key: Decimal(str((i + 1) * 50000)) for i, key in enumerate(UK_CT600_TAGS)}
        html = generator.generate_uk_ixbrl(
            entity_name="Full UK Ltd",
            company_number="11111111",
            utr="9999999999",
            period_start=date(2025, 4, 1),
            period_end=date(2026, 3, 31),
            line_items=items,
        )
        for key, info in UK_CT600_TAGS.items():
            assert info["tag"] in html, f"Tag {info['tag']} not in output"
            assert info["label"] in html, f"Label {info['label']} not in output"


# ---------------------------------------------------------------------------
# Line item mapping
# ---------------------------------------------------------------------------
class TestLineItemMapping:
    def test_us_gaap_mapping(self, generator: XBRLGenerator):
        raw = {
            "Total Tax Expense": Decimal("5000000"),
            "Current Federal Tax": Decimal("3000000"),
            "Deferred Tax Expense": Decimal("2000000"),
            "State Tax Amount": Decimal("500000"),
        }
        mapped = generator.map_line_items("us-gaap", raw)
        assert "income_tax_expense_benefit" in mapped
        assert "current_federal_tax_expense_benefit" in mapped
        assert "deferred_income_tax_expense_benefit" in mapped
        assert "current_state_and_local_tax_expense_benefit" in mapped

    def test_uk_ct600_mapping(self, generator: XBRLGenerator):
        raw = {
            "Revenue / Turnover": Decimal("10000000"),
            "Adjusted Trading Profits": Decimal("3000000"),
            "R&D Enhanced Expenditure": Decimal("200000"),
        }
        mapped = generator.map_line_items("uk-ct600", raw)
        assert "turnover" in mapped
        assert "trading_profits" in mapped
        assert "rd_enhanced_expenditure" in mapped

    def test_mapping_case_insensitive(self, generator: XBRLGenerator):
        raw = {"TOTAL TAX EXPENSE": Decimal("1000000")}
        mapped = generator.map_line_items("us-gaap", raw)
        assert "income_tax_expense_benefit" in mapped

    def test_unmapped_items_excluded(self, generator: XBRLGenerator):
        raw = {"Random Gibberish Value": Decimal("999")}
        mapped = generator.map_line_items("us-gaap", raw)
        assert len(mapped) == 0

    def test_pretax_income_mapping(self, generator: XBRLGenerator):
        raw = {"Pretax Income": Decimal("10000000")}
        mapped = generator.map_line_items("us-gaap", raw)
        assert "income_loss_before_income_taxes" in mapped
        assert mapped["income_loss_before_income_taxes"] == Decimal("10000000")

    def test_utb_mapping(self, generator: XBRLGenerator):
        raw = {"Uncertain Tax Position Reserve (ASC 740)": Decimal("250000")}
        mapped = generator.map_line_items("us-gaap", raw)
        assert "unrecognized_tax_benefits" in mapped

    def test_dta_dtl_mapping(self, generator: XBRLGenerator):
        raw = {
            "DTA Net Amount": Decimal("800000"),
            "Deferred Tax Liabilities": Decimal("600000"),
        }
        mapped = generator.map_line_items("us-gaap", raw)
        assert "deferred_tax_assets_net" in mapped
        assert "deferred_tax_liabilities_net" in mapped


# ---------------------------------------------------------------------------
# Taxonomy tag retrieval
# ---------------------------------------------------------------------------
class TestGetTaxonomyTags:
    def test_us_gaap_returns_full_dict(self, generator: XBRLGenerator):
        tags = generator.get_taxonomy_tags("us-gaap")
        assert tags is US_GAAP_TAX_TAGS
        assert len(tags) == 16

    def test_uk_ct600_returns_full_dict(self, generator: XBRLGenerator):
        tags = generator.get_taxonomy_tags("uk-ct600")
        assert tags is UK_CT600_TAGS
        assert len(tags) == 8

    def test_unknown_taxonomy_returns_empty(self, generator: XBRLGenerator):
        tags = generator.get_taxonomy_tags("ifrs")
        assert tags == {}

    def test_empty_string_returns_empty(self, generator: XBRLGenerator):
        tags = generator.get_taxonomy_tags("")
        assert tags == {}
