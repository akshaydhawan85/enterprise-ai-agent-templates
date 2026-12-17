"""Shrinkage root cause analysis: theft, damage, admin error, vendor fraud."""

from __future__ import annotations

import logging
import uuid
from collections import defaultdict
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import PerformanceMetric, ShrinkageCause, ShrinkageEvent, Store
from app.schemas import ShrinkageAnalysisResponse

logger = logging.getLogger(__name__)

# Industry benchmarks for shrinkage cause distribution
INDUSTRY_BENCHMARKS = {
    ShrinkageCause.EXTERNAL_THEFT: 0.37,
    ShrinkageCause.INTERNAL_THEFT: 0.28,
    ShrinkageCause.ADMIN_ERROR: 0.21,
    ShrinkageCause.VENDOR_FRAUD: 0.06,
    ShrinkageCause.DAMAGE: 0.05,
    ShrinkageCause.UNKNOWN: 0.03,
}


class ShrinkageAnalyzer:
    """Analyzes shrinkage patterns, identifies root causes, and generates recommendations."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()

    async def analyze(
        self,
        store_id: uuid.UUID,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> ShrinkageAnalysisResponse:
        """Perform full shrinkage root cause analysis.

        Computes:
        - Total shrinkage amount and rate vs sales
        - Breakdown by cause and department
        - Monthly trend data
        - High-risk indicators (exception-based reporting)
        - Actionable recommendations
        """
        if date_to is None:
            date_to = date.today()
        if date_from is None:
            date_from = date_to - timedelta(days=90)

        events = await self._load_events(store_id, date_from, date_to)
        total_sales = await self._total_sales(store_id, date_from, date_to)

        if not events:
            return ShrinkageAnalysisResponse(
                total_shrinkage=0.0,
                shrinkage_pct_of_sales=0.0,
                by_cause={},
                by_department={},
                trend=[],
                high_risk_indicators=[],
                recommendations=["No shrinkage events recorded in this period. Verify that loss events are being captured."],
            )

        total_shrinkage = sum(e.amount for e in events)
        shrinkage_pct = (total_shrinkage / total_sales * 100) if total_sales > 0 else 0

        by_cause = self._aggregate_by_cause(events)
        by_department = self._aggregate_by_department(events)
        trend = self._compute_monthly_trend(events)
        high_risk = self._identify_high_risk_indicators(events, by_cause, by_department, shrinkage_pct)
        recommendations = self._generate_recommendations(
            shrinkage_pct, by_cause, by_department, high_risk, total_shrinkage, total_sales
        )

        return ShrinkageAnalysisResponse(
            total_shrinkage=round(total_shrinkage, 2),
            shrinkage_pct_of_sales=round(shrinkage_pct, 3),
            by_cause={k: round(v, 2) for k, v in by_cause.items()},
            by_department={k: round(v, 2) for k, v in by_department.items()},
            trend=trend,
            high_risk_indicators=high_risk,
            recommendations=recommendations,
        )

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    async def _load_events(self, store_id: uuid.UUID, date_from: date, date_to: date) -> List[ShrinkageEvent]:
        result = await self.db.execute(
            select(ShrinkageEvent)
            .where(
                ShrinkageEvent.store_id == store_id,
                ShrinkageEvent.event_date >= date_from,
                ShrinkageEvent.event_date <= date_to,
            )
            .order_by(ShrinkageEvent.event_date)
        )
        return list(result.scalars().all())

    async def _total_sales(self, store_id: uuid.UUID, date_from: date, date_to: date) -> float:
        result = await self.db.execute(
            select(func.sum(PerformanceMetric.net_sales))
            .where(
                PerformanceMetric.store_id == store_id,
                PerformanceMetric.metric_date >= date_from,
                PerformanceMetric.metric_date <= date_to,
            )
        )
        return result.scalar() or 0.0

    # ------------------------------------------------------------------
    # Aggregation
    # ------------------------------------------------------------------

    def _aggregate_by_cause(self, events: List[ShrinkageEvent]) -> Dict[str, float]:
        totals: Dict[str, float] = defaultdict(float)
        for e in events:
            totals[e.cause.value] += e.amount
        return dict(totals)

    def _aggregate_by_department(self, events: List[ShrinkageEvent]) -> Dict[str, float]:
        totals: Dict[str, float] = defaultdict(float)
        for e in events:
            totals[e.department] += e.amount
        return dict(totals)

    def _compute_monthly_trend(self, events: List[ShrinkageEvent]) -> List[Dict[str, Any]]:
        """Group shrinkage events by month and return trend data."""
        monthly: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"amount": 0.0, "event_count": 0})
        for e in events:
            month_key = e.event_date.strftime("%Y-%m")
            monthly[month_key]["amount"] += e.amount
            monthly[month_key]["event_count"] += 1

        trend = []
        prev_amount = None
        for month_key in sorted(monthly.keys()):
            entry = monthly[month_key]
            change_pct = None
            if prev_amount is not None and prev_amount > 0:
                change_pct = round(((entry["amount"] - prev_amount) / prev_amount) * 100, 1)
            trend.append({
                "month": month_key,
                "amount": round(entry["amount"], 2),
                "event_count": entry["event_count"],
                "change_pct": change_pct,
            })
            prev_amount = entry["amount"]
        return trend

    # ------------------------------------------------------------------
    # Risk analysis
    # ------------------------------------------------------------------

    def _identify_high_risk_indicators(
        self,
        events: List[ShrinkageEvent],
        by_cause: Dict[str, float],
        by_department: Dict[str, float],
        shrinkage_pct: float,
    ) -> List[str]:
        """Flag high-risk patterns using exception-based reporting logic."""
        indicators: List[str] = []
        total = sum(by_cause.values()) or 1

        # Check if internal theft proportion exceeds industry benchmark
        internal_pct = by_cause.get("internal_theft", 0) / total
        if internal_pct > INDUSTRY_BENCHMARKS[ShrinkageCause.INTERNAL_THEFT] * 1.3:
            indicators.append(
                f"Internal theft accounts for {internal_pct:.0%} of shrinkage, "
                f"significantly above the industry benchmark of {INDUSTRY_BENCHMARKS[ShrinkageCause.INTERNAL_THEFT]:.0%}. "
                "Review employee discount usage, void rates, and refund patterns."
            )

        # Admin error spike
        admin_pct = by_cause.get("admin_error", 0) / total
        if admin_pct > INDUSTRY_BENCHMARKS[ShrinkageCause.ADMIN_ERROR] * 1.5:
            indicators.append(
                f"Administrative errors represent {admin_pct:.0%} of shrinkage. "
                "Audit receiving logs, pricing changes, and markdown processing."
            )

        # Overall shrinkage rate too high
        target = self.settings.default_shrinkage_target
        if shrinkage_pct > target * 1.5:
            indicators.append(
                f"Shrinkage rate of {shrinkage_pct:.2f}% is over 50% above the {target}% target. Escalate to district manager."
            )

        # Department concentration
        if by_department:
            worst_dept = max(by_department, key=by_department.get)
            dept_pct = by_department[worst_dept] / total
            if dept_pct > 0.40:
                indicators.append(
                    f"Department '{worst_dept}' accounts for {dept_pct:.0%} of all shrinkage. Focus loss prevention efforts here."
                )

        # High-value single events
        big_events = [e for e in events if e.amount > 1000]
        if len(big_events) >= 3:
            indicators.append(
                f"{len(big_events)} individual shrinkage events exceed $1,000. "
                "Investigate for organized retail crime or vendor fraud patterns."
            )

        # Recent acceleration
        if len(events) >= 10:
            midpoint = len(events) // 2
            first_half_total = sum(e.amount for e in events[:midpoint])
            second_half_total = sum(e.amount for e in events[midpoint:])
            if first_half_total > 0 and second_half_total / first_half_total > 1.5:
                indicators.append(
                    "Shrinkage is accelerating: the second half of the analysis period shows "
                    f"a {((second_half_total / first_half_total) - 1) * 100:.0f}% increase over the first half."
                )

        return indicators

    # ------------------------------------------------------------------
    # Recommendations
    # ------------------------------------------------------------------

    def _generate_recommendations(
        self,
        shrinkage_pct: float,
        by_cause: Dict[str, float],
        by_department: Dict[str, float],
        high_risk: List[str],
        total_shrinkage: float,
        total_sales: float,
    ) -> List[str]:
        recs: List[str] = []
        total = sum(by_cause.values()) or 1

        if shrinkage_pct <= self.settings.default_shrinkage_target:
            recs.append(
                f"Shrinkage rate ({shrinkage_pct:.2f}%) is at or below target ({self.settings.default_shrinkage_target}%). "
                "Continue current loss prevention practices."
            )
        else:
            recs.append(
                f"Shrinkage rate ({shrinkage_pct:.2f}%) exceeds target ({self.settings.default_shrinkage_target}%). "
                "Develop a 90-day shrinkage reduction action plan."
            )

        # Cause-specific recommendations
        external = by_cause.get("external_theft", 0) / total
        if external > 0.30:
            recs.append(
                "External theft is the leading cause. Consider: enhanced EAS tagging, "
                "increased floor presence during peak hours, and locking high-risk merchandise."
            )

        internal = by_cause.get("internal_theft", 0) / total
        if internal > 0.25:
            recs.append(
                "Internal theft is a significant contributor. Implement: exception-based reporting (POS), "
                "random bag checks, and annual loss prevention awareness training."
            )

        admin_err = by_cause.get("admin_error", 0) / total
        if admin_err > 0.15:
            recs.append(
                "Administrative errors are driving shrinkage. Focus on: "
                "receiving accuracy verification, price change audit process, and markdown reconciliation."
            )

        vendor = by_cause.get("vendor_fraud", 0) / total
        if vendor > 0.05:
            recs.append(
                "Vendor fraud is above typical levels. Require two-person receiving for high-risk vendors "
                "and conduct blind receiving audits."
            )

        damage = by_cause.get("damage", 0) / total
        if damage > 0.10:
            recs.append(
                "Damage/breakage is elevated. Review handling procedures, stockroom organization, "
                "and replenishment methods for fragile items."
            )

        # Department-specific
        if by_department:
            top_depts = sorted(by_department.items(), key=lambda x: x[1], reverse=True)[:2]
            for dept, amt in top_depts:
                pct = amt / total * 100
                if pct > 25:
                    recs.append(
                        f"Department '{dept}' represents {pct:.0f}% of shrinkage (${amt:,.2f}). "
                        "Assign dedicated loss prevention resources to this department."
                    )

        return recs
