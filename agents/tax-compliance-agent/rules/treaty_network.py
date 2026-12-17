"""Tax treaty network with bilateral treaty data for WHT rates, PE definitions, and tiebreaker rules."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


class TreatyNetwork:
    """
    Lookup engine for bilateral tax treaty provisions.

    Data covers 10+ bilateral treaties with realistic WHT rates on dividends,
    interest, and royalties, plus PE definitions and tiebreaker rules.

    References are to actual treaty articles where available.
    """

    def __init__(self) -> None:
        self._treaties = _build_treaty_database()

    def lookup(
        self,
        country_a: str,
        country_b: str,
        provision_type: str | None = None,
    ) -> dict[str, Any]:
        """
        Look up treaty provisions between two countries.

        Args:
            country_a: ISO 2-letter code for first country.
            country_b: ISO 2-letter code for second country.
            provision_type: Optional filter — dividends, interest, royalties,
                permanent_establishment, capital_gains, tiebreaker, limitation_on_benefits.
        """
        key = _treaty_key(country_a, country_b)
        treaty = self._treaties.get(key)

        if treaty is None:
            return {
                "country_a": country_a,
                "country_b": country_b,
                "treaty_exists": False,
                "note": (
                    f"No treaty data found between {country_a} and {country_b}. "
                    "Statutory WHT rates apply. Verify against the latest treaty network."
                ),
            }

        result: dict[str, Any] = {
            "country_a": country_a,
            "country_b": country_b,
            "treaty_exists": True,
            "treaty_name": treaty["name"],
            "treaty_reference": treaty["reference"],
            "signed": treaty["signed"],
            "in_force": treaty["in_force"],
        }

        if provision_type:
            provision = treaty["provisions"].get(provision_type)
            if provision:
                result["provision"] = provision
            else:
                result["provision"] = None
                result["note"] = f"No specific {provision_type} provision data available."
        else:
            result["provisions"] = treaty["provisions"]

        return result

    def get_wht_rate(
        self,
        source_country: str,
        recipient_country: str,
        income_type: str,
        ownership_pct: Decimal | None = None,
    ) -> dict[str, Any]:
        """
        Get the applicable WHT rate for a specific income type.

        Considers ownership thresholds for reduced dividend rates.
        """
        key = _treaty_key(source_country, recipient_country)
        treaty = self._treaties.get(key)

        if treaty is None:
            # Return statutory rates as fallback
            statutory = _STATUTORY_WHT.get(source_country, {}).get(income_type, Decimal("30"))
            return {
                "rate": str(statutory),
                "treaty_rate": False,
                "source": f"{source_country} statutory rate",
                "note": "No applicable treaty. Statutory rate applies.",
            }

        provision = treaty["provisions"].get(income_type)
        if provision is None:
            return {"rate": "N/A", "note": f"No {income_type} provision in treaty."}

        # For dividends, check ownership threshold
        if income_type == "dividends" and ownership_pct is not None:
            rates = provision.get("rates", [])
            for rate_tier in sorted(rates, key=lambda r: r.get("threshold_pct", 0), reverse=True):
                threshold = Decimal(str(rate_tier.get("threshold_pct", 0)))
                if ownership_pct >= threshold:
                    return {
                        "rate": str(rate_tier["rate"]),
                        "treaty_rate": True,
                        "condition": rate_tier.get("condition", ""),
                        "article": provision.get("article", ""),
                        "source": treaty["reference"],
                    }

        # Default rate
        rate = provision.get("rate", provision.get("rates", [{}])[0].get("rate", "N/A"))
        return {
            "rate": str(rate) if rate != "N/A" else rate,
            "treaty_rate": True,
            "article": provision.get("article", ""),
            "source": treaty["reference"],
        }

    def list_treaties(self) -> list[dict[str, str]]:
        """Return list of all available treaties."""
        return [
            {
                "countries": key,
                "name": t["name"],
                "signed": t["signed"],
                "in_force": t["in_force"],
            }
            for key, t in self._treaties.items()
        ]


# ---------------------------------------------------------------------------
# Statutory WHT rates (without treaty)
# ---------------------------------------------------------------------------
_STATUTORY_WHT: dict[str, dict[str, Decimal]] = {
    "US": {"dividends": Decimal("30"), "interest": Decimal("30"), "royalties": Decimal("30")},
    "GB": {"dividends": Decimal("0"), "interest": Decimal("20"), "royalties": Decimal("20")},
    "DE": {"dividends": Decimal("26.375"), "interest": Decimal("0"), "royalties": Decimal("15.825")},
    "SG": {"dividends": Decimal("0"), "interest": Decimal("15"), "royalties": Decimal("10")},
    "JP": {"dividends": Decimal("20.42"), "interest": Decimal("20.42"), "royalties": Decimal("20.42")},
    "CN": {"dividends": Decimal("10"), "interest": Decimal("10"), "royalties": Decimal("10")},
    "IN": {"dividends": Decimal("20"), "interest": Decimal("20"), "royalties": Decimal("10")},
    "AU": {"dividends": Decimal("30"), "interest": Decimal("10"), "royalties": Decimal("30")},
    "CA": {"dividends": Decimal("25"), "interest": Decimal("25"), "royalties": Decimal("25")},
    "FR": {"dividends": Decimal("25"), "interest": Decimal("0"), "royalties": Decimal("25")},
    "NL": {"dividends": Decimal("15"), "interest": Decimal("0"), "royalties": Decimal("0")},
    "CH": {"dividends": Decimal("35"), "interest": Decimal("35"), "royalties": Decimal("0")},
    "IE": {"dividends": Decimal("25"), "interest": Decimal("20"), "royalties": Decimal("20")},
}


def _treaty_key(a: str, b: str) -> str:
    """Canonical key: alphabetical pair."""
    pair = sorted([a.upper(), b.upper()])
    return f"{pair[0]}-{pair[1]}"


def _build_treaty_database() -> dict[str, dict[str, Any]]:
    """Build the treaty lookup database with realistic provisions."""
    treaties: dict[str, dict[str, Any]] = {}

    # ---- US-UK ----
    treaties["GB-US"] = {
        "name": "Convention between the United States and the United Kingdom for the Avoidance of Double Taxation",
        "reference": "US-UK Income Tax Treaty (2001, as amended by 2002 Protocol)",
        "signed": "2001-07-24",
        "in_force": "2003-03-31",
        "provisions": {
            "dividends": {
                "article": "Article 10",
                "rates": [
                    {"rate": Decimal("0"), "threshold_pct": 80, "condition": "Direct ownership >= 80%, subject to LOB"},
                    {"rate": Decimal("5"), "threshold_pct": 10, "condition": "Direct ownership >= 10%"},
                    {"rate": Decimal("15"), "threshold_pct": 0, "condition": "All other cases"},
                ],
                "notes": "Pension funds: 0% rate under Art. 10(3).",
            },
            "interest": {
                "article": "Article 11",
                "rate": Decimal("0"),
                "notes": "Interest is taxable only in the state of residence of the recipient.",
            },
            "royalties": {
                "article": "Article 12",
                "rate": Decimal("0"),
                "notes": "Royalties are taxable only in the state of residence of the beneficial owner.",
            },
            "permanent_establishment": {
                "article": "Article 5",
                "definition": (
                    "Fixed place of business through which the business is wholly or partly carried on. "
                    "Includes place of management, branch, office, factory, workshop. "
                    "Construction PE threshold: 12 months. "
                    "Services PE: not specifically addressed (use fixed place of business test)."
                ),
                "exclusions": [
                    "Storage, display, delivery of goods",
                    "Maintenance of stock for processing by another enterprise",
                    "Purchasing goods/collecting information",
                    "Preparatory or auxiliary activities",
                ],
            },
            "tiebreaker": {
                "article": "Article 4(3)-(4)",
                "rules": [
                    "Individuals: permanent home > centre of vital interests > habitual abode > nationality > mutual agreement",
                    "Companies: place of effective management; if indeterminate, mutual agreement (competent authority procedure)",
                ],
            },
            "limitation_on_benefits": {
                "article": "Article 23",
                "provisions": [
                    "Qualified person test (publicly traded, ownership/base erosion, active trade or business)",
                    "Derivative benefits test",
                    "Discretionary relief by competent authority",
                    "One of the most comprehensive LOB articles in the US treaty network",
                ],
            },
        },
    }

    # ---- US-Germany ----
    treaties["DE-US"] = {
        "name": "Convention between the United States and Germany for the Avoidance of Double Taxation",
        "reference": "US-Germany Income Tax Treaty (1989, as amended by 2006 Protocol)",
        "signed": "1989-08-29",
        "in_force": "1990-12-21",
        "provisions": {
            "dividends": {
                "article": "Article 10",
                "rates": [
                    {"rate": Decimal("5"), "threshold_pct": 10, "condition": "Direct ownership >= 10%"},
                    {"rate": Decimal("15"), "threshold_pct": 0, "condition": "All other cases"},
                ],
            },
            "interest": {
                "article": "Article 11",
                "rate": Decimal("0"),
                "notes": "Interest exempt from source-state taxation.",
            },
            "royalties": {
                "article": "Article 12",
                "rate": Decimal("0"),
                "notes": "Royalties taxable only in residence state.",
            },
            "permanent_establishment": {
                "article": "Article 5",
                "definition": "Fixed place of business. Construction PE: 12 months.",
            },
            "tiebreaker": {
                "article": "Article 4",
                "rules": [
                    "Individuals: permanent home > centre of vital interests > habitual abode > nationality > mutual agreement",
                    "Entities: place of effective management",
                ],
            },
        },
    }

    # ---- US-Canada ----
    treaties["CA-US"] = {
        "name": "Convention between the United States and Canada with Respect to Taxes on Income and on Capital",
        "reference": "US-Canada Income Tax Treaty (1980, 5th Protocol 2007)",
        "signed": "1980-09-26",
        "in_force": "1984-08-16",
        "provisions": {
            "dividends": {
                "article": "Article X",
                "rates": [
                    {"rate": Decimal("5"), "threshold_pct": 10, "condition": "Direct ownership >= 10%"},
                    {"rate": Decimal("15"), "threshold_pct": 0, "condition": "All other cases"},
                ],
            },
            "interest": {
                "article": "Article XI",
                "rate": Decimal("0"),
                "notes": "Exempt per 5th Protocol (2007). Previously 10%.",
            },
            "royalties": {
                "article": "Article XII",
                "rate": Decimal("0"),
                "notes": "Copyright royalties and software: 0%. Industrial royalties: 10% (pre-Protocol).",
            },
            "permanent_establishment": {
                "article": "Article V",
                "definition": "Fixed place of business. Construction PE: 12 months. Services PE: 183 days in any 12-month period.",
            },
            "capital_gains": {
                "article": "Article XIII",
                "rules": "Real property gains taxable in situs state. Shares deriving >50% value from real property: situs state.",
            },
            "tiebreaker": {
                "article": "Article IV",
                "rules": [
                    "Individuals: standard OECD tiebreaker (home > vital interests > habitual abode > nationality)",
                    "Entities: place of effective management; if indeterminate, not entitled to treaty benefits except per mutual agreement",
                ],
            },
        },
    }

    # ---- US-Japan ----
    treaties["JP-US"] = {
        "name": "Convention between the United States and Japan for the Avoidance of Double Taxation",
        "reference": "US-Japan Income Tax Treaty (2003, amended by 2013 Protocol)",
        "signed": "2003-11-06",
        "in_force": "2004-03-30",
        "provisions": {
            "dividends": {
                "article": "Article 10",
                "rates": [
                    {"rate": Decimal("0"), "threshold_pct": 50, "condition": "Direct ownership >= 50%, held for 12 months (per 2013 Protocol)"},
                    {"rate": Decimal("5"), "threshold_pct": 10, "condition": "Direct ownership >= 10%"},
                    {"rate": Decimal("10"), "threshold_pct": 0, "condition": "All other cases"},
                ],
            },
            "interest": {
                "article": "Article 11",
                "rate": Decimal("0"),
                "notes": "Interest exempt per 2013 Protocol (previously 10%).",
            },
            "royalties": {
                "article": "Article 12",
                "rate": Decimal("0"),
                "notes": "Royalties exempt per 2013 Protocol.",
            },
            "permanent_establishment": {
                "article": "Article 5",
                "definition": "Fixed place of business. Construction PE: 12 months. Services PE: 183 days in any 12-month period.",
            },
            "limitation_on_benefits": {
                "article": "Article 22",
                "provisions": [
                    "Qualified person test",
                    "Active trade or business test",
                    "Derivative benefits",
                    "Competent authority discretion",
                ],
            },
        },
    }

    # ---- US-Singapore ----
    treaties["SG-US"] = {
        "name": "Convention between the United States and Singapore for the Avoidance of Double Taxation",
        "reference": "US-Singapore Income Tax Treaty (1996)",
        "signed": "1996-11-14",
        "in_force": "1997-01-01",
        "provisions": {
            "dividends": {
                "article": "Article 10",
                "rates": [
                    {"rate": Decimal("5"), "threshold_pct": 10, "condition": "Direct ownership >= 10%"},
                    {"rate": Decimal("15"), "threshold_pct": 0, "condition": "All other cases"},
                ],
            },
            "interest": {
                "article": "Article 11",
                "rate": Decimal("12"),
                "notes": "Reduced from statutory rate. Government/central bank interest: 0%.",
            },
            "royalties": {
                "article": "Article 12",
                "rate": Decimal("5"),
                "notes": "5% on copyright royalties; other royalties per domestic law.",
            },
            "permanent_establishment": {
                "article": "Article 5",
                "definition": "Fixed place of business. Construction PE: 183 days. Services PE: 183 days in 12-month period.",
            },
        },
    }

    # ---- US-China ----
    treaties["CN-US"] = {
        "name": "Convention between the United States and China for the Avoidance of Double Taxation",
        "reference": "US-China Income Tax Treaty (1984)",
        "signed": "1984-04-30",
        "in_force": "1986-11-21",
        "provisions": {
            "dividends": {
                "article": "Article 9",
                "rates": [
                    {"rate": Decimal("10"), "threshold_pct": 0, "condition": "Flat rate"},
                ],
            },
            "interest": {
                "article": "Article 10",
                "rate": Decimal("10"),
                "notes": "Government/central bank interest: 0%.",
            },
            "royalties": {
                "article": "Article 11",
                "rate": Decimal("10"),
            },
            "permanent_establishment": {
                "article": "Article 5",
                "definition": "Fixed place of business. Construction PE: 6 months. Services PE: 6 months in 12-month period.",
            },
        },
    }

    # ---- US-India ----
    treaties["IN-US"] = {
        "name": "Convention between the United States and India for the Avoidance of Double Taxation",
        "reference": "US-India Income Tax Treaty (1989)",
        "signed": "1989-09-12",
        "in_force": "1990-12-18",
        "provisions": {
            "dividends": {
                "article": "Article 10",
                "rates": [
                    {"rate": Decimal("15"), "threshold_pct": 10, "condition": "Direct ownership >= 10%"},
                    {"rate": Decimal("25"), "threshold_pct": 0, "condition": "All other cases"},
                ],
            },
            "interest": {
                "article": "Article 11",
                "rate": Decimal("15"),
                "notes": "Government/bank interest: 10%.",
            },
            "royalties": {
                "article": "Article 12",
                "rate": Decimal("15"),
                "notes": "Covers fees for technical services as well.",
            },
            "permanent_establishment": {
                "article": "Article 5",
                "definition": "Fixed place of business. Construction PE: 120 days. Services PE: 90 days.",
            },
        },
    }

    # ---- UK-Germany ----
    treaties["DE-GB"] = {
        "name": "Convention between the United Kingdom and Germany for the Avoidance of Double Taxation",
        "reference": "UK-Germany Income Tax Treaty (2010)",
        "signed": "2010-03-30",
        "in_force": "2010-12-30",
        "provisions": {
            "dividends": {
                "article": "Article 10",
                "rates": [
                    {"rate": Decimal("5"), "threshold_pct": 10, "condition": "Direct ownership >= 10%"},
                    {"rate": Decimal("15"), "threshold_pct": 0, "condition": "All other cases"},
                ],
                "notes": "EU Parent-Subsidiary Directive may provide 0% (pre-Brexit). Post-Brexit: treaty rates apply.",
            },
            "interest": {
                "article": "Article 11",
                "rate": Decimal("0"),
                "notes": "Interest exempt from source-state taxation.",
            },
            "royalties": {
                "article": "Article 12",
                "rate": Decimal("0"),
                "notes": "Royalties exempt from source-state taxation.",
            },
            "permanent_establishment": {
                "article": "Article 5",
                "definition": "Fixed place of business. Construction PE: 12 months.",
            },
        },
    }

    # ---- Singapore-UK ----
    treaties["GB-SG"] = {
        "name": "Convention between the United Kingdom and Singapore for the Avoidance of Double Taxation",
        "reference": "UK-Singapore Income Tax Treaty (1997, amended 2012)",
        "signed": "1997-02-12",
        "in_force": "1997-12-19",
        "provisions": {
            "dividends": {
                "article": "Article 10",
                "rates": [
                    {"rate": Decimal("5"), "threshold_pct": 10, "condition": "Direct ownership >= 10%"},
                    {"rate": Decimal("15"), "threshold_pct": 0, "condition": "All other cases"},
                ],
                "notes": "UK does not impose WHT on dividends regardless of treaty.",
            },
            "interest": {
                "article": "Article 11",
                "rate": Decimal("5"),
                "notes": "Government/central bank: 0%.",
            },
            "royalties": {
                "article": "Article 12",
                "rate": Decimal("5"),
            },
        },
    }

    # ---- US-Netherlands ----
    treaties["NL-US"] = {
        "name": "Convention between the United States and the Netherlands for the Avoidance of Double Taxation",
        "reference": "US-Netherlands Income Tax Treaty (1992, amended 2004)",
        "signed": "1992-12-18",
        "in_force": "1994-01-01",
        "provisions": {
            "dividends": {
                "article": "Article 10",
                "rates": [
                    {"rate": Decimal("0"), "threshold_pct": 80, "condition": "Direct ownership >= 80% (subject to LOB)"},
                    {"rate": Decimal("5"), "threshold_pct": 10, "condition": "Direct ownership >= 10%"},
                    {"rate": Decimal("15"), "threshold_pct": 0, "condition": "All other cases"},
                ],
            },
            "interest": {
                "article": "Article 12",
                "rate": Decimal("0"),
            },
            "royalties": {
                "article": "Article 13",
                "rate": Decimal("0"),
            },
            "limitation_on_benefits": {
                "article": "Article 26",
                "provisions": [
                    "Comprehensive LOB article",
                    "Qualified person test",
                    "Active trade or business",
                    "Derivative benefits",
                    "Competent authority discretion",
                ],
            },
        },
    }

    # ---- US-Switzerland ----
    treaties["CH-US"] = {
        "name": "Convention between the United States and Switzerland for the Avoidance of Double Taxation",
        "reference": "US-Switzerland Income Tax Treaty (1996, Protocol 2009)",
        "signed": "1996-10-02",
        "in_force": "1998-02-19",
        "provisions": {
            "dividends": {
                "article": "Article 10",
                "rates": [
                    {"rate": Decimal("5"), "threshold_pct": 10, "condition": "Direct ownership >= 10%"},
                    {"rate": Decimal("15"), "threshold_pct": 0, "condition": "All other cases"},
                ],
            },
            "interest": {
                "article": "Article 11",
                "rate": Decimal("0"),
                "notes": "Interest exempt from source-state taxation.",
            },
            "royalties": {
                "article": "Article 12",
                "rate": Decimal("0"),
                "notes": "Royalties exempt from source-state taxation.",
            },
            "limitation_on_benefits": {
                "article": "Article 22",
                "provisions": [
                    "Qualified person test",
                    "Active trade or business",
                    "Derivative benefits (limited)",
                    "Competent authority discretion",
                ],
            },
        },
    }

    return treaties
