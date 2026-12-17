"""RFM segmentation, behavioral clustering, and value tier assignment.

Implements quintile-based RFM scoring, value tier classification, behavioral
segmentation by purchase patterns, and cohort analysis for retention tracking.
"""

from __future__ import annotations

import math
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Customer,
    Interaction,
    Segment,
    SegmentMembership,
    SegmentType,
    Transaction,
)


# ---------------------------------------------------------------------------
# RFM labels
# ---------------------------------------------------------------------------
RFM_SEGMENT_MAP: dict[str, dict[str, Any]] = {
    "Champions": {
        "r_range": (4, 5),
        "f_range": (4, 5),
        "m_range": (4, 5),
        "description": "Best customers: bought recently, buy often, spend the most",
    },
    "Loyal Customers": {
        "r_range": (2, 5),
        "f_range": (3, 5),
        "m_range": (3, 5),
        "description": "Frequent buyers with solid spend across multiple visits",
    },
    "Potential Loyalists": {
        "r_range": (3, 5),
        "f_range": (1, 3),
        "m_range": (1, 3),
        "description": "Recent buyers who haven't yet reached loyalty thresholds",
    },
    "New Customers": {
        "r_range": (4, 5),
        "f_range": (1, 1),
        "m_range": (1, 5),
        "description": "Bought very recently but only once",
    },
    "Promising": {
        "r_range": (3, 4),
        "f_range": (1, 1),
        "m_range": (1, 5),
        "description": "Recent shoppers who haven't bought much yet",
    },
    "Need Attention": {
        "r_range": (2, 3),
        "f_range": (2, 3),
        "m_range": (2, 3),
        "description": "Above-average customers who are starting to slip",
    },
    "About to Sleep": {
        "r_range": (2, 3),
        "f_range": (1, 2),
        "m_range": (1, 2),
        "description": "Below-average recency and frequency—may lose them",
    },
    "At Risk": {
        "r_range": (1, 2),
        "f_range": (3, 5),
        "m_range": (3, 5),
        "description": "Were great customers but haven't purchased recently",
    },
    "Can't Lose Them": {
        "r_range": (1, 2),
        "f_range": (4, 5),
        "m_range": (4, 5),
        "description": "Top spenders who are going inactive—critical to retain",
    },
    "Hibernating": {
        "r_range": (1, 2),
        "f_range": (1, 2),
        "m_range": (1, 2),
        "description": "Low recency, frequency, and monetary—nearly lost",
    },
    "Lost": {
        "r_range": (1, 1),
        "f_range": (1, 1),
        "m_range": (1, 1),
        "description": "Lowest scores everywhere—inactive customers",
    },
}

VALUE_TIERS = [
    ("Platinum", 0.95),  # top 5%
    ("Gold", 0.80),  # next 15%
    ("Silver", 0.50),  # next 30%
    ("Bronze", 0.00),  # bottom 50%
]


