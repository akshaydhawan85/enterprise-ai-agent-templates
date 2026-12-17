"""Churn risk scoring: recency decay, engagement decline, RFM shift, risk factors.

Produces a churn score 0-100 for each customer with multiple time horizons
(30-day, 90-day, 12-month) and win-back probability estimation.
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
    InteractionType,
    Prediction,
    PredictionType,
    Transaction,
)

# Exponential decay constant: median "alive" at ~60 days of inactivity
LAMBDA_RECENCY = 0.0115
# Weights for composite churn score
WEIGHT_RECENCY = 0.35
WEIGHT_ENGAGEMENT = 0.25
WEIGHT_TRANSACTION_TREND = 0.20
WEIGHT_RISK_FACTORS = 0.20


class ChurnPredictor:
    """Predict customer churn risk using a weighted multi-signal model."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    async def predict_churn(
        self,
        customer_ids: Optional[list[uuid.UUID]] = None,
        horizon_days: int = 90,
        model_version: str = "v1",
    ) -> list[dict[str, Any]]:
        """Score churn risk for the specified customers (or all)."""
        profiles = await self._build_churn_profiles(customer_ids)
        if not profiles:
            return []

        results: list[dict[str, Any]] = []
        for p in profiles:
            score, drivers, details = self._score_churn(p, horizon_days)

            prediction = Prediction(
                customer_id=p["customer_id"],
                prediction_type=PredictionType.churn,
                score=round(score, 2),
                confidence=round(details.get("confidence", 0.5), 4),
                horizon_days=horizon_days,
                model_version=model_version,
                details=details,
            )
            self.db.add(prediction)

            results.append(
                {
                    "customer_id": str(p["customer_id"]),
                    "churn_score": round(score, 2),
                    "risk_level": self._risk_level(score),
                    "drivers": drivers,
                    "win_back_probability": round(
                        self._win_back_probability(p["recency_days"]), 4
                    ),
                    "details": details,
                }
            )

        await self.db.flush()
        return results

    async def get_churn_summary(self) -> dict[str, Any]:
        """Portfolio-level churn risk summary."""
        stmt = (
            select(Prediction)
            .where(Prediction.prediction_type == PredictionType.churn)
            .order_by(Prediction.created_at.desc())
        )
        result = await self.db.execute(stmt)
        predictions = result.scalars().all()

        # Deduplicate: latest per customer
        seen: dict[uuid.UUID, Prediction] = {}
        for p in predictions:
            if p.customer_id not in seen:
                seen[p.customer_id] = p

        scores = [p.score for p in seen.values()]
        if not scores:
            return {
                "total_at_risk": 0,
                "avg_churn_score": 0,
                "risk_distribution": {},
                "top_at_risk": [],
                "churn_drivers": [],
            }

        high = sum(1 for s in scores if s >= 70)
        medium = sum(1 for s in scores if 40 <= s < 70)
        low = sum(1 for s in scores if s < 40)

        sorted_preds = sorted(seen.values(), key=lambda p: p.score, reverse=True)
        top_at_risk = [
            {
                "customer_id": str(p.customer_id),
                "churn_score": round(p.score, 2),
                "risk_level": self._risk_level(p.score),
                "drivers": (p.details or {}).get("drivers", []),
            }
            for p in sorted_preds[:20]
        ]

        # Aggregate driver frequency across all predictions
        driver_counts: dict[str, int] = defaultdict(int)
        for p in seen.values():
            for d in (p.details or {}).get("drivers", []):
                driver_counts[d] += 1
        churn_drivers = [
            {"driver": d, "count": c}
            for d, c in sorted(driver_counts.items(), key=lambda x: -x[1])[:10]
        ]

        return {
            "total_at_risk": high + medium,
            "avg_churn_score": round(sum(scores) / len(scores), 2),
            "risk_distribution": {"high": high, "medium": medium, "low": low},
            "top_at_risk": top_at_risk,
            "churn_drivers": churn_drivers,
        }

    # ------------------------------------------------------------------
    # Scoring
    # ------------------------------------------------------------------
    def _score_churn(
        self, p: dict[str, Any], horizon_days: int
    ) -> tuple[float, list[str], dict]:
        """Compute composite churn score 0-100 and identify drivers."""
        recency_score = self._recency_decay_score(p["recency_days"])
        engagement_score = self._engagement_score(p)
        trend_score = self._transaction_trend_score(p)
        risk_score = self._risk_factor_score(p)

        composite = (
            WEIGHT_RECENCY * recency_score
            + WEIGHT_ENGAGEMENT * engagement_score
            + WEIGHT_TRANSACTION_TREND * trend_score
            + WEIGHT_RISK_FACTORS * risk_score
        )

        # Scale horizon: shorter horizon = higher precision needed
        if horizon_days <= 30:
            composite = composite * 1.15  # 30-day churn amplified
        elif horizon_days >= 365:
            composite = composite * 0.90  # 12-month is broader

        composite = min(max(composite, 0), 100)

        # Identify drivers
        drivers: list[str] = []
        if recency_score > 60:
            drivers.append("high_inactivity_period")
        if engagement_score > 50:
            drivers.append("declining_engagement")
        if trend_score > 50:
            drivers.append("decreasing_purchase_frequency")
        if p.get("avg_basket_trend", 0) < -0.1:
            drivers.append("shrinking_basket_size")
        if p.get("complaint_count", 0) > 0:
            drivers.append("customer_complaints")
        if p.get("return_rate", 0) > 0.3:
            drivers.append("high_return_rate")
        if p.get("category_concentration_decline", False):
            drivers.append("fewer_categories_purchased")

        confidence = min(
            0.3 + 0.3 * min(p["total_transactions"] / 10, 1)
            + 0.2 * min(p["engagement_count"] / 5, 1)
            + 0.2 * min(p["observation_days"] / 365, 1),
            1.0,
        )

        details = {
            "recency_component": round(recency_score, 2),
            "engagement_component": round(engagement_score, 2),
            "trend_component": round(trend_score, 2),
            "risk_factor_component": round(risk_score, 2),
            "horizon_days": horizon_days,
            "confidence": round(confidence, 4),
            "drivers": drivers,
            "recency_days": p["recency_days"],
            "total_transactions": p["total_transactions"],
        }
        return composite, drivers, details

    def _recency_decay_score(self, days_since_last: int) -> float:
        """Exponential decay: P(churned) increases with inactivity."""
        p_inactive = 1 - math.exp(-LAMBDA_RECENCY * days_since_last)
        return p_inactive * 100

    def _engagement_score(self, p: dict[str, Any]) -> float:
        """Score based on declining engagement signals."""
        recent_eng = p.get("recent_engagement", 0)
        prior_eng = p.get("prior_engagement", 0)

        if prior_eng == 0:
            return 30.0  # no baseline -> moderate risk

        decline_ratio = 1 - (recent_eng / prior_eng) if prior_eng > 0 else 0
        return max(0, min(decline_ratio * 100, 100))

    def _transaction_trend_score(self, p: dict[str, Any]) -> float:
        """Score based on declining purchase frequency and value."""
        recent_freq = p.get("recent_tx_count", 0)
        prior_freq = p.get("prior_tx_count", 0)

        if prior_freq == 0:
            return 40.0

        freq_decline = 1 - (recent_freq / prior_freq) if prior_freq > 0 else 0
        return max(0, min(freq_decline * 100, 100))

    def _risk_factor_score(self, p: dict[str, Any]) -> float:
        """Score based on specific risk indicators."""
        score = 0.0
        if p.get("complaint_count", 0) > 0:
            score += min(p["complaint_count"] * 15, 40)
        if p.get("return_rate", 0) > 0.2:
            score += 20
        if p.get("avg_basket_trend", 0) < -0.15:
            score += 20
        if p.get("category_concentration_decline", False):
            score += 15
        if p.get("payment_issues", 0) > 0:
            score += 15
        return min(score, 100)

    # ------------------------------------------------------------------
    # Win-back probability
    # ------------------------------------------------------------------
    def _win_back_probability(self, recency_days: int) -> float:
        """Probability of re-engagement decreases with time since last contact."""
        if recency_days <= 30:
            return 0.75
        elif recency_days <= 90:
            return 0.55
        elif recency_days <= 180:
            return 0.35
        elif recency_days <= 365:
            return 0.15
        else:
            return 0.05

    def _risk_level(self, score: float) -> str:
        if score >= 70:
            return "high"
        elif score >= 40:
            return "medium"
        return "low"

    # ------------------------------------------------------------------
    # Data fetching
    # ------------------------------------------------------------------
    async def _build_churn_profiles(
        self, customer_ids: Optional[list[uuid.UUID]]
    ) -> list[dict[str, Any]]:
        """Build churn feature profiles for each customer."""
        now = datetime.now(timezone.utc)
        recent_cutoff = now - timedelta(days=90)
        prior_cutoff = now - timedelta(days=180)

        # Transaction aggregates
        tx_stmt = (
            select(
                Transaction.customer_id,
                func.count(Transaction.id).label("total_tx"),
                func.max(Transaction.transaction_date).label("last_purchase"),
                func.min(Transaction.transaction_date).label("first_purchase"),
                func.avg(Transaction.amount).label("avg_amount"),
                func.sum(
                    func.cast(Transaction.is_return, Integer := None)
                ).label("return_count"),
            )
            .group_by(Transaction.customer_id)
        )
        if customer_ids:
            tx_stmt = tx_stmt.where(Transaction.customer_id.in_(customer_ids))

        # Use raw SQL approach for the cast
        tx_stmt = (
            select(
                Transaction.customer_id,
                func.count(Transaction.id).label("total_tx"),
                func.max(Transaction.transaction_date).label("last_purchase"),
                func.min(Transaction.transaction_date).label("first_purchase"),
                func.avg(Transaction.amount).label("avg_amount"),
            )
            .group_by(Transaction.customer_id)
        )
        if customer_ids:
            tx_stmt = tx_stmt.where(Transaction.customer_id.in_(customer_ids))

        tx_result = await self.db.execute(tx_stmt)
        tx_rows = {r.customer_id: r for r in tx_result.all()}

        # Recent vs prior transaction counts
        recent_tx_stmt = (
            select(
                Transaction.customer_id,
                func.count(Transaction.id).label("recent_count"),
            )
            .where(Transaction.transaction_date >= recent_cutoff)
            .group_by(Transaction.customer_id)
        )
        if customer_ids:
            recent_tx_stmt = recent_tx_stmt.where(
                Transaction.customer_id.in_(customer_ids)
            )
        recent_result = await self.db.execute(recent_tx_stmt)
        recent_tx = {r.customer_id: r.recent_count for r in recent_result.all()}

        prior_tx_stmt = (
            select(
                Transaction.customer_id,
                func.count(Transaction.id).label("prior_count"),
            )
            .where(
                Transaction.transaction_date >= prior_cutoff,
                Transaction.transaction_date < recent_cutoff,
            )
            .group_by(Transaction.customer_id)
        )
        if customer_ids:
            prior_tx_stmt = prior_tx_stmt.where(
                Transaction.customer_id.in_(customer_ids)
            )
        prior_result = await self.db.execute(prior_tx_stmt)
        prior_tx = {r.customer_id: r.prior_count for r in prior_result.all()}

        # Engagement counts (interactions)
        eng_stmt = (
            select(
                Interaction.customer_id,
                func.count(Interaction.id).label("total_eng"),
            )
            .group_by(Interaction.customer_id)
        )
        if customer_ids:
            eng_stmt = eng_stmt.where(Interaction.customer_id.in_(customer_ids))
        eng_result = await self.db.execute(eng_stmt)
        eng_map = {r.customer_id: r.total_eng for r in eng_result.all()}

        # Recent engagement
        recent_eng_stmt = (
            select(
                Interaction.customer_id,
                func.count(Interaction.id).label("recent_eng"),
            )
            .where(Interaction.occurred_at >= recent_cutoff)
            .group_by(Interaction.customer_id)
        )
        if customer_ids:
            recent_eng_stmt = recent_eng_stmt.where(
                Interaction.customer_id.in_(customer_ids)
            )
        recent_eng_result = await self.db.execute(recent_eng_stmt)
        recent_eng = {r.customer_id: r.recent_eng for r in recent_eng_result.all()}

        prior_eng_stmt = (
            select(
                Interaction.customer_id,
                func.count(Interaction.id).label("prior_eng"),
            )
            .where(
                Interaction.occurred_at >= prior_cutoff,
                Interaction.occurred_at < recent_cutoff,
            )
            .group_by(Interaction.customer_id)
        )
        if customer_ids:
            prior_eng_stmt = prior_eng_stmt.where(
                Interaction.customer_id.in_(customer_ids)
            )
        prior_eng_result = await self.db.execute(prior_eng_stmt)
        prior_eng = {r.customer_id: r.prior_eng for r in prior_eng_result.all()}

        # Complaint counts
        complaint_stmt = (
            select(
                Interaction.customer_id,
                func.count(Interaction.id).label("complaints"),
            )
            .where(Interaction.interaction_type == InteractionType.support_ticket)
            .group_by(Interaction.customer_id)
        )
        if customer_ids:
            complaint_stmt = complaint_stmt.where(
                Interaction.customer_id.in_(customer_ids)
            )
        complaint_result = await self.db.execute(complaint_stmt)
        complaints = {r.customer_id: r.complaints for r in complaint_result.all()}

        # Build profiles
        profiles: list[dict[str, Any]] = []
        for cid, tx in tx_rows.items():
            last_dt = tx.last_purchase
            if last_dt and last_dt.tzinfo is None:
                last_dt = last_dt.replace(tzinfo=timezone.utc)
            first_dt = tx.first_purchase
            if first_dt and first_dt.tzinfo is None:
                first_dt = first_dt.replace(tzinfo=timezone.utc)

            recency = (now - last_dt).days if last_dt else 999
            obs_days = (now - first_dt).days if first_dt else 1

            profiles.append(
                {
                    "customer_id": cid,
                    "recency_days": recency,
                    "observation_days": max(obs_days, 1),
                    "total_transactions": tx.total_tx,
                    "avg_amount": float(tx.avg_amount or 0),
                    "recent_tx_count": recent_tx.get(cid, 0),
                    "prior_tx_count": prior_tx.get(cid, 0),
                    "engagement_count": eng_map.get(cid, 0),
                    "recent_engagement": recent_eng.get(cid, 0),
                    "prior_engagement": prior_eng.get(cid, 0),
                    "complaint_count": complaints.get(cid, 0),
                    "return_rate": 0.0,
                    "avg_basket_trend": 0.0,
                    "category_concentration_decline": False,
                    "payment_issues": 0,
                }
            )

        return profiles
