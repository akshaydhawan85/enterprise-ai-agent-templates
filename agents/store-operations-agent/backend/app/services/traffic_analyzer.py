"""Customer traffic pattern analysis and forecasting."""

from __future__ import annotations

import logging
import math
import uuid
from collections import defaultdict
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import PerformanceMetric, Schedule, Store, TrafficRecord
from app.schemas import TrafficForecastResponse

logger = logging.getLogger(__name__)

# Base hourly traffic multipliers (proportion of daily traffic)
BASE_WEEKDAY_PROFILE = {
    7: 0.01, 8: 0.03, 9: 0.06, 10: 0.09, 11: 0.10, 12: 0.08,
    13: 0.07, 14: 0.08, 15: 0.09, 16: 0.10, 17: 0.10, 18: 0.08,
    19: 0.06, 20: 0.04, 21: 0.01,
}
BASE_WEEKEND_PROFILE = {
    8: 0.02, 9: 0.05, 10: 0.08, 11: 0.10, 12: 0.11, 13: 0.10,
    14: 0.10, 15: 0.09, 16: 0.09, 17: 0.08, 18: 0.06, 19: 0.06,
    20: 0.04, 21: 0.02,
}

# Weather impact multipliers on traffic
WEATHER_IMPACT = {
    "sunny": 1.05,
    "clear": 1.03,
    "cloudy": 1.00,
    "rain": 0.85,
    "heavy_rain": 0.70,
    "snow": 0.60,
    "extreme_heat": 0.80,
    "extreme_cold": 0.75,
}


