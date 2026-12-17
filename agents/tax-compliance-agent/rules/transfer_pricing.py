"""OECD Transfer Pricing methods and arm's length analysis engine."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class InterquartileRange:
    """Arm's length interquartile range for a profit level indicator."""

    q1: Decimal
    median: Decimal
    q3: Decimal
    minimum: Decimal
    maximum: Decimal

    def contains(self, value: Decimal) -> bool:
        return self.q1 <= value <= self.q3

    def in_full_range(self, value: Decimal) -> bool:
        return self.minimum <= value <= self.maximum


class TransferPricingEngine:
    """
    Implements OECD TP methods: CUP, Resale Price, Cost Plus, TNMM, Profit Split.

    References:
    - OECD Transfer Pricing Guidelines for Multinational Enterprises and Tax
      Administrations (2022)
    - IRC Sec. 482; Treas. Reg. Sec. 1.482-1 through 1.482-9
    - OECD BEPS Actions 8-10
    - OECD BEPS Action 13 (Master File / Local File / CbCR)
    """

    # Benchmark IQR data by transaction type and PLI.
    # In production these would come from a benchmarking database (e.g. BvD Orbis, S&P Capital IQ).
    _BENCHMARKS: dict[str, dict[str, InterquartileRange]] = {
        "tangible_goods": {
            "operating_margin": InterquartileRange(
                minimum=Decimal("1.0"), q1=Decimal("2.5"), median=Decimal("4.0"),
                q3=Decimal("6.5"), maximum=Decimal("12.0"),
            ),
            "net_cost_plus": InterquartileRange(
                minimum=Decimal("3.0"), q1=Decimal("5.0"), median=Decimal("8.0"),
                q3=Decimal("12.0"), maximum=Decimal("20.0"),
            ),
            "berry_ratio": InterquartileRange(
                minimum=Decimal("1.05"), q1=Decimal("1.10"), median=Decimal("1.15"),
                q3=Decimal("1.25"), maximum=Decimal("1.50"),
            ),
        },
        "services": {
            "operating_margin": InterquartileRange(
                minimum=Decimal("2.0"), q1=Decimal("5.0"), median=Decimal("8.0"),
                q3=Decimal("12.0"), maximum=Decimal("20.0"),
            ),
            "net_cost_plus": InterquartileRange(
                minimum=Decimal("5.0"), q1=Decimal("7.0"), median=Decimal("10.0"),
                q3=Decimal("15.0"), maximum=Decimal("25.0"),
            ),
            "berry_ratio": InterquartileRange(
                minimum=Decimal("1.05"), q1=Decimal("1.08"), median=Decimal("1.12"),
                q3=Decimal("1.20"), maximum=Decimal("1.40"),
            ),
        },
        "intangibles": {
            "operating_margin": InterquartileRange(
                minimum=Decimal("5.0"), q1=Decimal("10.0"), median=Decimal("18.0"),
                q3=Decimal("28.0"), maximum=Decimal("45.0"),
            ),
            "return_on_assets": InterquartileRange(
                minimum=Decimal("3.0"), q1=Decimal("6.0"), median=Decimal("10.0"),
                q3=Decimal("16.0"), maximum=Decimal("30.0"),
            ),
        },
        "financial": {
            "operating_margin": InterquartileRange(
                minimum=Decimal("0.5"), q1=Decimal("1.0"), median=Decimal("2.0"),
                q3=Decimal("3.5"), maximum=Decimal("6.0"),
            ),
        },
        "cost_sharing": {
            "operating_margin": InterquartileRange(
                minimum=Decimal("5.0"), q1=Decimal("10.0"), median=Decimal("15.0"),
                q3=Decimal("22.0"), maximum=Decimal("35.0"),
            ),
        },
    }

    _METHOD_DESCRIPTIONS: dict[str, dict[str, str]] = {
        "CUP": {
            "name": "Comparable Uncontrolled Price Method",
            "reference": "OECD TP Guidelines Ch. II, Para 2.14-2.20; Treas. Reg. 1.482-3(b)",
            "description": (
                "Compares the price charged in a controlled transaction with the price "
                "charged in a comparable uncontrolled transaction in comparable circumstances."
            ),
            "best_for": "Commodity transactions, quoted financial instruments, licensing of well-known intangibles",
        },
        "resale_price": {
            "name": "Resale Price Method",
            "reference": "OECD TP Guidelines Ch. II, Para 2.21-2.38; Treas. Reg. 1.482-3(c)",
            "description": (
                "Starts with the price at which a product purchased from a related enterprise "
                "is resold to an independent party. A resale price margin is subtracted."
            ),
            "best_for": "Distribution activities where the reseller does not add substantial value",
        },
        "cost_plus": {
            "name": "Cost Plus Method",
            "reference": "OECD TP Guidelines Ch. II, Para 2.39-2.55; Treas. Reg. 1.482-3(d)",
            "description": (
                "Starts with costs incurred by the supplier and adds an appropriate "
                "cost plus mark-up to arrive at an arm's length price."
            ),
            "best_for": "Manufacturing, contract manufacturing, services",
        },
        "TNMM": {
            "name": "Transactional Net Margin Method",
            "reference": "OECD TP Guidelines Ch. II, Para 2.58-2.107; Treas. Reg. 1.482-5 (CPM)",
            "description": (
                "Examines the net profit margin relative to an appropriate base (costs, "
                "sales, assets) that a taxpayer realizes from a controlled transaction. "
                "US equivalent: Comparable Profits Method (CPM)."
            ),
            "best_for": "Most common method; suitable when one party is the 'tested party' performing routine functions",
        },
        "profit_split": {
            "name": "Transactional Profit Split Method",
            "reference": "OECD TP Guidelines Ch. II, Para 2.108-2.145; Treas. Reg. 1.482-6",
            "description": (
                "Splits combined profits from a controlled transaction based on the "
                "relative contributions of each party. Contribution analysis or "
                "residual analysis."
            ),
            "best_for": "Highly integrated operations, unique intangibles on both sides, no reliable comparables",
        },
    }

    def analyze_transaction(
        self,
        transaction_type: str,
        related_party_country: str,
        tested_party_country: str,
        transaction_amount: Decimal,
        pli: str = "operating_margin",
        tested_pli_value: Decimal | None = None,
    ) -> dict[str, Any]:
        """
        Perform arm's length analysis on an intercompany transaction.

        Returns method selection, benchmark comparison, and compliance assessment.
        """
        # Select best method
        method = self._select_method(transaction_type)
        benchmark = self._get_benchmark(transaction_type, pli)

        result: dict[str, Any] = {
            "transaction_type": transaction_type,
            "related_party_country": related_party_country,
            "tested_party_country": tested_party_country,
            "transaction_amount": str(transaction_amount),
            "selected_method": method,
            "profit_level_indicator": pli,
            "benchmark_range": {
                "minimum": str(benchmark.minimum),
                "q1": str(benchmark.q1),
                "median": str(benchmark.median),
                "q3": str(benchmark.q3),
                "maximum": str(benchmark.maximum),
            },
            "documentation_requirements": self._get_documentation_requirements(
                transaction_amount, related_party_country, tested_party_country
            ),
        }

        if tested_pli_value is not None:
            in_iqr = benchmark.contains(tested_pli_value)
            in_full = benchmark.in_full_range(tested_pli_value)
            result["tested_party_result"] = {
                "pli_value": str(tested_pli_value),
                "within_interquartile_range": in_iqr,
                "within_full_range": in_full,
                "compliance_status": (
                    "arm_s_length" if in_iqr
                    else "acceptable_with_documentation" if in_full
                    else "adjustment_required"
                ),
                "recommended_adjustment": None if in_iqr else str(
                    self._compute_adjustment(tested_pli_value, benchmark, transaction_amount)
                ),
            }
            if not in_iqr:
                result["risk_level"] = "high" if not in_full else "medium"
                result["recommendation"] = (
                    f"Tested party PLI of {tested_pli_value}% is outside the interquartile "
                    f"range ({benchmark.q1}%-{benchmark.q3}%). "
                    f"{'An adjustment to the median may be required.' if not in_full else 'Document the position with robust comparability analysis.'}"
                )
            else:
                result["risk_level"] = "low"
                result["recommendation"] = "Result within arm's length range. Maintain documentation."
        else:
            result["recommendation"] = (
                "Provide the tested party's actual PLI value for a complete arm's length assessment."
            )

        return result

    def _select_method(self, transaction_type: str) -> dict[str, str]:
        """Select the most appropriate TP method based on best method rule."""
        priority_map = {
            "tangible_goods": ["CUP", "resale_price", "cost_plus", "TNMM", "profit_split"],
            "services": ["CUP", "cost_plus", "TNMM", "profit_split"],
            "intangibles": ["CUP", "profit_split", "TNMM"],
            "financial": ["CUP", "TNMM", "profit_split"],
            "cost_sharing": ["profit_split", "TNMM"],
        }
        methods = priority_map.get(transaction_type, ["TNMM", "profit_split"])
        primary = methods[0]
        return {
            "primary_method": primary,
            "alternatives": methods[1:],
            **self._METHOD_DESCRIPTIONS.get(primary, {}),
            "selection_rationale": (
                f"Under the best method rule (Treas. Reg. 1.482-1(c)), "
                f"{self._METHOD_DESCRIPTIONS.get(primary, {}).get('name', primary)} is most reliable "
                f"for {transaction_type} transactions based on available data and comparability."
            ),
        }

    def _get_benchmark(self, transaction_type: str, pli: str) -> InterquartileRange:
        """Retrieve or synthesize benchmark IQR for given transaction type and PLI."""
        type_benchmarks = self._BENCHMARKS.get(transaction_type, {})
        if pli in type_benchmarks:
            return type_benchmarks[pli]
        # Fallback to operating margin if available
        if "operating_margin" in type_benchmarks:
            return type_benchmarks["operating_margin"]
        # Generic fallback
        return InterquartileRange(
            minimum=Decimal("2.0"), q1=Decimal("5.0"), median=Decimal("8.0"),
            q3=Decimal("12.0"), maximum=Decimal("20.0"),
        )

    @staticmethod
    def _compute_adjustment(
        actual: Decimal, benchmark: InterquartileRange, amount: Decimal
    ) -> Decimal:
        """Compute adjustment to bring PLI to median."""
        diff = benchmark.median - actual
        adjustment = (diff / Decimal("100")) * amount
        return adjustment.quantize(Decimal("0.01"))

    @staticmethod
    def _get_documentation_requirements(
        amount: Decimal, country_a: str, country_b: str
    ) -> dict[str, Any]:
        """Return OECD BEPS Action 13 documentation requirements."""
        return {
            "master_file": {
                "required": True,
                "reference": "OECD BEPS Action 13; OECD TP Guidelines Ch. V, Annex I",
                "contents": [
                    "Organizational structure",
                    "Description of MNE business(es)",
                    "MNE intangibles",
                    "MNE intercompany financial activities",
                    "MNE financial and tax positions",
                ],
            },
            "local_file": {
                "required": True,
                "reference": "OECD BEPS Action 13; OECD TP Guidelines Ch. V, Annex II",
                "contents": [
                    "Local entity information",
                    "Controlled transactions detail",
                    "Financial information",
                    "Comparability analysis",
                    "Selection of TP method",
                ],
            },
            "country_by_country_report": {
                "required": amount >= Decimal("750000000"),
                "reference": "OECD BEPS Action 13; OECD TP Guidelines Ch. V, Annex III",
                "threshold": "Consolidated group revenue >= EUR 750M (or local currency equivalent)",
                "contents": [
                    "Revenue (related/unrelated)",
                    "Profit (loss) before income tax",
                    "Income tax paid (cash basis)",
                    "Income tax accrued",
                    "Stated capital",
                    "Accumulated earnings",
                    "Number of employees",
                    "Tangible assets",
                ],
                "filing_jurisdictions": [country_a, country_b],
            },
            "contemporaneous_documentation": {
                "note": (
                    "Documentation must be prepared contemporaneously with the filing of the "
                    "tax return. Penalties for non-compliance vary by jurisdiction."
                ),
            },
        }

    def get_method_info(self, method_name: str) -> dict[str, str] | None:
        """Return detailed information about a TP method."""
        return self._METHOD_DESCRIPTIONS.get(method_name)

    def list_methods(self) -> list[dict[str, str]]:
        """Return all available TP methods with descriptions."""
        return [
            {"code": k, **v}
            for k, v in self._METHOD_DESCRIPTIONS.items()
        ]
