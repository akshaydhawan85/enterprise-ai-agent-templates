"""Multi-jurisdiction tax rules engine with real reference data."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


class TaxRulesEngine:
    """
    Reference data and computation engine for multi-jurisdiction tax compliance.

    Rates and thresholds are based on publicly available tax law as of 2025.
    Always verify against current statutes before filing.
    """

    def __init__(self) -> None:
        self._jurisdictions = _build_jurisdictions()
        self._rules_index = _build_rules_index()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def get_jurisdiction_info(
        self, code: str, tax_type: str | None = None
    ) -> dict[str, Any]:
        """Return rates, requirements, and provisions for a jurisdiction."""
        jur = self._jurisdictions.get(code)
        if jur is None:
            return {"error": f"Unknown jurisdiction: {code}"}
        if tax_type:
            filtered = {k: v for k, v in jur.items() if k in ("code", "name", "country_code") or k == tax_type}
            return filtered if tax_type in jur else {**{k: v for k, v in jur.items() if k in ("code", "name", "country_code")}, "note": f"No {tax_type} data for {code}"}
        return jur

    def search_rules(
        self,
        jurisdiction_code: str,
        topic: str,
        authority_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """Search for rules matching jurisdiction, topic keywords, and authority type."""
        results = []
        topic_lower = topic.lower()
        for rule in self._rules_index:
            if rule["jurisdiction"] != jurisdiction_code and rule["jurisdiction"] != "INTL":
                continue
            if authority_type and rule["authority_type"] != authority_type:
                continue
            # keyword match on topic, title, or description
            searchable = f"{rule['topic']} {rule['title']} {rule.get('description', '')}".lower()
            if any(word in searchable for word in topic_lower.split()):
                results.append(rule)
        return results

    def calculate_tax(
        self,
        jurisdiction_code: str,
        tax_type: str,
        taxable_income: Decimal,
        deductions: dict[str, Decimal] | None = None,
        credits: dict[str, Decimal] | None = None,
    ) -> dict[str, Any]:
        """Compute tax liability with full workpaper-style breakdown."""
        jur = self._jurisdictions.get(jurisdiction_code)
        if jur is None:
            return {"error": f"Unknown jurisdiction: {jurisdiction_code}"}

        deductions = deductions or {}
        credits = credits or {}
        total_deductions = sum(deductions.values(), Decimal("0"))
        adjusted_income = taxable_income - total_deductions

        # Determine rate
        rate_info = self._get_rate(jurisdiction_code, tax_type, adjusted_income)
        tax_before_credits = adjusted_income * rate_info["effective_rate"] / Decimal("100")
        total_credits = sum(credits.values(), Decimal("0"))
        tax_after_credits = max(tax_before_credits - total_credits, Decimal("0"))

        return {
            "jurisdiction": jurisdiction_code,
            "tax_type": tax_type,
            "taxable_income": str(taxable_income),
            "deductions": {k: str(v) for k, v in deductions.items()},
            "adjusted_taxable_income": str(adjusted_income),
            "rate_details": {
                "statutory_rate": str(rate_info["statutory_rate"]),
                "effective_rate": str(rate_info["effective_rate"]),
                "rate_components": rate_info.get("components", []),
            },
            "tax_before_credits": str(tax_before_credits.quantize(Decimal("0.01"))),
            "credits_applied": {k: str(v) for k, v in credits.items()},
            "total_credits": str(total_credits),
            "net_tax_liability": str(tax_after_credits.quantize(Decimal("0.01"))),
            "authority": rate_info.get("authority", ""),
            "notes": rate_info.get("notes", []),
        }

    # ------------------------------------------------------------------
    # Internal rate lookup
    # ------------------------------------------------------------------
    def _get_rate(
        self, code: str, tax_type: str, income: Decimal
    ) -> dict[str, Any]:
        rates = _RATE_TABLE.get(code, {}).get(tax_type)
        if rates is None:
            return {
                "statutory_rate": Decimal("0"),
                "effective_rate": Decimal("0"),
                "authority": "N/A",
                "notes": [f"No rate data for {code}/{tax_type}"],
            }
        # Support tiered or flat rates
        if "tiers" in rates:
            return self._compute_tiered(rates, income)
        return {
            "statutory_rate": rates["rate"],
            "effective_rate": rates.get("effective_rate", rates["rate"]),
            "components": rates.get("components", []),
            "authority": rates.get("authority", ""),
            "notes": rates.get("notes", []),
        }

    @staticmethod
    def _compute_tiered(
        rates: dict[str, Any], income: Decimal
    ) -> dict[str, Any]:
        total_tax = Decimal("0")
        remaining = income
        for tier in rates["tiers"]:
            bracket_max = Decimal(str(tier["up_to"])) if tier["up_to"] is not None else income
            bracket_amount = min(remaining, bracket_max)
            total_tax += bracket_amount * Decimal(str(tier["rate"])) / Decimal("100")
            remaining -= bracket_amount
            if remaining <= Decimal("0"):
                break
        effective = (total_tax / income * Decimal("100")).quantize(Decimal("0.01")) if income else Decimal("0")
        return {
            "statutory_rate": Decimal(str(rates["tiers"][-1]["rate"])),
            "effective_rate": effective,
            "components": [{"bracket": t["label"], "rate": str(t["rate"])} for t in rates["tiers"]],
            "authority": rates.get("authority", ""),
            "notes": rates.get("notes", []),
        }


# ======================================================================
# Reference data
# ======================================================================

_RATE_TABLE: dict[str, dict[str, Any]] = {
    # ---------- US Federal ----------
    "US-FED": {
        "corporate_income": {
            "rate": Decimal("21"),
            "effective_rate": Decimal("21"),
            "authority": "IRC Sec. 11(b) — Tax Cuts and Jobs Act of 2017",
            "notes": [
                "Flat 21% rate effective for tax years beginning after Dec 31, 2017",
                "GILTI inclusion under IRC Sec. 951A with 50% deduction under Sec. 250(a)(1)(B)",
                "FDII deduction of 37.5% under Sec. 250(a)(1)(A)",
                "BEAT applies if base erosion percentage >= 3% (2% for banks/dealers) per Sec. 59A",
            ],
            "components": [
                {"name": "Corporate tax rate", "rate": "21%", "authority": "IRC Sec. 11(b)"},
            ],
        },
        "withholding": {
            "rate": Decimal("30"),
            "effective_rate": Decimal("30"),
            "authority": "IRC Sec. 1441, 1442",
            "notes": [
                "30% statutory WHT on FDAP income to non-resident aliens / foreign corporations",
                "Reduced rates available under applicable tax treaties",
                "Portfolio interest exemption under Sec. 871(h) / 881(c)",
            ],
        },
    },
    # ---------- US States ----------
    "US-CA": {
        "corporate_income": {
            "rate": Decimal("8.84"),
            "effective_rate": Decimal("8.84"),
            "authority": "Cal. Rev. & Tax. Code Sec. 23151(a)",
            "notes": [
                "Minimum franchise tax of $800 for most corporations (Sec. 23153)",
                "S corps pay 1.5% on net income (minimum $800)",
                "Market-based sourcing for apportionment (Sec. 25136)",
            ],
        },
    },
    "US-NY": {
        "corporate_income": {
            "rate": Decimal("7.25"),
            "effective_rate": Decimal("7.25"),
            "authority": "NY Tax Law Art. 9-A, Sec. 210(1)(a)",
            "notes": [
                "Business capital tax of 0.04% (max $5M) being phased out",
                "Fixed dollar minimum tax based on NY receipts ($25 to $200,000)",
                "MTA surcharge of 30% applies to taxpayers in MCTD",
                "Rate of 7.25% applies to entire net income for tax years beginning on/after 1/1/2024",
            ],
        },
    },
    "US-TX": {
        "corporate_income": {
            "rate": Decimal("0.75"),
            "effective_rate": Decimal("0.75"),
            "authority": "Tex. Tax Code Ch. 171 — Franchise (Margin) Tax",
            "notes": [
                "Margin tax: 0.75% for most entities, 0.375% for retail/wholesale",
                "No tax if total revenue <= $2.47M (2024 threshold)",
                "Taxable margin = lesser of 70% total revenue, total revenue minus COGS, total revenue minus compensation, or total revenue * 30%",
                "Not an income tax — based on margin/gross receipts",
            ],
        },
    },
    "US-DE": {
        "corporate_income": {
            "rate": Decimal("8.7"),
            "effective_rate": Decimal("8.7"),
            "authority": "30 Del. C. Sec. 1902(b)",
            "notes": [
                "Flat 8.7% on federal taxable income allocated/apportioned to Delaware",
                "Gross receipts tax also applies (varies by business type)",
                "No tax on out-of-state income for holding companies (Sec. 1902(b)(8))",
            ],
        },
    },
    "US-IL": {
        "corporate_income": {
            "rate": Decimal("9.50"),
            "effective_rate": Decimal("9.50"),
            "authority": "35 ILCS 5/201(b)(13); 35 ILCS 5/201(d)",
            "notes": [
                "Corporate income tax: 7.0% (35 ILCS 5/201(b)(13))",
                "Personal property replacement tax (PPRT): 2.5% (35 ILCS 5/201(d))",
                "Combined effective rate: 9.5%",
                "Single-sales-factor apportionment for most industries",
            ],
            "components": [
                {"name": "Corporate income tax", "rate": "7.0%", "authority": "35 ILCS 5/201(b)(13)"},
                {"name": "PPRT", "rate": "2.5%", "authority": "35 ILCS 5/201(d)"},
            ],
        },
    },
    # ---------- United Kingdom ----------
    "UK": {
        "corporate_income": {
            "rate": Decimal("25"),
            "effective_rate": Decimal("25"),
            "authority": "Corporation Tax Act 2010 (CTA 2010), Sec. 3; Finance Act 2021 Sec. 6",
            "notes": [
                "Main rate 25% for companies with profits > GBP 250,000 (from April 2023)",
                "Small profits rate 19% for profits <= GBP 50,000",
                "Marginal relief between GBP 50,000 and GBP 250,000",
                "Diverted Profits Tax (DPT) at 25% under Finance Act 2015 Part 3",
                "R&D tax relief: enhanced deduction of 86% (merged scheme from April 2024) or R&D intensive SME rate of 27%",
                "Annual Investment Allowance (AIA) of GBP 1M for qualifying capital expenditure",
            ],
            "components": [
                {"name": "Main CT rate", "rate": "25%", "authority": "CTA 2010 s.3"},
                {"name": "Small profits rate", "rate": "19%", "authority": "CTA 2010 s.3; FA 2021 s.6"},
            ],
        },
    },
    # ---------- Germany ----------
    "DE": {
        "corporate_income": {
            "rate": Decimal("29.83"),
            "effective_rate": Decimal("29.83"),
            "authority": "KStG Sec. 23(1); GewStG Sec. 11(2); SolZG Sec. 4",
            "notes": [
                "Corporate tax (Korperschaftsteuer): 15% per KStG Sec. 23(1)",
                "Solidarity surcharge (Solidaritatszuschlag): 5.5% of corporate tax = 0.825%",
                "Trade tax (Gewerbesteuer): varies by municipality; average ~14% (base rate 3.5% x average multiplier ~400%)",
                "Combined effective rate approx. 29.83% for typical municipality",
                "Trade tax is deductible for corporate tax purposes via add-back mechanism",
                "Participation exemption: 95% of dividends from qualifying subsidiaries exempt (KStG Sec. 8b)",
            ],
            "components": [
                {"name": "Corporate tax", "rate": "15.0%", "authority": "KStG Sec. 23(1)"},
                {"name": "Solidarity surcharge", "rate": "0.825%", "authority": "SolZG Sec. 4"},
                {"name": "Trade tax (avg)", "rate": "14.0%", "authority": "GewStG Sec. 11(2)"},
            ],
        },
    },
    # ---------- Singapore ----------
    "SG": {
        "corporate_income": {
            "rate": Decimal("17"),
            "effective_rate": Decimal("17"),
            "authority": "Income Tax Act 1947 (ITA), Sec. 43(1)(a)",
            "notes": [
                "Headline rate: 17%",
                "Partial tax exemption: 75% exemption on first SGD 10,000, 50% on next SGD 190,000",
                "New startup exemption (first 3 years): 75% on first SGD 100,000, 50% on next SGD 100,000",
                "No capital gains tax",
                "Territorial basis — foreign-sourced income taxed only when remitted (with exemptions)",
                "Tax incentives: Pioneer Certificate (0-5%), Development and Expansion Incentive (DEI)",
                "Global Trader Programme: 5% or 10% concessionary rate",
            ],
        },
    },
}


def _build_jurisdictions() -> dict[str, dict[str, Any]]:
    """Build full jurisdiction info dictionary."""
    jurisdictions: dict[str, dict[str, Any]] = {
        "US-FED": {
            "code": "US-FED",
            "name": "United States — Federal",
            "country_code": "US",
            "tax_types": {
                "corporate_income": {"rate": "21%", "form": "Form 1120"},
                "withholding": {"rate": "30%", "form": "Form 1042-S"},
                "transfer_pricing": {"documentation": "Required per Sec. 6662(e)", "form": "Form 5471/5472"},
            },
            "filing_requirements": {
                "corporate_return": {
                    "form": "Form 1120",
                    "due_date": "April 15 (calendar year)",
                    "extension": "6 months (to October 15)",
                    "estimated_payments": "Quarterly (April 15, June 15, September 15, December 15)",
                    "penalties": "Failure to file: 5%/month (max 25%); Failure to pay: 0.5%/month (max 25%)",
                },
                "international_forms": [
                    "Form 5471 — CFC reporting",
                    "Form 5472 — Foreign-owned US corp",
                    "Form 8865 — Foreign partnerships",
                    "Form 8858 — Foreign disregarded entities",
                    "Form 926 — Outbound transfers",
                ],
            },
        },
        "US-CA": {
            "code": "US-CA",
            "name": "California",
            "country_code": "US",
            "parent_code": "US-FED",
            "tax_types": {"corporate_income": {"rate": "8.84%", "form": "Form 100"}},
            "filing_requirements": {
                "corporate_return": {
                    "form": "Form 100",
                    "due_date": "April 15 (calendar year)",
                    "extension": "7 months (to November 15)",
                },
            },
        },
        "US-NY": {
            "code": "US-NY",
            "name": "New York",
            "country_code": "US",
            "parent_code": "US-FED",
            "tax_types": {"corporate_income": {"rate": "7.25%", "form": "CT-3/CT-4"}},
            "filing_requirements": {
                "corporate_return": {
                    "form": "CT-3 or CT-4",
                    "due_date": "March 15 (calendar year)",
                    "extension": "6 months",
                },
            },
        },
        "US-TX": {
            "code": "US-TX",
            "name": "Texas",
            "country_code": "US",
            "parent_code": "US-FED",
            "tax_types": {"corporate_income": {"rate": "0.75% margin tax", "form": "TX Franchise Tax Report"}},
            "filing_requirements": {
                "franchise_tax": {
                    "form": "Texas Franchise Tax Report (Form 05-158-A/05-169)",
                    "due_date": "May 15",
                    "extension": "To November 15 (automatic with payment)",
                    "no_tax_due_threshold": "$2,470,000 total revenue",
                },
            },
        },
        "US-DE": {
            "code": "US-DE",
            "name": "Delaware",
            "country_code": "US",
            "parent_code": "US-FED",
            "tax_types": {"corporate_income": {"rate": "8.7%", "form": "Form 1100"}},
            "filing_requirements": {
                "corporate_return": {
                    "form": "Form 1100",
                    "due_date": "April 15 (calendar year)",
                    "extension": "6 months",
                    "annual_report": "Due March 1 (separate from tax return)",
                },
            },
        },
        "US-IL": {
            "code": "US-IL",
            "name": "Illinois",
            "country_code": "US",
            "parent_code": "US-FED",
            "tax_types": {"corporate_income": {"rate": "9.5% combined", "form": "IL-1120"}},
            "filing_requirements": {
                "corporate_return": {
                    "form": "IL-1120",
                    "due_date": "April 15 (calendar year)",
                    "extension": "7 months",
                },
            },
        },
        "UK": {
            "code": "UK",
            "name": "United Kingdom",
            "country_code": "GB",
            "tax_types": {
                "corporate_income": {"rate": "25%", "form": "CT600"},
                "vat_gst": {"rate": "20%", "form": "VAT Return"},
            },
            "filing_requirements": {
                "corporate_return": {
                    "form": "CT600",
                    "due_date": "12 months after accounting period end",
                    "payment_due": "9 months and 1 day after accounting period end",
                    "quarterly_instalment_payments": "Required if profits > GBP 1.5M",
                },
                "transfer_pricing": {
                    "documentation": "Required; arm's length standard per TIOPA 2010 Part 4",
                    "country_by_country": "CbC report if group revenue >= EUR 750M",
                },
            },
        },
        "DE": {
            "code": "DE",
            "name": "Germany",
            "country_code": "DE",
            "tax_types": {
                "corporate_income": {"rate": "~29.83% combined", "form": "Korperschaftsteuererklarung"},
                "vat_gst": {"rate": "19%", "form": "USt-Voranmeldung"},
            },
            "filing_requirements": {
                "corporate_return": {
                    "form": "Korperschaftsteuererklarung (KSt 1)",
                    "due_date": "July 31 of following year (with tax advisor: February 28 of second following year)",
                    "advance_payments": "Quarterly (March 10, June 10, September 10, December 10)",
                },
                "trade_tax": {
                    "form": "Gewerbesteuererklarung",
                    "due_date": "Same as corporate return",
                },
                "transfer_pricing": {
                    "documentation": "Required per AStG Sec. 90(3) AO",
                    "master_file_local_file": "Required if transactions > EUR 5M (goods) or EUR 500K (services)",
                },
            },
        },
        "SG": {
            "code": "SG",
            "name": "Singapore",
            "country_code": "SG",
            "tax_types": {
                "corporate_income": {"rate": "17%", "form": "Form C / C-S"},
                "vat_gst": {"rate": "9% GST", "form": "GST Return (GST F5)"},
            },
            "filing_requirements": {
                "corporate_return": {
                    "form": "Form C or Form C-S (simplified for qualifying small companies)",
                    "due_date": "November 30 (paper) / December 15 (e-filing) for Dec year-end",
                    "estimated_chargeable_income": "Due within 3 months of financial year end (ECI)",
                },
                "transfer_pricing": {
                    "documentation": "Required per Section 34F ITA; contemporaneous documentation",
                    "cbcr": "Required if group revenue >= SGD 1.125B",
                },
            },
        },
    }
    return jurisdictions


def _build_rules_index() -> list[dict[str, Any]]:
    """Build a searchable index of tax rules and authorities."""
    return [
        # US Federal — GILTI
        {
            "jurisdiction": "US-FED",
            "topic": "gilti global intangible low-taxed income cfc",
            "authority_type": "statute",
            "citation_ref": "IRC Sec. 951A",
            "title": "Global Intangible Low-Taxed Income (GILTI)",
            "description": (
                "US shareholders of CFCs must include GILTI in income. "
                "GILTI = net CFC tested income - net deemed tangible income return (DTIR). "
                "DTIR = 10% of qualified business asset investment (QBAI) - interest expense. "
                "50% deduction available under Sec. 250(a)(1)(B)(i) (reduced to 37.5% after 2025)."
            ),
        },
        # US Federal — FDII
        {
            "jurisdiction": "US-FED",
            "topic": "fdii foreign-derived intangible income export",
            "authority_type": "statute",
            "citation_ref": "IRC Sec. 250(a)(1)(A)",
            "title": "Foreign-Derived Intangible Income (FDII) Deduction",
            "description": (
                "37.5% deduction for FDII, resulting in effective 13.125% rate. "
                "Applies to income derived from serving foreign markets via property/services. "
                "Reduced to 21.875% deduction after 2025 (effective rate 16.41%)."
            ),
        },
        # US Federal — BEAT
        {
            "jurisdiction": "US-FED",
            "topic": "beat base erosion anti-abuse tax",
            "authority_type": "statute",
            "citation_ref": "IRC Sec. 59A",
            "title": "Base Erosion and Anti-Abuse Tax (BEAT)",
            "description": (
                "Minimum tax on corporations with average annual gross receipts >= $500M "
                "and base erosion percentage >= 3% (2% for banks/securities dealers). "
                "BEAT rate: 10% (12.5% after 2025). Base erosion payments include "
                "deductible amounts paid to foreign related parties."
            ),
        },
        # US Federal — Sec 482 Transfer Pricing
        {
            "jurisdiction": "US-FED",
            "topic": "transfer pricing intercompany arm's length section 482",
            "authority_type": "statute",
            "citation_ref": "IRC Sec. 482",
            "title": "Allocation of Income Among Related Taxpayers",
            "description": (
                "Secretary may allocate income among commonly controlled taxpayers to "
                "prevent tax evasion or clearly reflect income. Arm's length standard. "
                "Methods: CUP, resale price, cost plus, CPM, profit split per Treas. Reg. 1.482."
            ),
        },
        {
            "jurisdiction": "US-FED",
            "topic": "transfer pricing intercompany arm's length regulations",
            "authority_type": "regulation",
            "citation_ref": "Treas. Reg. Sec. 1.482-1 through 1.482-9",
            "title": "Transfer Pricing Regulations",
            "description": (
                "Detailed rules for applying arm's length standard: best method rule (1.482-1(c)), "
                "comparability analysis (1.482-1(d)), specified methods for tangibles (1.482-3), "
                "intangibles (1.482-4), services (1.482-9), cost sharing (1.482-7)."
            ),
        },
        # US Federal — Subpart F
        {
            "jurisdiction": "US-FED",
            "topic": "subpart f cfc foreign base company income",
            "authority_type": "statute",
            "citation_ref": "IRC Sec. 951-964 (Subpart F)",
            "title": "Controlled Foreign Corporations — Subpart F Income",
            "description": (
                "US shareholders (>= 10%) of CFCs must include Subpart F income currently. "
                "Categories: foreign base company sales income (Sec. 954(d)), "
                "foreign base company services income (Sec. 954(e)), "
                "foreign personal holding company income (Sec. 954(c)), "
                "insurance income (Sec. 953). De minimis: lesser of 5% gross income or $1M."
            ),
        },
        # UK — R&D Relief
        {
            "jurisdiction": "UK",
            "topic": "r&d research development tax relief credit",
            "authority_type": "statute",
            "citation_ref": "CTA 2009 Part 13 (as amended by FA 2023)",
            "title": "UK R&D Tax Relief — Merged Scheme",
            "description": (
                "From April 2024, merged R&D scheme provides enhanced deduction of 86% "
                "(total deduction 186% of qualifying expenditure). Above-the-line tax credit "
                "for loss-making companies at 10% (16.2% for R&D intensive). "
                "Qualifying expenditure: staff costs, consumables, software, subcontracted R&D. "
                "Must seek advance in science or technology, not routine work."
            ),
        },
        # UK — Diverted Profits Tax
        {
            "jurisdiction": "UK",
            "topic": "diverted profits tax dpt anti-avoidance",
            "authority_type": "statute",
            "citation_ref": "Finance Act 2015 Part 3, Sec. 77-116",
            "title": "Diverted Profits Tax",
            "description": (
                "25% tax on diverted profits. Two conditions: (1) avoidance of UK PE "
                "through arrangements lacking economic substance, (2) entities with UK PE "
                "using arrangements with insufficient economic substance to exploit "
                "tax mismatches. HMRC issues preliminary notice; 12-month review period."
            ),
        },
        # Germany — Participation exemption
        {
            "jurisdiction": "DE",
            "topic": "participation exemption dividends schachtelprivileg",
            "authority_type": "statute",
            "citation_ref": "KStG Sec. 8b",
            "title": "Participation Exemption for Dividends and Capital Gains",
            "description": (
                "95% of dividends received from qualifying subsidiaries are exempt "
                "(5% deemed non-deductible business expense). Applies to domestic and "
                "foreign participations of >= 10% (for treaty WHT reduction purposes). "
                "Capital gains from disposal of shares 95% exempt under same provision."
            ),
        },
        # Germany — CFC rules
        {
            "jurisdiction": "DE",
            "topic": "cfc controlled foreign corporation hinzurechnungsbesteuerung",
            "authority_type": "statute",
            "citation_ref": "AStG Sec. 7-14 (Aussensteuergesetz)",
            "title": "German CFC Rules (Hinzurechnungsbesteuerung)",
            "description": (
                "German-resident shareholders owning > 50% of a foreign entity must include "
                "passive income if the entity's effective tax rate < 25%. Passive income "
                "categories defined in AStG Sec. 8. Exemptions for EU/EEA entities with "
                "genuine economic activity (substance test)."
            ),
        },
        # Singapore — Startup exemption
        {
            "jurisdiction": "SG",
            "topic": "startup exemption new company tax",
            "authority_type": "statute",
            "citation_ref": "ITA Sec. 43E / IRAS e-Tax Guide",
            "title": "Tax Exemption Scheme for New Start-Up Companies",
            "description": (
                "First 3 consecutive YAs: 75% exemption on first SGD 100,000 of normal "
                "chargeable income, 50% on next SGD 100,000. Conditions: incorporated in "
                "Singapore, tax resident, total share capital held by no more than 20 "
                "shareholders (all individuals or at least one individual holding >= 10%)."
            ),
        },
        # Singapore — Territorial basis
        {
            "jurisdiction": "SG",
            "topic": "territorial taxation foreign source income remittance",
            "authority_type": "guidance",
            "citation_ref": "ITA Sec. 10(25); IRAS Circular 'Tax Exemption of Foreign-Sourced Income'",
            "title": "Territorial Basis of Taxation",
            "description": (
                "Singapore taxes on territorial basis. Foreign-sourced income (dividends, "
                "branch profits, service income) exempt when remitted if: (1) income taxed "
                "in foreign jurisdiction, (2) headline rate >= 15%, (3) IRAS satisfied that "
                "exemption is beneficial. No capital gains tax in Singapore."
            ),
        },
        # OECD BEPS
        {
            "jurisdiction": "INTL",
            "topic": "beps base erosion profit shifting oecd transfer pricing",
            "authority_type": "guidance",
            "citation_ref": "OECD BEPS Actions 1-15 (2015); Pillar Two Model Rules (2021)",
            "title": "OECD BEPS Framework",
            "description": (
                "Key actions: Action 1 (Digital Economy), Action 4 (Interest Deductions), "
                "Action 5 (Harmful Tax Practices), Action 6 (Treaty Abuse — PPT/LOB), "
                "Action 7 (PE Avoidance), Actions 8-10 (TP — Intangibles, Risk, Capital), "
                "Action 13 (CbCR). Pillar Two: 15% global minimum tax (GloBE Rules) for "
                "MNEs with consolidated revenue >= EUR 750M."
            ),
        },
        # Altera case
        {
            "jurisdiction": "US-FED",
            "topic": "cost sharing stock-based compensation altera",
            "authority_type": "case_law",
            "citation_ref": "Altera Corp. v. Commissioner, 926 F.3d 1061 (9th Cir. 2019)",
            "title": "Altera — Stock-Based Compensation in Cost Sharing Arrangements",
            "description": (
                "Ninth Circuit upheld Treas. Reg. 1.482-7(d)(2) requiring inclusion of "
                "stock-based compensation costs in cost sharing arrangements. Reversed "
                "Tax Court decision that had invalidated the regulation. Supreme Court "
                "denied certiorari. Significant for tech companies with CSAs."
            ),
        },
    ]
