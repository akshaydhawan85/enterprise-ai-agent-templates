"""Customer sentiment analysis from reviews, support tickets, and social.

Computes NPS, CSAT, CES scores; extracts topics from feedback text;
tracks sentiment trends over time and detects deterioration.
"""

from __future__ import annotations

import re
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Interaction, InteractionType

# Keyword-based sentiment lexicon (simplified production systems use ML models)
POSITIVE_WORDS = {
    "great", "excellent", "amazing", "love", "wonderful", "fantastic",
    "perfect", "awesome", "outstanding", "satisfied", "happy", "pleased",
    "recommend", "best", "fast", "easy", "helpful", "friendly", "quality",
    "beautiful", "impressive", "reliable", "smooth", "convenient", "exceptional",
}
NEGATIVE_WORDS = {
    "terrible", "awful", "horrible", "hate", "worst", "poor", "bad",
    "disappointing", "frustrated", "angry", "broken", "slow", "expensive",
    "rude", "useless", "defective", "damaged", "refund", "complaint",
    "unacceptable", "delayed", "confusing", "difficult", "overpriced", "scam",
}

# Topic keyword mapping
TOPIC_KEYWORDS = {
    "shipping": {"shipping", "delivery", "shipped", "tracking", "arrived", "late", "delayed", "package"},
    "product_quality": {"quality", "defective", "broken", "durable", "material", "craftsmanship", "built"},
    "customer_service": {"service", "support", "agent", "representative", "helpful", "rude", "responsive"},
    "price": {"price", "expensive", "cheap", "overpriced", "value", "worth", "cost", "affordable"},
    "returns": {"return", "refund", "exchange", "warranty", "replacement", "policy"},
    "website_app": {"website", "app", "online", "checkout", "navigate", "interface", "login", "cart"},
}


