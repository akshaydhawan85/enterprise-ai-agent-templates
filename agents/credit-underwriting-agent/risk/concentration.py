"""
Credit Underwriting Agent — Portfolio Concentration Analysis
Monitors concentration limits by industry, geography, and single borrower exposure.
Regulatory requirement per OCC/FDIC guidance on concentration risk management.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Optional

from config import settings
from integrations.underwriting_db import db
from models.schemas import (
    ConcentrationEntry,
    LoanApplication,
    PortfolioConcentration,
)


class ConcentrationAnalyzer:
    """Portfolio concentration risk analyzer.

    Monitors and reports on concentration levels across:
    - Industry sectors
    - Geographic regions
    - Single borrower exposure
    """

    def __init__(
        self,
        max_industry_pct: float = 25.0,
        max_geography_pct: float = 30.0,
        max_single_borrower_pct: float = 10.0,
    ):
        self.max_industry_pct = max_industry_pct
        self.max_geography_pct = max_geography_pct
        self.max_single_borrower_pct = max_single_borrower_pct

    async def analyze(
        self,
        include_proposed: Optional[LoanApplication] = None,
    ) -> PortfolioConcentration:
        """Analyze current portfolio concentration.

        Optionally includes a proposed loan to show pro-forma impact.
        """
        approved = await db.get_all_applications_approved()

        # Include proposed if provided
        all_apps = list(approved)
        if include_proposed:
            all_apps.append(include_proposed)

        if not all_apps:
            return PortfolioConcentration(
                total_portfolio_exposure=0.0,
                overall_assessment="Portfolio is empty. No concentration analysis available.",
            )

        total_exposure = sum(a.requested_amount for a in all_apps)

        # Industry concentration
        industry_map: dict[str, float] = defaultdict(float)
        for app in all_apps:
            industry = app.borrower.industry or "Unclassified"
            industry_map[industry] += app.requested_amount

        industry_concentrations = []
        for name, amount in sorted(industry_map.items(), key=lambda x: -x[1]):
            pct = (amount / total_exposure) * 100 if total_exposure > 0 else 0.0
            within_limit = pct <= self.max_industry_pct
            breach_amount = None
            if not within_limit:
                max_allowed = total_exposure * (self.max_industry_pct / 100)
                breach_amount = amount - max_allowed

            industry_concentrations.append(ConcentrationEntry(
                category="industry",
                name=name,
                exposure_amount=round(amount, 2),
                exposure_pct=round(pct, 2),
                limit_pct=self.max_industry_pct,
                within_limit=within_limit,
                breach_amount=round(breach_amount, 2) if breach_amount else None,
            ))

        # Geography concentration
        geo_map: dict[str, float] = defaultdict(float)
        for app in all_apps:
            state = app.borrower.state or app.borrower.country or "Unknown"
            geo_map[state] += app.requested_amount

        geography_concentrations = []
        for name, amount in sorted(geo_map.items(), key=lambda x: -x[1]):
            pct = (amount / total_exposure) * 100 if total_exposure > 0 else 0.0
            within_limit = pct <= self.max_geography_pct
            breach_amount = None
            if not within_limit:
                max_allowed = total_exposure * (self.max_geography_pct / 100)
                breach_amount = amount - max_allowed

            geography_concentrations.append(ConcentrationEntry(
                category="geography",
                name=name,
                exposure_amount=round(amount, 2),
                exposure_pct=round(pct, 2),
                limit_pct=self.max_geography_pct,
                within_limit=within_limit,
                breach_amount=round(breach_amount, 2) if breach_amount else None,
            ))

        # Single borrower concentration
        borrower_map: dict[str, float] = defaultdict(float)
        borrower_names: dict[str, str] = {}
        for app in all_apps:
            borrower_map[app.borrower.id] += app.requested_amount
            borrower_names[app.borrower.id] = app.borrower.legal_name

        borrower_concentrations = []
        for bid, amount in sorted(borrower_map.items(), key=lambda x: -x[1]):
            pct = (amount / total_exposure) * 100 if total_exposure > 0 else 0.0
            within_limit = pct <= self.max_single_borrower_pct
            breach_amount = None
            if not within_limit:
                max_allowed = total_exposure * (self.max_single_borrower_pct / 100)
                breach_amount = amount - max_allowed

            borrower_concentrations.append(ConcentrationEntry(
                category="borrower",
                name=borrower_names.get(bid, bid),
                exposure_amount=round(amount, 2),
                exposure_pct=round(pct, 2),
                limit_pct=self.max_single_borrower_pct,
                within_limit=within_limit,
                breach_amount=round(breach_amount, 2) if breach_amount else None,
            ))

        # Collect all breaches
        all_entries = industry_concentrations + geography_concentrations + borrower_concentrations
        breaches = [e for e in all_entries if not e.within_limit]

        # Overall assessment
        if not breaches:
            assessment = (
                f"Portfolio concentration within all limits. "
                f"Total exposure: ${total_exposure:,.0f} across {len(all_apps)} loans. "
                f"No concentration breaches detected."
            )
        else:
            breach_summary = "; ".join(
                f"{b.category}/{b.name}: {b.exposure_pct:.1f}% (limit: {b.limit_pct:.1f}%)"
                for b in breaches
            )
            assessment = (
                f"CONCENTRATION WARNING: {len(breaches)} limit breach(es) detected. "
                f"Total exposure: ${total_exposure:,.0f}. "
                f"Breaches: {breach_summary}. "
                f"Immediate review required per concentration risk policy."
            )

        return PortfolioConcentration(
            total_portfolio_exposure=round(total_exposure, 2),
            report_date=date.today(),
            industry_concentrations=industry_concentrations,
            geography_concentrations=geography_concentrations,
            borrower_concentrations=borrower_concentrations,
            breaches=breaches,
            overall_assessment=assessment,
        )

    async def check_proposed_impact(
        self, application: LoanApplication
    ) -> dict:
        """Check how a proposed loan would impact concentration limits."""
        current = await self.analyze()
        pro_forma = await self.analyze(include_proposed=application)

        new_breaches = [
            b for b in pro_forma.breaches
            if b not in current.breaches
        ]

        return {
            "current_exposure": current.total_portfolio_exposure,
            "proposed_exposure": pro_forma.total_portfolio_exposure,
            "current_breaches": len(current.breaches),
            "pro_forma_breaches": len(pro_forma.breaches),
            "new_breaches": len(new_breaches),
            "new_breach_details": [
                {
                    "category": b.category,
                    "name": b.name,
                    "exposure_pct": b.exposure_pct,
                    "limit_pct": b.limit_pct,
                    "breach_amount": b.breach_amount,
                }
                for b in new_breaches
            ],
            "within_limits": len(new_breaches) == 0,
        }


# Singleton instance
concentration_analyzer = ConcentrationAnalyzer(
    max_industry_pct=settings.max_portfolio_concentration_pct,
    max_single_borrower_pct=settings.max_single_borrower_pct,
)