class SegmentationEngine:
    """Stateless engine that computes customer segments given a database session."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # RFM Segmentation
    # ------------------------------------------------------------------
    async def run_rfm_segmentation(
        self,
        lookback_days: int = 365,
        num_quantiles: int = 5,
    ) -> dict[str, Any]:
        """Compute RFM scores for all active customers and persist segments."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)

        # Aggregate recency, frequency, monetary per customer
        stmt = (
            select(
                Transaction.customer_id,
                func.max(Transaction.transaction_date).label("last_purchase"),
                func.count(Transaction.id).label("frequency"),
                func.sum(Transaction.amount).label("monetary"),
            )
            .where(Transaction.transaction_date >= cutoff, Transaction.is_return == False)
            .group_by(Transaction.customer_id)
        )
        result = await self.db.execute(stmt)
        rows = result.all()

        if not rows:
            return {"segments_created": 0, "customers_assigned": 0, "segment_summary": []}

        now = datetime.now(timezone.utc)
        customer_metrics: list[dict[str, Any]] = []
        for row in rows:
            recency_days = (now - row.last_purchase.replace(tzinfo=timezone.utc)).days if row.last_purchase else lookback_days
            customer_metrics.append(
                {
                    "customer_id": row.customer_id,
                    "recency": recency_days,
                    "frequency": row.frequency,
                    "monetary": float(row.monetary or 0),
                }
            )

        # Quintile scoring
        customer_metrics = self._assign_quintile_scores(customer_metrics, num_quantiles)

        # Map to named segments
        segment_assignments = self._map_rfm_segments(customer_metrics)

        # Persist
        created, assigned = await self._persist_segments(
            segment_assignments, SegmentType.rfm
        )

        summary = self._build_summary(segment_assignments)
        return {
            "segments_created": created,
            "customers_assigned": assigned,
            "segment_summary": summary,
        }

    def _assign_quintile_scores(
        self, metrics: list[dict], num_q: int
    ) -> list[dict]:
        """Assign R, F, M quintile scores (1-num_q)."""
        n = len(metrics)
        if n == 0:
            return metrics

        # Recency: lower is better -> reverse rank
        metrics.sort(key=lambda m: m["recency"])
        for i, m in enumerate(metrics):
            m["r_score"] = num_q - int(i * num_q / n)
            m["r_score"] = max(1, min(num_q, m["r_score"]))

        # Frequency: higher is better
        metrics.sort(key=lambda m: m["frequency"])
        for i, m in enumerate(metrics):
            m["f_score"] = int(i * num_q / n) + 1
            m["f_score"] = max(1, min(num_q, m["f_score"]))

        # Monetary: higher is better
        metrics.sort(key=lambda m: m["monetary"])
        for i, m in enumerate(metrics):
            m["m_score"] = int(i * num_q / n) + 1
            m["m_score"] = max(1, min(num_q, m["m_score"]))

        return metrics

    def _map_rfm_segments(self, metrics: list[dict]) -> dict[str, list[dict]]:
        """Map each customer's RFM scores to a named segment."""
        assignments: dict[str, list[dict]] = defaultdict(list)

        for m in metrics:
            r, f, mv = m["r_score"], m["f_score"], m["m_score"]
            assigned = False
            for seg_name, criteria in RFM_SEGMENT_MAP.items():
                r_lo, r_hi = criteria["r_range"]
                f_lo, f_hi = criteria["f_range"]
                m_lo, m_hi = criteria["m_range"]
                if r_lo <= r <= r_hi and f_lo <= f <= f_hi and m_lo <= mv <= m_hi:
                    assignments[seg_name].append(m)
                    assigned = True
                    break
            if not assigned:
                assignments["Other"].append(m)

        return assignments

    # ------------------------------------------------------------------
    # Value Tier Segmentation
    # ------------------------------------------------------------------
    async def run_value_tier_segmentation(
        self, lookback_days: int = 365
    ) -> dict[str, Any]:
        """Classify customers into Platinum / Gold / Silver / Bronze tiers."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)

        stmt = (
            select(
                Transaction.customer_id,
                func.sum(Transaction.amount).label("total_spend"),
            )
            .where(Transaction.transaction_date >= cutoff, Transaction.is_return == False)
            .group_by(Transaction.customer_id)
            .order_by(func.sum(Transaction.amount).desc())
        )
        result = await self.db.execute(stmt)
        rows = result.all()

        if not rows:
            return {"segments_created": 0, "customers_assigned": 0, "segment_summary": []}

        n = len(rows)
        assignments: dict[str, list[dict]] = defaultdict(list)

        for idx, row in enumerate(rows):
            percentile = 1.0 - (idx / n)
            tier = "Bronze"
            for tier_name, threshold in VALUE_TIERS:
                if percentile >= threshold:
                    tier = tier_name
                    break
            assignments[tier].append(
                {"customer_id": row.customer_id, "total_spend": float(row.total_spend)}
            )

        created, assigned = await self._persist_segments(
            assignments, SegmentType.value_tier
        )
        summary = self._build_summary(assignments)
        return {
            "segments_created": created,
            "customers_assigned": assigned,
            "segment_summary": summary,
        }

    # ------------------------------------------------------------------
    # Behavioral Segmentation
    # ------------------------------------------------------------------
    async def run_behavioral_segmentation(
        self, lookback_days: int = 365
    ) -> dict[str, Any]:
        """Classify customers by purchase behavior patterns."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)

        # Get transaction data
        stmt = (
            select(
                Transaction.customer_id,
                func.count(Transaction.id).label("tx_count"),
                func.sum(Transaction.amount).label("total_spend"),
                func.sum(Transaction.discount_amount).label("total_discount"),
                func.max(Transaction.transaction_date).label("last_purchase"),
                func.min(Transaction.transaction_date).label("first_purchase"),
                func.count(func.distinct(Transaction.category)).label("category_count"),
            )
            .where(Transaction.transaction_date >= cutoff, Transaction.is_return == False)
            .group_by(Transaction.customer_id)
        )
        result = await self.db.execute(stmt)
        rows = result.all()

        if not rows:
            return {"segments_created": 0, "customers_assigned": 0, "segment_summary": []}

        now = datetime.now(timezone.utc)
        assignments: dict[str, list[dict]] = defaultdict(list)

        for row in rows:
            customer_data = {
                "customer_id": row.customer_id,
                "tx_count": row.tx_count,
                "total_spend": float(row.total_spend or 0),
                "total_discount": float(row.total_discount or 0),
            }

            discount_ratio = (
                float(row.total_discount or 0) / float(row.total_spend)
                if row.total_spend
                else 0
            )
            days_since_last = (
                (now - row.last_purchase.replace(tzinfo=timezone.utc)).days
                if row.last_purchase
                else lookback_days
            )
            tenure_days = (
                (now - row.first_purchase.replace(tzinfo=timezone.utc)).days
                if row.first_purchase
                else 0
            )

            if tenure_days < 30:
                assignments["New Customers"].append(customer_data)
            elif days_since_last > 180:
                assignments["Lapsed"].append(customer_data)
            elif discount_ratio > 0.3:
                assignments["Bargain Hunters"].append(customer_data)
            elif row.tx_count >= 6 and row.category_count <= 2:
                assignments["Brand Loyalists"].append(customer_data)
            elif self._is_seasonal(row.first_purchase, row.last_purchase, row.tx_count):
                assignments["Seasonal Shoppers"].append(customer_data)
            else:
                assignments["Regular"].append(customer_data)

        created, assigned = await self._persist_segments(
            assignments, SegmentType.behavioral
        )
        summary = self._build_summary(assignments)
        return {
            "segments_created": created,
            "customers_assigned": assigned,
            "segment_summary": summary,
        }

    def _is_seasonal(
        self, first: Optional[datetime], last: Optional[datetime], tx_count: int
    ) -> bool:
        """Heuristic: purchases clustered in certain months suggest seasonal behavior."""
        if not first or not last or tx_count < 2:
            return False
        span_days = max((last - first).days, 1)
        avg_gap = span_days / tx_count
        return avg_gap > 60  # average gap > 2 months hints at seasonal

    # ------------------------------------------------------------------
    # Cohort Analysis
    # ------------------------------------------------------------------
    async def run_cohort_analysis(
        self, cohort_period: str = "month", lookback_months: int = 12
    ) -> list[dict[str, Any]]:
        """Group customers by acquisition period and track retention + spend."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_months * 30)

        stmt = select(Customer).where(
            Customer.acquisition_date >= cutoff, Customer.is_active == True
        )
        result = await self.db.execute(stmt)
        customers = result.scalars().all()

        cohorts: dict[str, list[uuid.UUID]] = defaultdict(list)
        for c in customers:
            if c.acquisition_date:
                key = c.acquisition_date.strftime("%Y-%m")
                cohorts[key].append(c.id)

        cohort_results = []
        for cohort_key, cust_ids in sorted(cohorts.items()):
            tx_stmt = (
                select(
                    func.count(Transaction.id).label("tx_count"),
                    func.sum(Transaction.amount).label("total_spend"),
                    func.count(func.distinct(Transaction.customer_id)).label(
                        "active_customers"
                    ),
                )
                .where(
                    Transaction.customer_id.in_(cust_ids),
                    Transaction.is_return == False,
                )
            )
            tx_result = await self.db.execute(tx_stmt)
            tx_row = tx_result.one()

            total = len(cust_ids)
            active = tx_row.active_customers or 0
            retention_rate = active / total if total > 0 else 0

            cohort_results.append(
                {
                    "cohort": cohort_key,
                    "total_customers": total,
                    "active_customers": active,
                    "retention_rate": round(retention_rate, 4),
                    "total_transactions": tx_row.tx_count or 0,
                    "total_spend": round(float(tx_row.total_spend or 0), 2),
                    "avg_spend_per_customer": (
                        round(float(tx_row.total_spend or 0) / active, 2)
                        if active
                        else 0
                    ),
                }
            )

        return cohort_results

    # ------------------------------------------------------------------
    # Persistence helpers
    # ------------------------------------------------------------------
    async def _persist_segments(
        self,
        assignments: dict[str, list[dict]],
        seg_type: SegmentType,
    ) -> tuple[int, int]:
        """Create or update segment records and assign customers."""
        created = 0
        assigned = 0

        for seg_name, members in assignments.items():
            # Upsert segment
            result = await self.db.execute(
                select(Segment).where(
                    Segment.name == seg_name, Segment.segment_type == seg_type
                )
            )
            segment = result.scalar_one_or_none()

            if segment is None:
                segment = Segment(
                    name=seg_name,
                    segment_type=seg_type,
                    description=RFM_SEGMENT_MAP.get(seg_name, {}).get(
                        "description", f"{seg_type.value} segment: {seg_name}"
                    ),
                    customer_count=len(members),
                    is_active=True,
                )
                self.db.add(segment)
                await self.db.flush()
                created += 1
            else:
                segment.customer_count = len(members)

            # Assign customers
            for member in members:
                cid = member["customer_id"]
                existing = await self.db.execute(
                    select(SegmentMembership).where(
                        SegmentMembership.customer_id == cid,
                        SegmentMembership.segment_id == segment.id,
                    )
                )
                if existing.scalar_one_or_none() is None:
                    self.db.add(
                        SegmentMembership(
                            customer_id=cid,
                            segment_id=segment.id,
                            score=member.get("r_score", member.get("total_spend")),
                        )
                    )
                    assigned += 1

        await self.db.flush()
        return created, assigned

    def _build_summary(self, assignments: dict[str, list[dict]]) -> list[dict]:
        summary = []
        for name, members in sorted(assignments.items(), key=lambda x: -len(x[1])):
            summary.append(
                {
                    "segment": name,
                    "customer_count": len(members),
                    "avg_monetary": (
                        round(
                            sum(m.get("monetary", m.get("total_spend", 0)) for m in members)
                            / len(members),
                            2,
                        )
                        if members
                        else 0
                    ),
                }
            )
        return summary
