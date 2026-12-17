"""Tests for the bilateral treaty network (rules/treaty_network.py)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from rules.treaty_network import TreatyNetwork, _treaty_key


@pytest.fixture
def treaties() -> TreatyNetwork:
    return TreatyNetwork()


# ---------------------------------------------------------------------------
# Treaty key canonical ordering
# ---------------------------------------------------------------------------
class TestTreatyKey:
    def test_alphabetical_ordering(self):
        assert _treaty_key("US", "GB") == "GB-US"
        assert _treaty_key("GB", "US") == "GB-US"

    def test_same_country(self):
        assert _treaty_key("DE", "DE") == "DE-DE"

    def test_case_insensitive(self):
        assert _treaty_key("us", "gb") == "GB-US"


# ---------------------------------------------------------------------------
# Treaty existence — all 11 treaties
# ---------------------------------------------------------------------------
class TestTreatyExistence:
    EXPECTED_TREATIES = [
        ("US", "GB"),
        ("US", "DE"),
        ("US", "CA"),
        ("US", "JP"),
        ("US", "SG"),
        ("US", "CN"),
        ("US", "IN"),
        ("GB", "DE"),
        ("GB", "SG"),
        ("US", "NL"),
        ("US", "CH"),
    ]

    @pytest.mark.parametrize("a,b", EXPECTED_TREATIES)
    def test_treaty_exists(self, treaties: TreatyNetwork, a: str, b: str):
        result = treaties.lookup(a, b)
        assert result["treaty_exists"] is True
        assert "treaty_name" in result

    def test_nonexistent_treaty(self, treaties: TreatyNetwork):
        result = treaties.lookup("US", "ZW")
        assert result["treaty_exists"] is False


# ---------------------------------------------------------------------------
# WHT rates — dividends
# ---------------------------------------------------------------------------
class TestDividendRates:
    def test_us_uk_80pct_ownership(self, treaties: TreatyNetwork):
        rate = treaties.get_wht_rate("US", "GB", "dividends", ownership_pct=Decimal("85"))
        assert Decimal(rate["rate"]) == Decimal("0")

    def test_us_uk_substantial_holding(self, treaties: TreatyNetwork):
        rate = treaties.get_wht_rate("US", "GB", "dividends", ownership_pct=Decimal("25"))
        assert Decimal(rate["rate"]) == Decimal("5")

    def test_us_uk_portfolio(self, treaties: TreatyNetwork):
        rate = treaties.get_wht_rate("US", "GB", "dividends", ownership_pct=Decimal("5"))
        assert Decimal(rate["rate"]) == Decimal("15")

    def test_us_japan_50pct(self, treaties: TreatyNetwork):
        rate = treaties.get_wht_rate("US", "JP", "dividends", ownership_pct=Decimal("55"))
        assert Decimal(rate["rate"]) == Decimal("0")

    def test_us_china_flat_10(self, treaties: TreatyNetwork):
        rate = treaties.get_wht_rate("US", "CN", "dividends", ownership_pct=Decimal("100"))
        assert Decimal(rate["rate"]) == Decimal("10")


# ---------------------------------------------------------------------------
# WHT rates — interest
# ---------------------------------------------------------------------------
class TestInterestRates:
    def test_us_uk_interest_exempt(self, treaties: TreatyNetwork):
        result = treaties.lookup("US", "GB", "interest")
        assert result["provision"]["rate"] == Decimal("0")

    def test_us_sg_interest(self, treaties: TreatyNetwork):
        result = treaties.lookup("US", "SG", "interest")
        assert result["provision"]["rate"] == Decimal("12")

    def test_us_india_interest(self, treaties: TreatyNetwork):
        result = treaties.lookup("US", "IN", "interest")
        assert result["provision"]["rate"] == Decimal("15")


# ---------------------------------------------------------------------------
# WHT rates — royalties
# ---------------------------------------------------------------------------
class TestRoyaltyRates:
    def test_us_uk_royalties_exempt(self, treaties: TreatyNetwork):
        result = treaties.lookup("US", "GB", "royalties")
        assert result["provision"]["rate"] == Decimal("0")

    def test_us_sg_royalties(self, treaties: TreatyNetwork):
        result = treaties.lookup("US", "SG", "royalties")
        assert result["provision"]["rate"] == Decimal("5")

    def test_us_china_royalties(self, treaties: TreatyNetwork):
        result = treaties.lookup("US", "CN", "royalties")
        assert result["provision"]["rate"] == Decimal("10")


# ---------------------------------------------------------------------------
# PE definitions
# ---------------------------------------------------------------------------
class TestPEDefinitions:
    def test_us_uk_pe_article(self, treaties: TreatyNetwork):
        result = treaties.lookup("US", "GB", "permanent_establishment")
        assert result["provision"]["article"] == "Article 5"
        assert "12 months" in result["provision"]["definition"]

    def test_us_china_pe_threshold(self, treaties: TreatyNetwork):
        result = treaties.lookup("US", "CN", "permanent_establishment")
        assert "6 months" in result["provision"]["definition"]

    def test_us_india_pe_short_threshold(self, treaties: TreatyNetwork):
        result = treaties.lookup("US", "IN", "permanent_establishment")
        defn = result["provision"]["definition"]
        assert "120" in defn or "90" in defn


# ---------------------------------------------------------------------------
# Tiebreaker rules
# ---------------------------------------------------------------------------
class TestTiebreaker:
    def test_us_uk_tiebreaker_exists(self, treaties: TreatyNetwork):
        result = treaties.lookup("US", "GB", "tiebreaker")
        assert result["provision"]["article"] == "Article 4(3)-(4)"
        assert len(result["provision"]["rules"]) >= 2

    def test_us_canada_tiebreaker(self, treaties: TreatyNetwork):
        result = treaties.lookup("US", "CA", "tiebreaker")
        assert "OECD" in str(result["provision"]["rules"])


# ---------------------------------------------------------------------------
# Limitation on Benefits
# ---------------------------------------------------------------------------
class TestLOB:
    def test_us_uk_lob(self, treaties: TreatyNetwork):
        result = treaties.lookup("US", "GB", "limitation_on_benefits")
        assert result["provision"]["article"] == "Article 23"
        assert len(result["provision"]["provisions"]) >= 3

    def test_us_nl_lob(self, treaties: TreatyNetwork):
        result = treaties.lookup("US", "NL", "limitation_on_benefits")
        assert "Comprehensive LOB" in str(result["provision"]["provisions"])


# ---------------------------------------------------------------------------
# Statutory fallback rates
# ---------------------------------------------------------------------------
class TestStatutoryFallback:
    def test_no_treaty_returns_statutory(self, treaties: TreatyNetwork):
        rate = treaties.get_wht_rate("US", "ZW", "dividends")
        assert rate["treaty_rate"] is False
        assert Decimal(rate["rate"]) == Decimal("30")  # US statutory

    def test_gb_statutory_dividends_zero(self, treaties: TreatyNetwork):
        rate = treaties.get_wht_rate("GB", "ZW", "dividends")
        assert Decimal(rate["rate"]) == Decimal("0")


# ---------------------------------------------------------------------------
# List all treaties
# ---------------------------------------------------------------------------
class TestListTreaties:
    def test_list_returns_eleven(self, treaties: TreatyNetwork):
        all_treaties = treaties.list_treaties()
        assert len(all_treaties) == 11

    def test_list_has_required_fields(self, treaties: TreatyNetwork):
        for t in treaties.list_treaties():
            assert "countries" in t
            assert "name" in t
            assert "signed" in t
