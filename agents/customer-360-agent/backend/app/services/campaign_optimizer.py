"""Campaign targeting, A/B allocation, ROI estimation, and uplift modeling.

Provides audience selection, control/treatment splitting, sample size
calculation, attribution models, frequency capping, and suppression rules.
"""

from __future__ import annotations

import math
import random
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Campaign,
    CampaignStatus,
    CampaignTarget,
    Customer,
    Interaction,
    InteractionType,
    Prediction,
    PredictionType,
    Segment,
    SegmentMembership,
    Transaction,
)


class CampaignOptimizer:
    """Optimize campaign targeting, testing, and measurement."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Audience Targeting
    # ------------------------------------------------------------------
    async def build_target_audience(
        self,
        campaign_id: uuid.UUID,
        segment_id: Optional[uuid.UUID] = None,
        min_clv: Optional[float] = None,
        max_churn_score: Optional[float] = None,
        min_churn_score: Optional[float] = None,
        exclude_recent_purchasers_days: int = 0,
        exclude_recent_contacts_days: int = 7,
        max_audience_size: int = 10000,
    ) -> dict[str, Any]:
        """Select audience using segment membership, propensity scores, exclusion rules."""
        campaign_result = await self.db.execute(
            select(Campaign).where(Campaign.id == campaign_id)
        )
        campaign = campaign_result.scalar_one_or_none()
        if not campaign:
            return {"error": "Campaign not found"}

        # Base audience: segment members or all active customers
        if segment_id:
            base_stmt = (
                select(SegmentMembership.customer_id)
                .where(SegmentMembership.segment_id == segment_id)
            )
        else:
            base_stmt = select(Customer.id).where(Customer.is_active == True)

        base_result = await self.db.execute(base_stmt)
        candidate_ids = {r[0] for r in base_result.all()}

        # Filter by CLV threshold
        if min_clv is not None:
            clv_stmt = (
                select(Prediction.customer_id)
                .where(
                    Prediction.prediction_type == PredictionType.clv,
                    Prediction.score >= min_clv,
                    Prediction.customer_id.in_(candidate_ids),
                )
                .distinct()
            )
            clv_result = await self.db.execute(clv_stmt)
            clv_ids = {r[0] for r in clv_result.all()}
            candidate_ids &= clv_ids

        # Filter by churn score range
        if min_churn_score is not None or max_churn_score is not None:
            churn_stmt = select(Prediction.customer_id).where(
                Prediction.prediction_type == PredictionType.churn,
                Prediction.customer_id.in_(candidate_ids),
            )
            if min_churn_score is not None:
                churn_stmt = churn_stmt.where(Prediction.score >= min_churn_score)
            if max_churn_score is not None:
                churn_stmt = churn_stmt.where(Prediction.score <= max_churn_score)
            churn_result = await self.db.execute(churn_stmt.distinct())
            churn_ids = {r[0] for r in churn_result.all()}
            candidate_ids &= churn_ids

        # Suppression: recent purchasers
        if exclude_recent_purchasers_days > 0:
            cutoff = datetime.now(timezone.utc) - timedelta(
                days=exclude_recent_purchasers_days
            )
            recent_stmt = (
                select(Transaction.customer_id)
                .where(
                    Transaction.transaction_date >= cutoff,
                    Transaction.customer_id.in_(candidate_ids),
                )
                .distinct()
            )
            recent_result = await self.db.execute(recent_stmt)
            recent_ids = {r[0] for r in recent_result.all()}
            candidate_ids -= recent_ids

        # Suppression: recently contacted (frequency capping)
        if exclude_recent_contacts_days > 0:
            contact_cutoff = datetime.now(timezone.utc) - timedelta(
                days=exclude_recent_contacts_days
            )
            contact_stmt = (
                select(CampaignTarget.customer_id)
                .where(
                    CampaignTarget.sent_at >= contact_cutoff,
                    CampaignTarget.customer_id.in_(candidate_ids),
                )
                .distinct()
            )
            contact_result = await self.db.execute(contact_stmt)
            contacted_ids = {r[0] for r in contact_result.all()}
            candidate_ids -= contacted_ids

        # Limit audience size
        candidate_list = list(candidate_ids)
        if len(candidate_list) > max_audience_size:
            random.shuffle(candidate_list)
            candidate_list = candidate_list[:max_audience_size]

        # Create campaign targets with control/treatment split
        control_size = max(1, int(len(candidate_list) * campaign.control_pct))
        random.shuffle(candidate_list)
        control_ids = set(candidate_list[:control_size])

        for cid in candidate_list:
            self.db.add(
                CampaignTarget(
                    campaign_id=campaign_id,
                    customer_id=cid,
                    is_control=cid in control_ids,
                )
            )

        campaign.target_count = len(candidate_list)
        await self.db.flush()

        return {
            "campaign_id": str(campaign_id),
            "total_audience": len(candidate_list),
            "treatment_count": len(candidate_list) - control_size,
            "control_count": control_size,
            "control_pct": round(campaign.control_pct, 4),
            "suppressions_applied": {
                "recent_purchasers": exclude_recent_purchasers_days > 0,
                "recent_contacts": exclude_recent_contacts_days > 0,
            },
        }

    # ------------------------------------------------------------------
    # A/B Test Sample Size
    # ------------------------------------------------------------------
    def calculate_sample_size(
        self,
        baseline_rate: float = 0.05,
        minimum_detectable_effect: float = 0.02,
        confidence_level: float = 0.95,
        power: float = 0.80,
    ) -> dict[str, Any]:
        """Calculate minimum sample size for A/B test significance.

        n = (Z_alpha/2 + Z_beta)^2 * (p1(1-p1) + p2(1-p2)) / (p2-p1)^2
        """
        alpha = 1 - confidence_level
        z_alpha = self._z_score(1 - alpha / 2)
        z_beta = self._z_score(power)

        p1 = baseline_rate
        p2 = baseline_rate + minimum_detectable_effect

        if abs(p2 - p1) < 1e-10:
            return {"error": "MDE must be greater than 0"}

        numerator = (z_alpha + z_beta) ** 2 * (p1 * (1 - p1) + p2 * (1 - p2))
        denominator = (p2 - p1) ** 2
        n_per_group = math.ceil(numerator / denominator)

        return {
            "sample_size_per_group": n_per_group,
            "total_sample_size": n_per_group * 2,
            "baseline_rate": baseline_rate,
            "expected_rate": p2,
            "minimum_detectable_effect": minimum_detectable_effect,
            "confidence_level": confidence_level,
            "power": power,
        }

    def _z_score(self, p: float) -> float:
        """Approximate inverse normal CDF (Beasley-Springer-Moro algorithm)."""
        if p <= 0 or p >= 1:
            return 0.0
        # Rational approximation
        if p < 0.5:
            t = math.sqrt(-2 * math.log(p))
        else:
            t = math.sqrt(-2 * math.log(1 - p))
        c0, c1, c2 = 2.515517, 0.802853, 0.010328
        d1, d2, d3 = 1.432788, 0.189269, 0.001308
        z = t - (c0 + c1 * t + c2 * t**2) / (1 + d1 * t + d2 * t**2 + d3 * t**3)
        if p < 0.5:
            return -z
        return z

    # ------------------------------------------------------------------
    # Campaign ROI & Attribution
    # ------------------------------------------------------------------
    async def measure_campaign_roi(
        self, campaign_id: uuid.UUID, attribution_model: str = "last_touch"
    ) -> dict[str, Any]:
        """Calculate campaign ROI, conversion rates, and incremental lift."""
        campaign_result = await self.db.execute(
            select(Campaign).where(Campaign.id == campaign_id)
        )
        campaign = campaign_result.scalar_one_or_none()
        if not campaign:
            return {"error": "Campaign not found"}

        targets_result = await self.db.execute(
            select(CampaignTarget).where(CampaignTarget.campaign_id == campaign_id)
        )
        targets = targets_result.scalars().all()

        if not targets:
            return {"error": "No targets found for campaign"}

        treatment = [t for t in targets if not t.is_control]
        control = [t for t in targets if t.is_control]

        total_sent = len(treatment)
        total_opened = sum(1 for t in treatment if t.opened_at)
        total_clicked = sum(1 for t in treatment if t.clicked_at)
        total_converted = sum(1 for t in treatment if t.converted_at)
        total_revenue = sum(t.conversion_value or 0 for t in treatment if t.converted_at)

        control_converted = sum(1 for t in control if t.converted_at)
        control_revenue = sum(t.conversion_value or 0 for t in control if t.converted_at)

        open_rate = total_opened / max(total_sent, 1)
        click_rate = total_clicked / max(total_sent, 1)
        treatment_conv = total_converted / max(total_sent, 1)
        control_conv = control_converted / max(len(control), 1)

        incremental_lift = treatment_conv - control_conv
        campaign_cost = campaign.spent or campaign.budget
        roi = (
            ((total_revenue - control_revenue) - campaign_cost) / max(campaign_cost, 1) * 100
        )
        cpa = campaign_cost / max(total_converted, 1)

        # Attribution modeling
        attributed_revenue = self._apply_attribution(
            total_revenue, attribution_model, len(targets)
        )

        return {
            "campaign_id": str(campaign_id),
            "campaign_name": campaign.name,
            "total_sent": total_sent,
            "total_opened": total_opened,
            "total_clicked": total_clicked,
            "total_converted": total_converted,
            "open_rate": round(open_rate, 4),
            "click_rate": round(click_rate, 4),
            "conversion_rate": round(treatment_conv, 4),
            "treatment_conversion_rate": round(treatment_conv, 4),
            "control_conversion_rate": round(control_conv, 4),
            "incremental_lift": round(incremental_lift, 4),
            "total_revenue": round(total_revenue, 2),
            "control_revenue": round(control_revenue, 2),
            "campaign_cost": round(campaign_cost, 2),
            "roi_pct": round(roi, 2),
            "cost_per_acquisition": round(cpa, 2),
            "attribution_model": attribution_model,
            "attributed_revenue": round(attributed_revenue, 2),
        }

    def _apply_attribution(
        self, revenue: float, model: str, num_touchpoints: int
    ) -> float:
        """Apply different attribution models to revenue."""
        if model == "last_touch":
            return revenue
        elif model == "first_touch":
            return revenue
        elif model == "linear":
            return revenue / max(num_touchpoints, 1) if num_touchpoints > 0 else revenue
        elif model == "time_decay":
            return revenue * 0.7  # most recent gets 70%
        elif model == "position_based":
            return revenue * 0.4  # 40% first, 40% last, 20% middle
        return revenue

    # ------------------------------------------------------------------
    # Uplift Estimation
    # ------------------------------------------------------------------
    async def estimate_uplift(
        self, campaign_id: uuid.UUID
    ) -> dict[str, Any]:
        """Estimate incremental uplift from campaign treatment vs control."""
        targets_result = await self.db.execute(
            select(CampaignTarget).where(CampaignTarget.campaign_id == campaign_id)
        )
        targets = targets_result.scalars().all()

        treatment = [t for t in targets if not t.is_control]
        control = [t for t in targets if t.is_control]

        n_t = max(len(treatment), 1)
        n_c = max(len(control), 1)
        conv_t = sum(1 for t in treatment if t.converted_at) / n_t
        conv_c = sum(1 for t in control if t.converted_at) / n_c

        uplift = conv_t - conv_c

        # Confidence interval for uplift (Wald interval)
        se_t = math.sqrt(conv_t * (1 - conv_t) / n_t) if n_t > 1 else 0
        se_c = math.sqrt(conv_c * (1 - conv_c) / n_c) if n_c > 1 else 0
        se_diff = math.sqrt(se_t**2 + se_c**2)
        ci_lower = uplift - 1.96 * se_diff
        ci_upper = uplift + 1.96 * se_diff

        # Statistical significance (z-test)
        z_stat = uplift / se_diff if se_diff > 0 else 0
        is_significant = abs(z_stat) > 1.96

        return {
            "campaign_id": str(campaign_id),
            "treatment_size": len(treatment),
            "control_size": len(control),
            "treatment_conversion_rate": round(conv_t, 4),
            "control_conversion_rate": round(conv_c, 4),
            "uplift": round(uplift, 4),
            "uplift_ci_lower": round(ci_lower, 4),
            "uplift_ci_upper": round(ci_upper, 4),
            "z_statistic": round(z_stat, 4),
            "is_statistically_significant": is_significant,
        }

    # ------------------------------------------------------------------
    # Frequency Capping Check
    # ------------------------------------------------------------------
    async def check_frequency_cap(
        self,
        customer_id: uuid.UUID,
        max_per_week: int = 3,
        max_per_month: int = 8,
    ) -> dict[str, Any]:
        """Check if a customer has exceeded contact frequency limits."""
        now = datetime.now(timezone.utc)
        week_ago = now - timedelta(days=7)
        month_ago = now - timedelta(days=30)

        week_stmt = (
            select(func.count(CampaignTarget.id))
            .where(
                CampaignTarget.customer_id == customer_id,
                CampaignTarget.sent_at >= week_ago,
                CampaignTarget.is_control == False,
            )
        )
        week_result = await self.db.execute(week_stmt)
        week_count = week_result.scalar() or 0

        month_stmt = (
            select(func.count(CampaignTarget.id))
            .where(
                CampaignTarget.customer_id == customer_id,
                CampaignTarget.sent_at >= month_ago,
                CampaignTarget.is_control == False,
            )
        )
        month_result = await self.db.execute(month_stmt)
        month_count = month_result.scalar() or 0

        return {
            "customer_id": str(customer_id),
            "contacts_this_week": week_count,
            "contacts_this_month": month_count,
            "weekly_cap": max_per_week,
            "monthly_cap": max_per_month,
            "can_contact": week_count < max_per_week and month_count < max_per_month,
            "reason": (
                "Within limits"
                if week_count < max_per_week and month_count < max_per_month
                else f"Exceeded {'weekly' if week_count >= max_per_week else 'monthly'} cap"
            ),
        }