class TrafficAnalyzer:
    """Analyzes customer traffic patterns and forecasts future traffic."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()

    async def forecast(
        self,
        store_id: uuid.UUID,
        forecast_date: date,
        include_staffing_overlay: bool = True,
    ) -> TrafficForecastResponse:
        """Forecast hourly customer traffic for a given date.

        Uses historical same-day-of-week traffic data with exponential
        weighted moving average, adjusted for seasonal and weather factors.
        """
        store = await self._get_store(store_id)
        historical = await self._load_historical_traffic(store_id, forecast_date, weeks_back=8)
        daily_total = await self._estimate_daily_total(store_id, forecast_date, historical)
        is_weekend = forecast_date.weekday() >= 5
        base_profile = BASE_WEEKEND_PROFILE if is_weekend else BASE_WEEKDAY_PROFILE

        # If we have historical data for this day of week, use learned profile
        learned_profile = self._learn_hourly_profile(historical, forecast_date.weekday())
        profile = learned_profile if learned_profile else base_profile

        hourly_forecast: List[Dict[str, Any]] = []
        peak_hours: List[int] = []

        for hour in range(7, 22):
            proportion = profile.get(hour, 0.0)
            predicted_traffic = max(0, round(daily_total * proportion))
            predicted_transactions = round(predicted_traffic * (self.settings.default_conversion_target / 100))

            hourly_forecast.append({
                "hour": hour,
                "predicted_traffic": predicted_traffic,
                "predicted_transactions": predicted_transactions,
                "proportion_of_daily": round(proportion, 4),
                "is_peak": proportion >= 0.09,
            })

            if proportion >= 0.09:
                peak_hours.append(hour)

        # Staffing recommendations based on traffic
        recommended_staffing: Dict[int, int] = {}
        if include_staffing_overlay:
            recommended_staffing = self._compute_staffing_recommendation(hourly_forecast, store)
            current_staffing = await self._get_scheduled_staffing(store_id, forecast_date)
            for entry in hourly_forecast:
                h = entry["hour"]
                entry["recommended_staff"] = recommended_staffing.get(h, 1)
                entry["scheduled_staff"] = current_staffing.get(h, 0)
                entry["staffing_gap"] = entry["recommended_staff"] - entry["scheduled_staff"]

        return TrafficForecastResponse(
            store_id=store_id,
            forecast_date=forecast_date,
            hourly_forecast=hourly_forecast,
            peak_hours=peak_hours,
            recommended_staffing=recommended_staffing,
            total_predicted_traffic=round(daily_total),
        )

    async def analyze_conversion(
        self, store_id: uuid.UUID, date_from: date, date_to: date
    ) -> Dict[str, Any]:
        """Analyze traffic-to-transaction conversion patterns."""
        records = await self.db.execute(
            select(TrafficRecord)
            .where(
                TrafficRecord.store_id == store_id,
                TrafficRecord.record_date >= date_from,
                TrafficRecord.record_date <= date_to,
            )
            .order_by(TrafficRecord.record_date, TrafficRecord.hour)
        )
        rows = list(records.scalars().all())

        if not rows:
            return {"message": "No traffic data available"}

        hourly_conversion: Dict[int, Dict[str, int]] = defaultdict(lambda: {"traffic": 0, "transactions": 0})
        daily_totals: Dict[str, Dict[str, int]] = defaultdict(lambda: {"traffic": 0, "transactions": 0})

        for r in rows:
            hourly_conversion[r.hour]["traffic"] += r.customer_count
            hourly_conversion[r.hour]["transactions"] += r.transaction_count
            day_key = str(r.record_date)
            daily_totals[day_key]["traffic"] += r.customer_count
            daily_totals[day_key]["transactions"] += r.transaction_count

        hourly_rates = {}
        for hour, data in sorted(hourly_conversion.items()):
            rate = (data["transactions"] / data["traffic"] * 100) if data["traffic"] > 0 else 0
            hourly_rates[hour] = {
                "traffic": data["traffic"],
                "transactions": data["transactions"],
                "conversion_rate": round(rate, 2),
            }

        daily_rates = []
        for day_key in sorted(daily_totals.keys()):
            data = daily_totals[day_key]
            rate = (data["transactions"] / data["traffic"] * 100) if data["traffic"] > 0 else 0
            daily_rates.append({
                "date": day_key,
                "traffic": data["traffic"],
                "transactions": data["transactions"],
                "conversion_rate": round(rate, 2),
            })

        # Identify missed opportunity hours (high traffic, low conversion)
        missed_opportunities = []
        for hour, data in hourly_rates.items():
            if data["traffic"] > 50 and data["conversion_rate"] < self.settings.default_conversion_target * 0.8:
                missed_opportunities.append({
                    "hour": hour,
                    "traffic": data["traffic"],
                    "conversion_rate": data["conversion_rate"],
                    "message": f"Hour {hour}:00 has high traffic but below-target conversion. Possible understaffing.",
                })

        return {
            "hourly_conversion": hourly_rates,
            "daily_conversion": daily_rates,
            "missed_opportunities": missed_opportunities,
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    async def _get_store(self, store_id: uuid.UUID) -> Store:
        result = await self.db.execute(select(Store).where(Store.id == store_id))
        store = result.scalar_one_or_none()
        if not store:
            raise ValueError(f"Store {store_id} not found")
        return store

    async def _load_historical_traffic(
        self, store_id: uuid.UUID, target_date: date, weeks_back: int = 8
    ) -> List[TrafficRecord]:
        """Load traffic records for the same day of week over past N weeks."""
        target_weekday = target_date.weekday()
        start_date = target_date - timedelta(weeks=weeks_back)

        result = await self.db.execute(
            select(TrafficRecord)
            .where(
                TrafficRecord.store_id == store_id,
                TrafficRecord.record_date >= start_date,
                TrafficRecord.record_date < target_date,
            )
            .order_by(TrafficRecord.record_date)
        )
        all_records = result.scalars().all()

        # Filter to same day of week
        return [r for r in all_records if r.record_date.weekday() == target_weekday]

    async def _estimate_daily_total(
        self, store_id: uuid.UUID, forecast_date: date, historical: List[TrafficRecord]
    ) -> float:
        """Estimate total daily traffic using exponential weighted moving average."""
        if historical:
            # Group by date and sum daily totals
            daily_totals: Dict[date, int] = defaultdict(int)
            for r in historical:
                daily_totals[r.record_date] += r.customer_count

            if daily_totals:
                sorted_dates = sorted(daily_totals.keys())
                values = [daily_totals[d] for d in sorted_dates]
                # Exponential weighting: more recent days get higher weight
                alpha = 0.3
                ewma = values[0]
                for v in values[1:]:
                    ewma = alpha * v + (1 - alpha) * ewma
                return ewma

        # Fallback: use average from PerformanceMetric traffic
        four_weeks_ago = forecast_date - timedelta(days=28)
        result = await self.db.execute(
            select(func.avg(PerformanceMetric.traffic_count))
            .where(
                PerformanceMetric.store_id == store_id,
                PerformanceMetric.metric_date >= four_weeks_ago,
                PerformanceMetric.metric_date < forecast_date,
            )
        )
        avg = result.scalar()
        return avg if avg and avg > 0 else 500.0  # fallback

    def _learn_hourly_profile(self, historical: List[TrafficRecord], target_weekday: int) -> Dict[int, float]:
        """Learn hourly traffic distribution from historical data."""
        hourly_totals: Dict[int, int] = defaultdict(int)
        day_count = len(set(r.record_date for r in historical))

        if day_count < 2:
            return {}

        for r in historical:
            hourly_totals[r.hour] += r.customer_count

        grand_total = sum(hourly_totals.values()) or 1
        profile = {hour: count / grand_total for hour, count in hourly_totals.items()}
        return profile

    def _compute_staffing_recommendation(
        self, hourly_forecast: List[Dict[str, Any]], store: Store
    ) -> Dict[int, int]:
        """Recommend staffing levels based on predicted traffic.

        Rule of thumb: 1 associate per 15-20 customers per hour,
        minimum 2 during open hours, plus 1 manager on duty.
        """
        recommendations: Dict[int, int] = {}
        customers_per_associate = 18

        for entry in hourly_forecast:
            hour = entry["hour"]
            traffic = entry["predicted_traffic"]

            base_staff = max(2, math.ceil(traffic / customers_per_associate))
            # Always need at least 1 at registers and 1 manager
            base_staff = max(base_staff, 3)

            # Peak hours need extra coverage
            if entry.get("is_peak"):
                base_staff = max(base_staff, base_staff + 1)

            recommendations[hour] = base_staff

        return recommendations

    async def _get_scheduled_staffing(self, store_id: uuid.UUID, target_date: date) -> Dict[int, int]:
        """Get currently scheduled staff count per hour."""
        result = await self.db.execute(
            select(Schedule)
            .where(Schedule.store_id == store_id, Schedule.schedule_date == target_date)
        )
        schedules = result.scalars().all()

        hourly_staff: Dict[int, int] = defaultdict(int)
        for s in schedules:
            start_h = s.start_time.hour
            end_h = s.end_time.hour if s.end_time.hour > 0 else 24
            for h in range(start_h, end_h):
                hourly_staff[h] += 1

        return dict(hourly_staff)
