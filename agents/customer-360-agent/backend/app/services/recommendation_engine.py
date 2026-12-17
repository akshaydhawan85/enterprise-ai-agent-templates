"""Next-best-action, product recommendations, and channel preference engine.

Implements collaborative filtering concepts, market basket association rules,
channel optimization, timing optimization, and offer personalization.
"""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    CampaignTarget,
    Customer,
    Interaction,
    InteractionType,
    Prediction,
    PredictionType,
    Transaction,
)

# Action type priorities
ACTION_TYPES = {
    "retain": {"priority": 1, "description": "Save offer to prevent churn"},
    "grow": {"priority": 2, "description": "Upsell or cross-sell opportunity"},
    "engage": {"priority": 3, "description": "Content or offer to re-engage"},
    "buy": {"priority": 4, "description": "Product recommendation"},
}


class RecommendationEngine:
    """Generate next-best-actions and product recommendations."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Next-Best-Action
    # ------------------------------------------------------------------
    async def get_next_best_action(
        self, customer_id: uuid.UUID
    ) -> dict[str, Any]:
        """Determine the single best action for a specific customer."""
        profile = await self._build_recommendation_profile(customer_id)
        if not profile:
            return {"customer_id": str(customer_id), "action": None, "reason": "No data"}

        actions = self._generate_actions(profile)
        if not actions:
            return {
                "customer_id": str(customer_id),
                "action": "engage",
                "offer": "Welcome back email",
                "channel": "email",
                "reason": "Default engagement action",
            }

        best = actions[0]
        return {
            "customer_id": str(customer_id),
            **best,
        }

    async def get_recommendations_batch(
        self, customer_ids: Optional[list[uuid.UUID]] = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        """Generate recommendations for multiple customers."""
        if customer_ids is None:
            stmt = select(Customer.id).where(Customer.is_active == True).limit(limit)
            result = await self.db.execute(stmt)
            customer_ids = [r[0] for r in result.all()]

        results = []
        for cid in customer_ids[:limit]:
            rec = await self.get_next_best_action(cid)
            results.append(rec)
        return results

    # ------------------------------------------------------------------
    # Product Recommendations (Collaborative Filtering Concepts)
    # ------------------------------------------------------------------
    async def get_product_recommendations(
        self, customer_id: uuid.UUID, max_items: int = 5
    ) -> list[dict[str, Any]]:
        """Recommend products based on co-purchase patterns."""
        # Get this customer's purchased categories
        stmt = (
            select(Transaction.category)
            .where(
                Transaction.customer_id == customer_id,
                Transaction.is_return == False,
                Transaction.category.isnot(None),
            )
            .distinct()
        )
        result = await self.db.execute(stmt)
        customer_categories = {r[0] for r in result.all()}

        if not customer_categories:
            return await self._popular_products(max_items)

        # Find customers who bought the same categories
        similar_stmt = (
            select(Transaction.customer_id)
            .where(
                Transaction.category.in_(customer_categories),
                Transaction.customer_id != customer_id,
                Transaction.is_return == False,
            )
            .distinct()
            .limit(500)
        )
        similar_result = await self.db.execute(similar_stmt)
        similar_ids = [r[0] for r in similar_result.all()]

        if not similar_ids:
            return await self._popular_products(max_items)

        # Find categories those similar customers bought that this customer hasn't
        reco_stmt = (
            select(
                Transaction.category,
                func.count(func.distinct(Transaction.customer_id)).label("buyer_count"),
                func.avg(Transaction.amount).label("avg_price"),
            )
            .where(
                Transaction.customer_id.in_(similar_ids),
                Transaction.category.notin_(customer_categories),
                Transaction.is_return == False,
                Transaction.category.isnot(None),
            )
            .group_by(Transaction.category)
            .order_by(func.count(func.distinct(Transaction.customer_id)).desc())
            .limit(max_items)
        )
        reco_result = await self.db.execute(reco_stmt)
        recommendations = []
        for row in reco_result.all():
            # Confidence = fraction of similar customers who bought this
            confidence = row.buyer_count / len(similar_ids) if similar_ids else 0
            recommendations.append(
                {
                    "category": row.category,
                    "confidence": round(confidence, 4),
                    "avg_price": round(float(row.avg_price or 0), 2),
                    "similar_buyers": row.buyer_count,
                    "method": "collaborative_filtering",
                }
            )

        return recommendations or await self._popular_products(max_items)

    async def _popular_products(self, max_items: int) -> list[dict[str, Any]]:
        """Fallback: recommend most popular categories."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=90)
        stmt = (
            select(
                Transaction.category,
                func.count(Transaction.id).label("purchase_count"),
                func.avg(Transaction.amount).label("avg_price"),
            )
            .where(
                Transaction.transaction_date >= cutoff,
                Transaction.is_return == False,
                Transaction.category.isnot(None),
            )
            .group_by(Transaction.category)
            .order_by(func.count(Transaction.id).desc())
            .limit(max_items)
        )
        result = await self.db.execute(stmt)
        return [
            {
                "category": r.category,
                "confidence": 0.3,
                "avg_price": round(float(r.avg_price or 0), 2),
                "purchase_count": r.purchase_count,
                "method": "popularity",
            }
            for r in result.all()
        ]

    # ------------------------------------------------------------------
    # Market Basket Rules
    # ------------------------------------------------------------------
    async def get_basket_rules(
        self,
        min_support: float = 0.01,
        min_confidence: float = 0.3,
        min_lift: float = 1.0,
        lookback_days: int = 365,
    ) -> list[dict[str, Any]]:
        """Compute association rules based on co-purchase frequency."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)

        # Get per-customer category sets
        stmt = (
            select(Transaction.customer_id, Transaction.category)
            .where(
                Transaction.transaction_date >= cutoff,
                Transaction.is_return == False,
                Transaction.category.isnot(None),
            )
        )
        result = await self.db.execute(stmt)
        rows = result.all()

        customer_baskets: dict[uuid.UUID, set[str]] = defaultdict(set)
        for row in rows:
            customer_baskets[row.customer_id].add(row.category)

        total_baskets = len(customer_baskets)
        if total_baskets == 0:
            return []

        # Count individual and pair frequencies
        item_counts: Counter = Counter()
        pair_counts: Counter = Counter()
        for basket in customer_baskets.values():
            items = sorted(basket)
            for item in items:
                item_counts[item] += 1
            for i in range(len(items)):
                for j in range(i + 1, len(items)):
                    pair_counts[(items[i], items[j])] += 1

        # Generate rules
        rules: list[dict[str, Any]] = []
        for (a, b), pair_count in pair_counts.items():
            support = pair_count / total_baskets
            if support < min_support:
                continue

            conf_a_to_b = pair_count / item_counts[a] if item_counts[a] > 0 else 0
            conf_b_to_a = pair_count / item_counts[b] if item_counts[b] > 0 else 0
            expected = (item_counts[a] / total_baskets) * (item_counts[b] / total_baskets)
            lift = support / expected if expected > 0 else 0

            if lift < min_lift:
                continue

            if conf_a_to_b >= min_confidence:
                rules.append(
                    {
                        "antecedent": a,
                        "consequent": b,
                        "support": round(support, 4),
                        "confidence": round(conf_a_to_b, 4),
                        "lift": round(lift, 4),
                    }
                )
            if conf_b_to_a >= min_confidence:
                rules.append(
                    {
                        "antecedent": b,
                        "consequent": a,
                        "support": round(support, 4),
                        "confidence": round(conf_b_to_a, 4),
                        "lift": round(lift, 4),
                    }
                )

        rules.sort(key=lambda r: r["lift"], reverse=True)
        return rules[:50]

    # ------------------------------------------------------------------
    # Channel Preference
    # ------------------------------------------------------------------
    async def get_channel_preference(
        self, customer_id: uuid.UUID
    ) -> dict[str, Any]:
        """Determine best communication channel based on past response rates."""
        stmt = (
            select(CampaignTarget)
            .join(CampaignTarget.campaign)
            .where(CampaignTarget.customer_id == customer_id)
        )
        result = await self.db.execute(stmt)
        targets = result.scalars().all()

        channel_stats: dict[str, dict[str, int]] = defaultdict(
            lambda: {"sent": 0, "opened": 0, "clicked": 0, "converted": 0}
        )

        for t in targets:
            ch = t.campaign.channel.value if t.campaign else "email"
            channel_stats[ch]["sent"] += 1
            if t.opened_at:
                channel_stats[ch]["opened"] += 1
            if t.clicked_at:
                channel_stats[ch]["clicked"] += 1
            if t.converted_at:
                channel_stats[ch]["converted"] += 1

        if not channel_stats:
            return {
                "customer_id": str(customer_id),
                "preferred_channel": "email",
                "channels": {},
                "reason": "No campaign history; defaulting to email",
            }

        scored: list[tuple[str, float]] = []
        channel_details = {}
        for ch, stats in channel_stats.items():
            sent = max(stats["sent"], 1)
            open_rate = stats["opened"] / sent
            click_rate = stats["clicked"] / sent
            conv_rate = stats["converted"] / sent
            score = open_rate * 0.3 + click_rate * 0.3 + conv_rate * 0.4
            scored.append((ch, score))
            channel_details[ch] = {
                "open_rate": round(open_rate, 4),
                "click_rate": round(click_rate, 4),
                "conversion_rate": round(conv_rate, 4),
                "score": round(score, 4),
                "total_contacts": sent,
            }

        scored.sort(key=lambda x: x[1], reverse=True)
        return {
            "customer_id": str(customer_id),
            "preferred_channel": scored[0][0],
            "channels": channel_details,
        }

    # ------------------------------------------------------------------
    # Timing Optimization
    # ------------------------------------------------------------------
    async def get_best_contact_time(
        self, customer_id: uuid.UUID
    ) -> dict[str, Any]:
        """Determine optimal day-of-week and time-of-day for engagement."""
        stmt = (
            select(Interaction)
            .where(
                Interaction.customer_id == customer_id,
                Interaction.interaction_type.in_([
                    InteractionType.email_open,
                    InteractionType.email_click,
                    InteractionType.website_visit,
                    InteractionType.app_session,
                ]),
            )
            .order_by(Interaction.occurred_at.desc())
            .limit(100)
        )
        result = await self.db.execute(stmt)
        interactions = result.scalars().all()

        if not interactions:
            return {
                "customer_id": str(customer_id),
                "best_day": "Tuesday",
                "best_hour": 10,
                "reason": "Default timing (no interaction history)",
            }

        day_counts: Counter = Counter()
        hour_counts: Counter = Counter()
        for i in interactions:
            if i.occurred_at:
                day_counts[i.occurred_at.strftime("%A")] += 1
                hour_counts[i.occurred_at.hour] += 1

        best_day = day_counts.most_common(1)[0][0] if day_counts else "Tuesday"
        best_hour = hour_counts.most_common(1)[0][0] if hour_counts else 10

        return {
            "customer_id": str(customer_id),
            "best_day": best_day,
            "best_hour": best_hour,
            "day_distribution": dict(day_counts),
            "hour_distribution": dict(hour_counts),
        }

    # ------------------------------------------------------------------
    # Internal: Action Generation
    # ------------------------------------------------------------------
    def _generate_actions(self, profile: dict[str, Any]) -> list[dict[str, Any]]:
        """Generate prioritized actions for a customer profile."""
        actions: list[dict[str, Any]] = []
        churn_score = profile.get("churn_score", 0)
        clv = profile.get("clv", 0)
        recency = profile.get("recency_days", 0)
        purchase_freq = profile.get("purchase_frequency", 0)

        # Retention action for high churn risk
        if churn_score >= 60:
            discount_depth = 20 if churn_score >= 80 else 15
            actions.append(
                {
                    "action": "retain",
                    "priority": 1,
                    "offer": f"{discount_depth}% off next purchase",
                    "channel": profile.get("preferred_channel", "email"),
                    "reason": f"High churn risk ({churn_score}). Retention offer recommended.",
                    "expected_impact": round(clv * 0.3, 2),
                }
            )

        # Upsell/cross-sell for loyal customers
        if purchase_freq >= 4 and churn_score < 40:
            actions.append(
                {
                    "action": "grow",
                    "priority": 2,
                    "offer": "Premium tier upgrade or bundle deal",
                    "channel": profile.get("preferred_channel", "email"),
                    "reason": "Loyal customer with growth potential.",
                    "expected_impact": round(clv * 0.15, 2),
                }
            )

        # Re-engagement for lapsing customers
        if 30 < recency < 120 and churn_score < 60:
            actions.append(
                {
                    "action": "engage",
                    "priority": 3,
                    "offer": "Personalized content or new arrivals alert",
                    "channel": profile.get("preferred_channel", "email"),
                    "reason": f"No purchase in {recency} days. Re-engagement needed.",
                    "expected_impact": round(clv * 0.1, 2),
                }
            )

        # Product recommendation for active customers
        if recency <= 30 and purchase_freq >= 2:
            actions.append(
                {
                    "action": "buy",
                    "priority": 4,
                    "offer": "Recommended products based on purchase history",
                    "channel": profile.get("preferred_channel", "email"),
                    "reason": "Active buyer; cross-sell opportunity.",
                    "expected_impact": round(clv * 0.05, 2),
                }
            )

        actions.sort(key=lambda a: a["priority"])
        return actions

    async def _build_recommendation_profile(
        self, customer_id: uuid.UUID
    ) -> Optional[dict[str, Any]]:
        """Build a lightweight profile for recommendation generation."""
        now = datetime.now(timezone.utc)

        tx_stmt = (
            select(
                func.count(Transaction.id).label("tx_count"),
                func.sum(Transaction.amount).label("total_spend"),
                func.max(Transaction.transaction_date).label("last_purchase"),
            )
            .where(
                Transaction.customer_id == customer_id,
                Transaction.is_return == False,
            )
        )
        tx_result = await self.db.execute(tx_stmt)
        tx_row = tx_result.one()

        if tx_row.tx_count == 0:
            return None

        last_dt = tx_row.last_purchase
        if last_dt and last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=timezone.utc)
        recency = (now - last_dt).days if last_dt else 999

        # Get latest predictions
        churn_stmt = (
            select(Prediction.score)
            .where(
                Prediction.customer_id == customer_id,
                Prediction.prediction_type == PredictionType.churn,
            )
            .order_by(Prediction.created_at.desc())
            .limit(1)
        )
        churn_result = await self.db.execute(churn_stmt)
        churn_row = churn_result.scalar_one_or_none()

        clv_stmt = (
            select(Prediction.score)
            .where(
                Prediction.customer_id == customer_id,
                Prediction.prediction_type == PredictionType.clv,
            )
            .order_by(Prediction.created_at.desc())
            .limit(1)
        )
        clv_result = await self.db.execute(clv_stmt)
        clv_row = clv_result.scalar_one_or_none()

        return {
            "customer_id": customer_id,
            "purchase_frequency": tx_row.tx_count,
            "total_spend": float(tx_row.total_spend or 0),
            "recency_days": recency,
            "churn_score": churn_row or 30,
            "clv": clv_row or float(tx_row.total_spend or 0),
            "preferred_channel": "email",
        }