class SentimentAnalyzer:
    """Analyze customer sentiment across multiple feedback channels."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Single Customer Sentiment
    # ------------------------------------------------------------------
    async def analyze_customer_sentiment(
        self, customer_id: uuid.UUID, lookback_days: int = 365
    ) -> dict[str, Any]:
        """Comprehensive sentiment profile for one customer."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)
        stmt = (
            select(Interaction)
            .where(
                Interaction.customer_id == customer_id,
                Interaction.occurred_at >= cutoff,
                Interaction.interaction_type.in_([
                    InteractionType.review,
                    InteractionType.support_ticket,
                    InteractionType.survey_response,
                    InteractionType.social_mention,
                ]),
            )
            .order_by(Interaction.occurred_at.desc())
        )
        result = await self.db.execute(stmt)
        interactions = result.scalars().all()

        if not interactions:
            return {
                "customer_id": str(customer_id),
                "overall_sentiment": "neutral",
                "sentiment_score": 0.0,
                "nps": None,
                "topics": [],
                "trend": "stable",
                "interaction_count": 0,
            }

        scores = []
        all_topics: list[str] = []
        nps_responses: list[int] = []

        for ix in interactions:
            text = ix.content or ""
            stored_sentiment = ix.sentiment_score

            if stored_sentiment is not None:
                score = stored_sentiment
            else:
                score = self._score_text(text)

            scores.append({"score": score, "date": ix.occurred_at})

            topics = self._extract_topics(text)
            all_topics.extend(topics)

            # Check for NPS in metadata
            meta = ix.metadata_ or {}
            if "nps_score" in meta:
                nps_responses.append(int(meta["nps_score"]))

        avg_score = sum(s["score"] for s in scores) / len(scores) if scores else 0
        sentiment_label = self._label_sentiment(avg_score)
        trend = self._detect_trend(scores)
        topic_counts = Counter(all_topics).most_common(10)

        nps = self._compute_nps(nps_responses) if nps_responses else None

        return {
            "customer_id": str(customer_id),
            "overall_sentiment": sentiment_label,
            "sentiment_score": round(avg_score, 4),
            "nps": nps,
            "topics": [{"topic": t, "count": c} for t, c in topic_counts],
            "trend": trend,
            "interaction_count": len(interactions),
            "recent_scores": [
                {"score": round(s["score"], 4), "date": s["date"].isoformat()}
                for s in scores[:10]
            ],
        }

    # ------------------------------------------------------------------
    # Portfolio Sentiment Summary
    # ------------------------------------------------------------------
    async def get_sentiment_summary(
        self, lookback_days: int = 90
    ) -> dict[str, Any]:
        """Aggregate sentiment metrics across all customers."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)

        stmt = (
            select(Interaction)
            .where(
                Interaction.occurred_at >= cutoff,
                Interaction.interaction_type.in_([
                    InteractionType.review,
                    InteractionType.support_ticket,
                    InteractionType.survey_response,
                    InteractionType.social_mention,
                ]),
            )
        )
        result = await self.db.execute(stmt)
        interactions = result.scalars().all()

        if not interactions:
            return {
                "total_feedback": 0,
                "avg_sentiment": 0,
                "nps": None,
                "csat": None,
                "ces": None,
                "sentiment_distribution": {},
                "top_topics": [],
                "deteriorating_customers": [],
            }

        customer_scores: dict[uuid.UUID, list[dict]] = defaultdict(list)
        all_topics: list[str] = []
        nps_responses: list[int] = []
        csat_responses: list[int] = []
        ces_responses: list[int] = []

        for ix in interactions:
            text = ix.content or ""
            score = ix.sentiment_score if ix.sentiment_score is not None else self._score_text(text)
            customer_scores[ix.customer_id].append(
                {"score": score, "date": ix.occurred_at}
            )
            all_topics.extend(self._extract_topics(text))

            meta = ix.metadata_ or {}
            if "nps_score" in meta:
                nps_responses.append(int(meta["nps_score"]))
            if "csat_score" in meta:
                csat_responses.append(int(meta["csat_score"]))
            if "ces_score" in meta:
                ces_responses.append(int(meta["ces_score"]))

        all_scores = [
            s["score"] for scores in customer_scores.values() for s in scores
        ]
        avg_sentiment = sum(all_scores) / len(all_scores) if all_scores else 0

        # Distribution
        positive = sum(1 for s in all_scores if s > 0.2)
        neutral = sum(1 for s in all_scores if -0.2 <= s <= 0.2)
        negative = sum(1 for s in all_scores if s < -0.2)

        # NPS, CSAT, CES
        nps = self._compute_nps(nps_responses) if nps_responses else None
        csat = self._compute_csat(csat_responses) if csat_responses else None
        ces = self._compute_ces(ces_responses) if ces_responses else None

        # Deteriorating customers
        deteriorating = []
        for cid, scores_list in customer_scores.items():
            if len(scores_list) >= 3:
                trend = self._detect_trend(scores_list)
                if trend == "declining":
                    deteriorating.append(
                        {
                            "customer_id": str(cid),
                            "latest_score": round(scores_list[0]["score"], 4),
                            "feedback_count": len(scores_list),
                        }
                    )

        deteriorating.sort(key=lambda x: x["latest_score"])
        topic_counts = Counter(all_topics).most_common(15)

        return {
            "total_feedback": len(interactions),
            "avg_sentiment": round(avg_sentiment, 4),
            "nps": nps,
            "csat": csat,
            "ces": ces,
            "sentiment_distribution": {
                "positive": positive,
                "neutral": neutral,
                "negative": negative,
            },
            "top_topics": [{"topic": t, "count": c} for t, c in topic_counts],
            "deteriorating_customers": deteriorating[:20],
        }

    # ------------------------------------------------------------------
    # Sentiment Trend Over Time
    # ------------------------------------------------------------------
    async def get_sentiment_trend(
        self,
        lookback_days: int = 180,
        bucket: str = "week",
    ) -> list[dict[str, Any]]:
        """Track sentiment over time in weekly or monthly buckets."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)

        stmt = (
            select(Interaction)
            .where(
                Interaction.occurred_at >= cutoff,
                Interaction.interaction_type.in_([
                    InteractionType.review,
                    InteractionType.support_ticket,
                    InteractionType.survey_response,
                    InteractionType.social_mention,
                ]),
            )
            .order_by(Interaction.occurred_at)
        )
        result = await self.db.execute(stmt)
        interactions = result.scalars().all()

        if not interactions:
            return []

        buckets: dict[str, list[float]] = defaultdict(list)
        for ix in interactions:
            score = ix.sentiment_score if ix.sentiment_score is not None else self._score_text(ix.content or "")
            if bucket == "month":
                key = ix.occurred_at.strftime("%Y-%m")
            else:
                iso = ix.occurred_at.isocalendar()
                key = f"{iso[0]}-W{iso[1]:02d}"
            buckets[key].append(score)

        trend = []
        for period, scores in sorted(buckets.items()):
            avg = sum(scores) / len(scores) if scores else 0
            trend.append(
                {
                    "period": period,
                    "avg_sentiment": round(avg, 4),
                    "feedback_count": len(scores),
                    "positive_pct": round(
                        sum(1 for s in scores if s > 0.2) / len(scores), 4
                    ),
                    "negative_pct": round(
                        sum(1 for s in scores if s < -0.2) / len(scores), 4
                    ),
                }
            )
        return trend

    # ------------------------------------------------------------------
    # Scoring helpers
    # ------------------------------------------------------------------
    def _score_text(self, text: str) -> float:
        """Keyword-based sentiment score between -1.0 and +1.0."""
        if not text:
            return 0.0
        words = set(re.findall(r"\b[a-z]+\b", text.lower()))
        pos = len(words & POSITIVE_WORDS)
        neg = len(words & NEGATIVE_WORDS)
        total = pos + neg
        if total == 0:
            return 0.0
        return (pos - neg) / total

    def _extract_topics(self, text: str) -> list[str]:
        """Identify feedback topics from text content."""
        if not text:
            return []
        words = set(re.findall(r"\b[a-z]+\b", text.lower()))
        found = []
        for topic, keywords in TOPIC_KEYWORDS.items():
            if words & keywords:
                found.append(topic)
        return found

    def _label_sentiment(self, score: float) -> str:
        if score > 0.3:
            return "positive"
        elif score > 0.1:
            return "slightly_positive"
        elif score > -0.1:
            return "neutral"
        elif score > -0.3:
            return "slightly_negative"
        return "negative"

    def _detect_trend(self, scores: list[dict]) -> str:
        """Detect sentiment trend from chronological scores."""
        if len(scores) < 3:
            return "insufficient_data"

        sorted_scores = sorted(scores, key=lambda s: s["date"])
        half = len(sorted_scores) // 2
        early_avg = sum(s["score"] for s in sorted_scores[:half]) / half
        late_avg = sum(s["score"] for s in sorted_scores[half:]) / (len(sorted_scores) - half)

        diff = late_avg - early_avg
        if diff > 0.15:
            return "improving"
        elif diff < -0.15:
            return "declining"
        return "stable"

    # ------------------------------------------------------------------
    # NPS / CSAT / CES computations
    # ------------------------------------------------------------------
    def _compute_nps(self, responses: list[int]) -> dict[str, Any]:
        """NPS = %Promoters - %Detractors (scale 0-10)."""
        if not responses:
            return {"score": 0, "promoters": 0, "passives": 0, "detractors": 0}
        n = len(responses)
        promoters = sum(1 for r in responses if r >= 9)
        detractors = sum(1 for r in responses if r <= 6)
        passives = n - promoters - detractors
        nps_score = round((promoters - detractors) / n * 100, 1)
        return {
            "score": nps_score,
            "promoters": promoters,
            "passives": passives,
            "detractors": detractors,
            "total_responses": n,
        }

    def _compute_csat(self, responses: list[int]) -> dict[str, Any]:
        """CSAT = % satisfied (4-5 on 5-point scale)."""
        if not responses:
            return {"score": 0, "total_responses": 0}
        satisfied = sum(1 for r in responses if r >= 4)
        return {
            "score": round(satisfied / len(responses) * 100, 1),
            "total_responses": len(responses),
        }

    def _compute_ces(self, responses: list[int]) -> dict[str, Any]:
        """CES = average score (1-7 scale, lower = easier)."""
        if not responses:
            return {"score": 0, "total_responses": 0}
        return {
            "score": round(sum(responses) / len(responses), 2),
            "total_responses": len(responses),
        }
