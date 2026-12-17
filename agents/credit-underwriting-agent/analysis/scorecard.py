"""
Credit Underwriting Agent — 5C's Credit Scorecard
Weighted scoring model: Character (20%), Capacity (30%), Capital (20%),
Collateral (15%), Conditions (15%). Produces 0-100 composite score.
"""

from __future__ import annotations

from typing import Any, Optional

from config import settings
from models.schemas import (
    Borrower,
    CreditReport,
    CreditScorecard,
    FinancialRatios,
    LoanApplication,
    RiskRating,
    ScorecardFactor,
)


# -- Default Weights ---------------------------------------------------------

DEFAULT_WEIGHTS = {
    "character": 0.20,
    "capacity": 0.30,
    "capital": 0.20,
    "collateral": 0.15,
    "conditions": 0.15,
}


class CreditScorecardEngine:
    """5C's credit scoring model for commercial loans."""

    def __init__(self, weights: Optional[dict[str, float]] = None):
        self.weights = weights or DEFAULT_WEIGHTS.copy()

    def score(
        self,
        application: LoanApplication,
        ratios: Optional[FinancialRatios] = None,
        credit_report: Optional[CreditReport] = None,
    ) -> CreditScorecard:
        """Compute the full 5C's scorecard."""
        borrower = application.borrower

        # Score each C
        char_score, char_subs, char_narr = self._score_character(borrower, credit_report)
        cap_score, cap_subs, cap_narr = self._score_capacity(ratios, credit_report)
        capital_score, capital_subs, capital_narr = self._score_capital(ratios, borrower)
        coll_score, coll_subs, coll_narr = self._score_collateral(application)
        cond_score, cond_subs, cond_narr = self._score_conditions(application, borrower)

        factors = [
            ScorecardFactor(
                factor="character",
                score=char_score,
                weight=self.weights["character"],
                weighted_score=round(char_score * self.weights["character"], 2),
                sub_factors=char_subs,
                narrative=char_narr,
            ),
            ScorecardFactor(
                factor="capacity",
                score=cap_score,
                weight=self.weights["capacity"],
                weighted_score=round(cap_score * self.weights["capacity"], 2),
                sub_factors=cap_subs,
                narrative=cap_narr,
            ),
            ScorecardFactor(
                factor="capital",
                score=capital_score,
                weight=self.weights["capital"],
                weighted_score=round(capital_score * self.weights["capital"], 2),
                sub_factors=capital_subs,
                narrative=capital_narr,
            ),
            ScorecardFactor(
                factor="collateral",
                score=coll_score,
                weight=self.weights["collateral"],
                weighted_score=round(coll_score * self.weights["collateral"], 2),
                sub_factors=coll_subs,
                narrative=coll_narr,
            ),
            ScorecardFactor(
                factor="conditions",
                score=cond_score,
                weight=self.weights["conditions"],
                weighted_score=round(cond_score * self.weights["conditions"], 2),
                sub_factors=cond_subs,
                narrative=cond_narr,
            ),
        ]

        # Weighted overall
        overall = sum(f.weighted_score for f in factors)
        overall_score = min(100, max(0, int(round(overall))))
        risk_rating = self._determine_rating(overall_score)

        # Identify strengths and weaknesses
        strengths = []
        weaknesses = []
        mitigants = []

        for f in factors:
            if f.score >= 75:
                strengths.append(f"{f.factor.title()}: {f.narrative}")
            elif f.score < 50:
                weaknesses.append(f"{f.factor.title()}: {f.narrative}")

        if application.collateral_value and application.requested_amount:
            if application.collateral_value >= application.requested_amount * 1.25:
                mitigants.append("Strong collateral coverage (>125% LTV)")

        if borrower.guarantor_name and borrower.guarantor_net_worth:
            mitigants.append(
                f"Personal guarantee from {borrower.guarantor_name} "
                f"(net worth: ${borrower.guarantor_net_worth:,.0f})"
            )

        recommended = self._determine_recommendation(overall_score, risk_rating)

        return CreditScorecard(
            overall_score=overall_score,
            risk_rating=risk_rating,
            factors=factors,
            strengths=strengths,
            weaknesses=weaknesses,
            mitigants=mitigants,
            recommended_action=recommended,
        )

    # -- Character (20%) ----------------------------------------------------------

    def _score_character(
        self,
        borrower: Borrower,
        credit_report: Optional[CreditReport],
    ) -> tuple[int, list[dict[str, Any]], str]:
        """Score character: management quality, credit history, reputation."""
        score = 50  # Base
        subs = []

        # Years in business
        yib = borrower.years_in_business or 0
        if yib >= 20:
            yib_score = 95
        elif yib >= 10:
            yib_score = 80
        elif yib >= 5:
            yib_score = 65
        elif yib >= 2:
            yib_score = 45
        else:
            yib_score = 25
        subs.append({"name": "Years in Business", "value": yib, "score": yib_score})

        # Management experience
        mgt = borrower.management_experience_years or 0
        if mgt >= 15:
            mgt_score = 90
        elif mgt >= 10:
            mgt_score = 75
        elif mgt >= 5:
            mgt_score = 55
        else:
            mgt_score = 35
        subs.append({"name": "Management Experience", "value": mgt, "score": mgt_score})

        # Credit history from bureau
        bureau_score = 50
        if credit_report:
            cs = credit_report.credit_score
            if cs >= 80:
                bureau_score = 95
            elif cs >= 65:
                bureau_score = 75
            elif cs >= 50:
                bureau_score = 55
            elif cs >= 35:
                bureau_score = 35
            else:
                bureau_score = 15

            # Delinquency penalty
            total_delinq = (
                credit_report.delinquencies_30
                + credit_report.delinquencies_60 * 2
                + credit_report.delinquencies_90_plus * 3
            )
            if total_delinq > 0:
                bureau_score = max(10, bureau_score - min(30, total_delinq * 5))

            # Bankruptcy/lien/judgment penalty
            if credit_report.bankruptcies > 0:
                bureau_score = max(5, bureau_score - 40)
            if credit_report.liens > 0:
                bureau_score = max(10, bureau_score - 15)
            if credit_report.judgments > 0:
                bureau_score = max(10, bureau_score - 20)

        subs.append({"name": "Credit History", "value": bureau_score, "score": bureau_score})

        # Payment index
        pi_score = 50
        if credit_report and credit_report.payment_index:
            pi = credit_report.payment_index
            if pi >= 90:
                pi_score = 95
            elif pi >= 80:
                pi_score = 75
            elif pi >= 70:
                pi_score = 55
            elif pi >= 60:
                pi_score = 35
            else:
                pi_score = 15
        subs.append({"name": "Payment Index", "value": pi_score, "score": pi_score})

        # Weighted average of sub-factors
        score = int(round(yib_score * 0.25 + mgt_score * 0.20 + bureau_score * 0.35 + pi_score * 0.20))
        score = max(0, min(100, score))

        narrative = (
            f"Business established for {yib} years with {mgt} years management experience. "
            f"Bureau credit score: {credit_report.credit_score if credit_report else 'N/A'}."
        )
        return score, subs, narrative

    # -- Capacity (30%) -----------------------------------------------------------

    def _score_capacity(
        self,
        ratios: Optional[FinancialRatios],
        credit_report: Optional[CreditReport],
    ) -> tuple[int, list[dict[str, Any]], str]:
        """Score capacity: ability to repay from cash flows."""
        subs = []

        if ratios is None:
            return 40, [{"name": "No Financial Data", "value": 0, "score": 40}], "Insufficient financial data to assess capacity."

        # DSCR
        dscr = ratios.dscr
        if dscr >= 2.0:
            dscr_score = 95
        elif dscr >= 1.5:
            dscr_score = 80
        elif dscr >= 1.25:
            dscr_score = 65
        elif dscr >= 1.0:
            dscr_score = 40
        else:
            dscr_score = 15
        subs.append({"name": "DSCR", "value": round(dscr, 2), "score": dscr_score})

        # Interest Coverage
        ic = ratios.interest_coverage
        if ic >= 5.0:
            ic_score = 95
        elif ic >= 3.0:
            ic_score = 75
        elif ic >= 2.0:
            ic_score = 55
        elif ic >= 1.5:
            ic_score = 35
        else:
            ic_score = 15
        subs.append({"name": "Interest Coverage", "value": round(ic, 2), "score": ic_score})

        # Operating Margin
        om = ratios.operating_margin
        if om >= 0.15:
            om_score = 90
        elif om >= 0.08:
            om_score = 70
        elif om >= 0.04:
            om_score = 50
        elif om >= 0.0:
            om_score = 30
        else:
            om_score = 10
        subs.append({"name": "Operating Margin", "value": round(om, 4), "score": om_score})

        # Revenue trend (proxy: use current ratio as stability indicator)
        cr = ratios.current_ratio
        if cr >= 2.0:
            cr_score = 90
        elif cr >= 1.5:
            cr_score = 70
        elif cr >= 1.2:
            cr_score = 50
        elif cr >= 1.0:
            cr_score = 30
        else:
            cr_score = 10
        subs.append({"name": "Liquidity (Current Ratio)", "value": round(cr, 2), "score": cr_score})

        score = int(round(dscr_score * 0.40 + ic_score * 0.25 + om_score * 0.20 + cr_score * 0.15))
        score = max(0, min(100, score))

        narrative = (
            f"DSCR of {dscr:.2f}x, interest coverage of {ic:.2f}x, "
            f"operating margin of {om:.1%}. "
            f"{'Adequate' if dscr >= 1.25 else 'Insufficient'} cash flow coverage."
        )
        return score, subs, narrative

    # -- Capital (20%) ------------------------------------------------------------

    def _score_capital(
        self,
        ratios: Optional[FinancialRatios],
        borrower: Borrower,
    ) -> tuple[int, list[dict[str, Any]], str]:
        """Score capital: borrower's equity investment and financial strength."""
        subs = []

        if ratios is None:
            return 40, [{"name": "No Financial Data", "value": 0, "score": 40}], "Insufficient data."

        # Debt-to-Equity
        dte = ratios.debt_to_equity
        if dte <= 0.5:
            dte_score = 95
        elif dte <= 1.0:
            dte_score = 80
        elif dte <= 2.0:
            dte_score = 60
        elif dte <= 3.0:
            dte_score = 40
        elif dte <= 4.0:
            dte_score = 25
        else:
            dte_score = 10
        subs.append({"name": "Debt-to-Equity", "value": round(dte, 2), "score": dte_score})

        # ROE
        roe = ratios.roe
        if roe >= 0.20:
            roe_score = 90
        elif roe >= 0.12:
            roe_score = 75
        elif roe >= 0.06:
            roe_score = 55
        elif roe >= 0.0:
            roe_score = 35
        else:
            roe_score = 10
        subs.append({"name": "Return on Equity", "value": round(roe, 4), "score": roe_score})

        # Working Capital
        wc = ratios.working_capital
        if wc > 0:
            wc_score = 70 + min(30, int(wc / 500_000))
        else:
            wc_score = max(5, 40 + int(wc / 500_000))
        wc_score = max(0, min(100, wc_score))
        subs.append({"name": "Working Capital", "value": round(wc, 0), "score": wc_score})

        # Guarantor boost
        guarantor_score = 50
        if borrower.guarantor_name and borrower.guarantor_net_worth:
            if borrower.guarantor_net_worth >= 5_000_000:
                guarantor_score = 90
            elif borrower.guarantor_net_worth >= 1_000_000:
                guarantor_score = 75
            else:
                guarantor_score = 60
        subs.append({"name": "Guarantor Strength", "value": guarantor_score, "score": guarantor_score})

        score = int(round(dte_score * 0.35 + roe_score * 0.25 + wc_score * 0.20 + guarantor_score * 0.20))
        score = max(0, min(100, score))

        narrative = (
            f"Debt-to-equity of {dte:.2f}x, ROE of {roe:.1%}. "
            f"Working capital: ${wc:,.0f}."
        )
        return score, subs, narrative

    # -- Collateral (15%) ---------------------------------------------------------

    def _score_collateral(
        self, application: LoanApplication
    ) -> tuple[int, list[dict[str, Any]], str]:
        """Score collateral: quality and coverage of pledged assets."""
        subs = []

        if not application.collateral_type or not application.collateral_value:
            subs.append({"name": "Collateral Type", "value": "unsecured", "score": 20})
            return 20, subs, "Unsecured loan — no collateral pledged."

        # LTV ratio
        ltv = application.requested_amount / max(1, application.collateral_value)
        if ltv <= 0.60:
            ltv_score = 95
        elif ltv <= 0.75:
            ltv_score = 80
        elif ltv <= 0.85:
            ltv_score = 65
        elif ltv <= 0.95:
            ltv_score = 45
        else:
            ltv_score = 25
        subs.append({"name": "LTV Ratio", "value": round(ltv, 2), "score": ltv_score})

        # Collateral type quality
        type_scores = {
            "cash": 95, "treasury_securities": 95,
            "real_estate_commercial": 80, "real_estate_residential": 75,
            "equipment": 65, "machinery": 65,
            "accounts_receivable": 55, "inventory": 45,
            "intellectual_property": 30, "personal_guarantee": 40,
        }
        ctype = application.collateral_type.lower().replace(" ", "_")
        type_score = type_scores.get(ctype, 50)
        subs.append({"name": "Collateral Type Quality", "value": ctype, "score": type_score})

        score = int(round(ltv_score * 0.60 + type_score * 0.40))
        score = max(0, min(100, score))

        narrative = (
            f"Collateral: {application.collateral_type} valued at ${application.collateral_value:,.0f}. "
            f"LTV: {ltv:.0%}."
        )
        return score, subs, narrative

    # -- Conditions (15%) ---------------------------------------------------------

    def _score_conditions(
        self,
        application: LoanApplication,
        borrower: Borrower,
    ) -> tuple[int, list[dict[str, Any]], str]:
        """Score conditions: loan purpose, terms, industry/economic environment."""
        subs = []

        # Industry risk
        industry = (borrower.industry or "unknown").lower().replace(" ", "_")
        if industry in settings.high_risk_industries:
            ind_score = 25
        else:
            ind_score = 70
        subs.append({"name": "Industry Risk", "value": industry, "score": ind_score})

        # Loan type suitability
        type_scores = {
            "term_loan": 75, "revolving_credit": 70, "commercial_mortgage": 80,
            "equipment_finance": 75, "sba": 80, "construction": 50,
            "bridge_loan": 45, "letters_of_credit": 70,
        }
        type_score = type_scores.get(application.loan_type.value, 60)
        subs.append({"name": "Loan Type", "value": application.loan_type.value, "score": type_score})

        # Loan size relative to revenue
        rev = borrower.annual_revenue or 1
        size_ratio = application.requested_amount / max(1, rev)
        if size_ratio <= 0.25:
            size_score = 90
        elif size_ratio <= 0.50:
            size_score = 70
        elif size_ratio <= 1.0:
            size_score = 50
        else:
            size_score = 25
        subs.append({"name": "Loan/Revenue Ratio", "value": round(size_ratio, 2), "score": size_score})

        # Purpose clarity
        purpose_score = 60  # Default for generic purpose
        purpose_lower = application.purpose.lower()
        if any(kw in purpose_lower for kw in ["expansion", "growth", "equipment", "acquisition"]):
            purpose_score = 75
        elif any(kw in purpose_lower for kw in ["working capital", "operations"]):
            purpose_score = 65
        elif any(kw in purpose_lower for kw in ["refinance", "debt consolidation"]):
            purpose_score = 55
        elif any(kw in purpose_lower for kw in ["speculative", "startup"]):
            purpose_score = 30
        subs.append({"name": "Loan Purpose", "value": application.purpose[:50], "score": purpose_score})

        score = int(round(ind_score * 0.30 + type_score * 0.20 + size_score * 0.25 + purpose_score * 0.25))
        score = max(0, min(100, score))

        narrative = (
            f"Industry: {industry}. Loan type: {application.loan_type.value}. "
            f"Requested amount is {size_ratio:.0%} of annual revenue."
        )
        return score, subs, narrative

    # -- Rating & Recommendation -------------------------------------------------

    def _determine_rating(self, score: int) -> RiskRating:
        """Map overall score to risk rating."""
        if score >= settings.excellent_score_threshold:
            return RiskRating.EXCELLENT
        elif score >= settings.good_score_threshold:
            return RiskRating.GOOD
        elif score >= settings.acceptable_score_threshold:
            return RiskRating.ACCEPTABLE
        elif score >= settings.watchlist_score_threshold:
            return RiskRating.WATCHLIST
        elif score >= 25:
            return RiskRating.SUBSTANDARD
        elif score >= 10:
            return RiskRating.DOUBTFUL
        else:
            return RiskRating.LOSS

    def _determine_recommendation(self, score: int, rating: RiskRating) -> str:
        """Generate a recommended action based on the score."""
        if rating in (RiskRating.EXCELLENT, RiskRating.GOOD):
            return "APPROVE. Strong credit profile supports loan approval at standard terms."
        elif rating == RiskRating.ACCEPTABLE:
            return "CONDITIONALLY APPROVE. Acceptable credit profile; consider enhanced covenants and monitoring."
        elif rating == RiskRating.WATCHLIST:
            return "CONDITIONAL/ADDITIONAL REVIEW. Elevated risk — require additional collateral, guarantees, or enhanced covenants."
        elif rating == RiskRating.SUBSTANDARD:
            return "DECLINE or RESTRUCTURE. Significant credit weaknesses; approve only with substantial risk mitigation."
        else:
            return "DECLINE. Unacceptable credit risk — does not meet minimum underwriting standards."


# Singleton instance
scorecard_engine = CreditScorecardEngine()
