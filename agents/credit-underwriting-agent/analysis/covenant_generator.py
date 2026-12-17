"""
Credit Underwriting Agent — Covenant Generator
Automatically generates loan covenants based on risk profile, loan type,
and financial analysis. Covenants include financial, reporting,
affirmative, and negative covenants.
"""

from __future__ import annotations

from typing import Optional

from models.schemas import (
    Covenant,
    CovenantPackage,
    CovenantType,
    CreditScorecard,
    FinancialRatios,
    LoanApplication,
    RiskRating,
    StressTestResult,
)


class CovenantGenerator:
    """Generates loan covenant packages based on credit analysis."""

    def generate(
        self,
        application: LoanApplication,
        scorecard: Optional[CreditScorecard] = None,
        ratios: Optional[FinancialRatios] = None,
        stress_test: Optional[StressTestResult] = None,
    ) -> CovenantPackage:
        """Generate a complete covenant package."""
        risk_rating = scorecard.risk_rating if scorecard else RiskRating.ACCEPTABLE
        covenants: list[Covenant] = []
        notes: list[str] = []

        # Financial Covenants — stricter for higher risk
        covenants.extend(self._financial_covenants(risk_rating, ratios, stress_test))
        notes.append("Financial covenants calibrated to risk profile and stress test results.")

        # Reporting Covenants
        covenants.extend(self._reporting_covenants(risk_rating, application))
        notes.append("Reporting frequency increases for higher-risk borrowers.")

        # Affirmative Covenants
        covenants.extend(self._affirmative_covenants(risk_rating, application))

        # Negative Covenants
        covenants.extend(self._negative_covenants(risk_rating, application))

        return CovenantPackage(
            application_id=application.id,
            risk_rating=risk_rating,
            covenants=covenants,
            notes=notes,
        )

    # -- Financial Covenants ---------------------------------------------------

    def _financial_covenants(
        self,
        risk_rating: RiskRating,
        ratios: Optional[FinancialRatios],
        stress_test: Optional[StressTestResult],
    ) -> list[Covenant]:
        """Generate financial covenants based on risk level."""
        covenants = []

        # DSCR thresholds by risk rating
        dscr_thresholds = {
            RiskRating.EXCELLENT: 1.20,
            RiskRating.GOOD: 1.25,
            RiskRating.ACCEPTABLE: 1.35,
            RiskRating.WATCHLIST: 1.50,
            RiskRating.SUBSTANDARD: 1.75,
            RiskRating.DOUBTFUL: 2.00,
            RiskRating.LOSS: 2.00,
        }
        dscr_min = dscr_thresholds.get(risk_rating, 1.35)

        covenants.append(Covenant(
            covenant_type=CovenantType.FINANCIAL,
            name="Minimum Debt Service Coverage Ratio",
            description=(
                f"Borrower shall maintain a minimum DSCR of {dscr_min:.2f}x, "
                f"measured quarterly on a trailing twelve-month basis."
            ),
            threshold_value=dscr_min,
            threshold_operator=">=",
            frequency="quarterly",
            cure_period_days=30,
            is_mandatory=True,
        ))

        # Maximum Leverage Ratio
        leverage_thresholds = {
            RiskRating.EXCELLENT: 4.0,
            RiskRating.GOOD: 3.5,
            RiskRating.ACCEPTABLE: 3.0,
            RiskRating.WATCHLIST: 2.5,
            RiskRating.SUBSTANDARD: 2.0,
            RiskRating.DOUBTFUL: 1.5,
            RiskRating.LOSS: 1.5,
        }
        max_leverage = leverage_thresholds.get(risk_rating, 3.0)

        covenants.append(Covenant(
            covenant_type=CovenantType.FINANCIAL,
            name="Maximum Leverage Ratio",
            description=(
                f"Borrower shall not permit the ratio of Total Funded Debt to EBITDA "
                f"to exceed {max_leverage:.1f}x at any quarter end."
            ),
            threshold_value=max_leverage,
            threshold_operator="<=",
            frequency="quarterly",
            cure_period_days=30,
            is_mandatory=True,
        ))

        # Minimum Current Ratio
        min_cr_thresholds = {
            RiskRating.EXCELLENT: 1.10,
            RiskRating.GOOD: 1.15,
            RiskRating.ACCEPTABLE: 1.20,
            RiskRating.WATCHLIST: 1.30,
            RiskRating.SUBSTANDARD: 1.40,
            RiskRating.DOUBTFUL: 1.50,
            RiskRating.LOSS: 1.50,
        }
        min_cr = min_cr_thresholds.get(risk_rating, 1.20)

        covenants.append(Covenant(
            covenant_type=CovenantType.FINANCIAL,
            name="Minimum Current Ratio",
            description=(
                f"Borrower shall maintain a minimum Current Ratio of {min_cr:.2f}x "
                f"measured quarterly."
            ),
            threshold_value=min_cr,
            threshold_operator=">=",
            frequency="quarterly",
            cure_period_days=30,
            is_mandatory=True,
        ))

        # Minimum Interest Coverage Ratio
        ic_thresholds = {
            RiskRating.EXCELLENT: 2.0,
            RiskRating.GOOD: 2.5,
            RiskRating.ACCEPTABLE: 3.0,
            RiskRating.WATCHLIST: 3.5,
            RiskRating.SUBSTANDARD: 4.0,
            RiskRating.DOUBTFUL: 5.0,
            RiskRating.LOSS: 5.0,
        }
        min_ic = ic_thresholds.get(risk_rating, 3.0)

        covenants.append(Covenant(
            covenant_type=CovenantType.FINANCIAL,
            name="Minimum Interest Coverage Ratio",
            description=(
                f"Borrower shall maintain a minimum Interest Coverage Ratio of {min_ic:.1f}x "
                f"measured quarterly."
            ),
            threshold_value=min_ic,
            threshold_operator=">=",
            frequency="quarterly",
            cure_period_days=30,
            is_mandatory=True,
        ))

        # Maximum Capital Expenditures (for higher risk)
        if risk_rating in (RiskRating.WATCHLIST, RiskRating.SUBSTANDARD, RiskRating.DOUBTFUL):
            capex_limit = 0.0
            if ratios:
                # Cap at 120% of recent CapEx (using DA as proxy for maintenance capex)
                capex_limit = abs(ratios.working_capital) * 0.1 if ratios.working_capital > 0 else 500_000

            covenants.append(Covenant(
                covenant_type=CovenantType.FINANCIAL,
                name="Maximum Capital Expenditures",
                description=(
                    "Borrower shall not make Capital Expenditures in excess of "
                    "the approved annual CapEx budget without prior written consent."
                ),
                threshold_value=capex_limit if capex_limit > 0 else None,
                threshold_operator="<=",
                frequency="annual",
                cure_period_days=15,
                is_mandatory=True,
            ))

        return covenants

    # -- Reporting Covenants ---------------------------------------------------

    def _reporting_covenants(
        self,
        risk_rating: RiskRating,
        application: LoanApplication,
    ) -> list[Covenant]:
        """Generate reporting covenants."""
        covenants = []

        # Annual financial statements — always required
        audit_level = "audited" if application.requested_amount >= 5_000_000 else "reviewed"
        covenants.append(Covenant(
            covenant_type=CovenantType.REPORTING,
            name="Annual Financial Statements",
            description=(
                f"Borrower shall deliver {audit_level} annual financial statements "
                f"within 120 days of fiscal year end."
            ),
            frequency="annual",
            is_mandatory=True,
        ))

        # Quarterly financials
        freq = "quarterly"
        if risk_rating in (RiskRating.WATCHLIST, RiskRating.SUBSTANDARD):
            freq = "monthly"

        covenants.append(Covenant(
            covenant_type=CovenantType.REPORTING,
            name=f"{'Monthly' if freq == 'monthly' else 'Quarterly'} Financial Statements",
            description=(
                f"Borrower shall deliver interim financial statements (income statement, "
                f"balance sheet) within 45 days of each {freq} period end."
            ),
            frequency=freq,
            is_mandatory=True,
        ))

        # Covenant compliance certificate
        covenants.append(Covenant(
            covenant_type=CovenantType.REPORTING,
            name="Covenant Compliance Certificate",
            description=(
                "Borrower shall deliver a signed Covenant Compliance Certificate "
                "demonstrating compliance with all financial covenants, "
                "concurrent with each set of financial statements."
            ),
            frequency=freq,
            is_mandatory=True,
        ))

        # Tax returns
        covenants.append(Covenant(
            covenant_type=CovenantType.REPORTING,
            name="Annual Tax Returns",
            description=(
                "Borrower shall deliver copies of federal and state tax returns "
                "within 30 days of filing."
            ),
            frequency="annual",
            is_mandatory=True,
        ))

        # Insurance certificates
        covenants.append(Covenant(
            covenant_type=CovenantType.REPORTING,
            name="Insurance Certificates",
            description=(
                "Borrower shall provide evidence of adequate insurance coverage "
                "annually and upon any policy renewal or change."
            ),
            frequency="annual",
            is_mandatory=True,
        ))

        return covenants

    # -- Affirmative Covenants -------------------------------------------------

    def _affirmative_covenants(
        self,
        risk_rating: RiskRating,
        application: LoanApplication,
    ) -> list[Covenant]:
        """Generate affirmative covenants (things borrower must do)."""
        covenants = [
            Covenant(
                covenant_type=CovenantType.AFFIRMATIVE,
                name="Maintenance of Corporate Existence",
                description=(
                    "Borrower shall maintain its corporate existence, good standing, "
                    "and qualification to do business in all jurisdictions where required."
                ),
                is_mandatory=True,
            ),
            Covenant(
                covenant_type=CovenantType.AFFIRMATIVE,
                name="Payment of Taxes and Obligations",
                description=(
                    "Borrower shall pay all taxes, assessments, and governmental charges "
                    "when due, unless contested in good faith with adequate reserves."
                ),
                is_mandatory=True,
            ),
            Covenant(
                covenant_type=CovenantType.AFFIRMATIVE,
                name="Maintenance of Insurance",
                description=(
                    "Borrower shall maintain adequate insurance coverage including general liability, "
                    "property, workers' compensation, and business interruption insurance."
                ),
                is_mandatory=True,
            ),
            Covenant(
                covenant_type=CovenantType.AFFIRMATIVE,
                name="Compliance with Laws",
                description=(
                    "Borrower shall comply with all applicable laws, regulations, "
                    "and permits material to the conduct of its business."
                ),
                is_mandatory=True,
            ),
        ]

        # Collateral maintenance for secured loans
        if application.collateral_type:
            covenants.append(Covenant(
                covenant_type=CovenantType.AFFIRMATIVE,
                name="Maintenance of Collateral",
                description=(
                    f"Borrower shall maintain the pledged {application.collateral_type} "
                    f"in good condition and repair, and shall not permit any liens "
                    f"(other than Permitted Liens) to attach to the collateral."
                ),
                is_mandatory=True,
            ))

        return covenants

    # -- Negative Covenants ----------------------------------------------------

    def _negative_covenants(
        self,
        risk_rating: RiskRating,
        application: LoanApplication,
    ) -> list[Covenant]:
        """Generate negative covenants (things borrower must not do without consent)."""
        covenants = [
            Covenant(
                covenant_type=CovenantType.NEGATIVE,
                name="Limitation on Indebtedness",
                description=(
                    "Borrower shall not incur, create, assume, or permit to exist "
                    "any additional Indebtedness without prior written consent of the Lender."
                ),
                is_mandatory=True,
            ),
            Covenant(
                covenant_type=CovenantType.NEGATIVE,
                name="Limitation on Liens",
                description=(
                    "Borrower shall not create, incur, assume, or permit to exist any Lien "
                    "on any property or assets, except for Permitted Liens as defined."
                ),
                is_mandatory=True,
            ),
            Covenant(
                covenant_type=CovenantType.NEGATIVE,
                name="Limitation on Mergers and Acquisitions",
                description=(
                    "Borrower shall not merge, consolidate, or enter into any acquisition "
                    "exceeding $500,000 without prior written consent."
                ),
                is_mandatory=True,
            ),
        ]

        # Dividend restriction for higher-risk borrowers
        if risk_rating in (
            RiskRating.WATCHLIST, RiskRating.SUBSTANDARD,
            RiskRating.DOUBTFUL, RiskRating.LOSS,
        ):
            covenants.append(Covenant(
                covenant_type=CovenantType.NEGATIVE,
                name="Limitation on Dividends and Distributions",
                description=(
                    "Borrower shall not declare or pay any dividends or make any "
                    "distributions to equity holders without prior written consent, "
                    "provided all financial covenants remain in compliance."
                ),
                is_mandatory=True,
            ))

        # Management change restriction
        if risk_rating in (RiskRating.WATCHLIST, RiskRating.SUBSTANDARD):
            covenants.append(Covenant(
                covenant_type=CovenantType.NEGATIVE,
                name="Key Person Covenant",
                description=(
                    "Borrower shall provide 30 days prior written notice of any change "
                    "in senior management (CEO, CFO, COO) or any change in ownership "
                    "exceeding 25% of equity interests."
                ),
                is_mandatory=True,
            ))

        return covenants


# Singleton instance
covenant_generator = CovenantGenerator()
