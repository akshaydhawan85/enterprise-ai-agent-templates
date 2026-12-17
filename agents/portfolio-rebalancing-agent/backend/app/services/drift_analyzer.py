"""Portfolio drift analysis engine.

Calculates absolute and relative drift from target allocations,
produces urgency scores, and determines rebalancing triggers.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class AllocationSlice:
    """A single allocation item (asset class, sub-class, or sector)."""
    name: str
    level: str  # "asset_class" | "sub_asset_class" | "sector" | "security"
    current_weight: float
    target_weight: float
    lower_band: float
    upper_band: float
    market_value: float = 0.0


@dataclass
class DriftResult:
    """Result of drift calculation for one slice."""
    name: str
    level: str
    current_weight: float
    target_weight: float
    absolute_drift: float
    relative_drift: float
    is_over_threshold: bool
    direction: str  # "overweight" | "underweight" | "neutral"
    breach_amount: float  # how much beyond band
    risk_contribution: float = 0.0


@dataclass
class DriftReport:
    """Comprehensive drift analysis for a portfolio."""
    portfolio_id: str
    total_value: float
    drift_items: List[DriftResult]
    max_absolute_drift: float
    max_relative_drift: float
    urgency_score: float  # 0-100
    requires_rebalance: bool
    trigger_reason: Optional[str]
    analyzed_at: datetime = field(default_factory=datetime.utcnow)


class DriftAnalyzer:
    """Analyzes portfolio drift from target allocations."""

    def __init__(
        self,
        default_threshold_pct: float = 5.0,
        urgency_weights: Optional[Dict[str, float]] = None,
    ):
        self.default_threshold_pct = default_threshold_pct
        self.urgency_weights = urgency_weights or {
            "magnitude": 0.4,
            "num_breaches": 0.25,
            "max_breach": 0.2,
            "risk_impact": 0.15,
        }

    def calculate_absolute_drift(self, current_weight: float, target_weight: float) -> float:
        """Calculate absolute drift: |current - target|."""
        return abs(current_weight - target_weight)

    def calculate_relative_drift(self, current_weight: float, target_weight: float) -> float:
        """Calculate relative drift: |current - target| / target * 100.

        Returns 0 if target is zero to avoid division by zero.
        """
        if target_weight == 0:
            return 100.0 if current_weight > 0 else 0.0
        return abs(current_weight - target_weight) / target_weight * 100.0

    def determine_direction(self, current_weight: float, target_weight: float) -> str:
        """Determine if an allocation is overweight, underweight, or neutral."""
        diff = current_weight - target_weight
        if abs(diff) < 0.01:
            return "neutral"
        return "overweight" if diff > 0 else "underweight"

    def check_band_breach(
        self,
        current_weight: float,
        lower_band: float,
        upper_band: float,
    ) -> Tuple[bool, float]:
        """Check if current weight is outside tolerance bands.

        Returns (is_breached, breach_amount).
        """
        if current_weight > upper_band:
            return True, current_weight - upper_band
        if current_weight < lower_band:
            return True, lower_band - current_weight
        return False, 0.0

    def analyze_single_slice(self, allocation: AllocationSlice) -> DriftResult:
        """Analyze drift for a single allocation slice."""
        absolute_drift = self.calculate_absolute_drift(allocation.current_weight, allocation.target_weight)
        relative_drift = self.calculate_relative_drift(allocation.current_weight, allocation.target_weight)
        direction = self.determine_direction(allocation.current_weight, allocation.target_weight)
        is_breached, breach_amount = self.check_band_breach(
            allocation.current_weight, allocation.lower_band, allocation.upper_band
        )

        risk_contribution = self._estimate_risk_contribution(
            absolute_drift, allocation.target_weight, allocation.level
        )

        return DriftResult(
            name=allocation.name,
            level=allocation.level,
            current_weight=round(allocation.current_weight, 4),
            target_weight=round(allocation.target_weight, 4),
            absolute_drift=round(absolute_drift, 4),
            relative_drift=round(relative_drift, 2),
            is_over_threshold=is_breached,
            direction=direction,
            breach_amount=round(breach_amount, 4),
            risk_contribution=round(risk_contribution, 4),
        )

    def analyze_portfolio(
        self,
        portfolio_id: str,
        total_value: float,
        allocations: List[AllocationSlice],
    ) -> DriftReport:
        """Perform comprehensive drift analysis across all allocations."""
        drift_items = [self.analyze_single_slice(alloc) for alloc in allocations]

        breached_items = [d for d in drift_items if d.is_over_threshold]
        max_absolute = max((d.absolute_drift for d in drift_items), default=0.0)
        max_relative = max((d.relative_drift for d in drift_items), default=0.0)

        urgency = self._calculate_urgency_score(drift_items, breached_items, max_absolute)
        requires_rebalance = len(breached_items) > 0
        trigger_reason = self._determine_trigger_reason(breached_items) if requires_rebalance else None

        return DriftReport(
            portfolio_id=portfolio_id,
            total_value=total_value,
            drift_items=drift_items,
            max_absolute_drift=round(max_absolute, 4),
            max_relative_drift=round(max_relative, 2),
            urgency_score=round(urgency, 1),
            requires_rebalance=requires_rebalance,
            trigger_reason=trigger_reason,
        )

    def check_calendar_trigger(
        self,
        last_rebalance_date: Optional[date],
        frequency: str,
        current_date: Optional[date] = None,
    ) -> bool:
        """Check if calendar-based rebalancing is due."""
        if last_rebalance_date is None:
            return True

        current = current_date or date.today()
        frequency_days = {
            "daily": 1,
            "weekly": 7,
            "monthly": 30,
            "quarterly": 90,
            "semi_annually": 182,
            "annually": 365,
        }
        days = frequency_days.get(frequency, 90)
        return (current - last_rebalance_date).days >= days

    def check_cash_flow_trigger(
        self,
        cash_flow_amount: float,
        total_portfolio_value: float,
        threshold_pct: float = 5.0,
    ) -> bool:
        """Check if a cash flow is large enough to trigger rebalancing."""
        if total_portfolio_value <= 0:
            return True
        impact_pct = abs(cash_flow_amount) / total_portfolio_value * 100.0
        return impact_pct >= threshold_pct

    def calculate_multi_level_drift(
        self,
        holdings: List[Dict[str, Any]],
        targets: List[Dict[str, Any]],
        total_value: float,
    ) -> Dict[str, List[DriftResult]]:
        """Calculate drift at multiple levels: asset_class, sub_asset_class, sector."""
        results: Dict[str, List[DriftResult]] = {
            "asset_class": [],
            "sub_asset_class": [],
            "sector": [],
        }

        for level in results:
            current_weights = self._aggregate_weights(holdings, level, total_value)
            target_map = self._aggregate_targets(targets, level)

            all_keys = set(current_weights.keys()) | set(target_map.keys())
            for key in all_keys:
                cw = current_weights.get(key, 0.0)
                tgt = target_map.get(key, {})
                tw = tgt.get("target", 0.0)
                lb = tgt.get("lower", max(0.0, tw - self.default_threshold_pct))
                ub = tgt.get("upper", tw + self.default_threshold_pct)

                alloc = AllocationSlice(
                    name=key,
                    level=level,
                    current_weight=cw,
                    target_weight=tw,
                    lower_band=lb,
                    upper_band=ub,
                )
                results[level].append(self.analyze_single_slice(alloc))

        return results

    def calculate_composite_drift_score(self, drift_items: List[DriftResult]) -> float:
        """Calculate a composite 0-100 drift score considering multiple factors."""
        if not drift_items:
            return 0.0

        total_absolute_drift = sum(d.absolute_drift for d in drift_items)
        num_breaches = sum(1 for d in drift_items if d.is_over_threshold)
        max_breach = max((d.breach_amount for d in drift_items), default=0.0)
        total_risk = sum(d.risk_contribution for d in drift_items)

        magnitude_score = min(100, total_absolute_drift * 5)
        breach_score = min(100, num_breaches * 20)
        max_breach_score = min(100, max_breach * 10)
        risk_score = min(100, total_risk * 100)

        composite = (
            self.urgency_weights["magnitude"] * magnitude_score
            + self.urgency_weights["num_breaches"] * breach_score
            + self.urgency_weights["max_breach"] * max_breach_score
            + self.urgency_weights["risk_impact"] * risk_score
        )

        return min(100.0, max(0.0, composite))

    # -----------------------------------------------------------------------
    # Private helpers
    # -----------------------------------------------------------------------

    def _calculate_urgency_score(
        self,
        all_items: List[DriftResult],
        breached_items: List[DriftResult],
        max_absolute: float,
    ) -> float:
        """Internal urgency score computation."""
        if not all_items:
            return 0.0

        total_drift = sum(d.absolute_drift for d in all_items)
        n_breaches = len(breached_items)
        max_breach = max((d.breach_amount for d in breached_items), default=0.0)
        total_risk = sum(d.risk_contribution for d in all_items)

        magnitude_score = min(100, total_drift * 5)
        breach_score = min(100, n_breaches * 20)
        max_breach_score = min(100, max_breach * 10)
        risk_score = min(100, total_risk * 100)

        return (
            self.urgency_weights["magnitude"] * magnitude_score
            + self.urgency_weights["num_breaches"] * breach_score
            + self.urgency_weights["max_breach"] * max_breach_score
            + self.urgency_weights["risk_impact"] * risk_score
        )

    def _determine_trigger_reason(self, breached_items: List[DriftResult]) -> str:
        """Summarise why rebalancing is required."""
        parts = []
        for item in sorted(breached_items, key=lambda x: -x.breach_amount)[:3]:
            parts.append(f"{item.name} {item.direction} by {item.absolute_drift:.1f}pp")
        return "; ".join(parts)

    def _estimate_risk_contribution(self, absolute_drift: float, target_weight: float, level: str) -> float:
        """Estimate the risk contribution of a drift item."""
        level_multipliers = {
            "asset_class": 1.0,
            "sub_asset_class": 0.7,
            "sector": 0.5,
            "security": 0.3,
        }
        multiplier = level_multipliers.get(level, 0.5)
        weight_factor = target_weight / 100.0 if target_weight > 0 else 0.01
        return absolute_drift * multiplier * weight_factor

    def _aggregate_weights(
        self, holdings: List[Dict[str, Any]], level: str, total_value: float
    ) -> Dict[str, float]:
        """Aggregate holding market values into weights by level."""
        agg: Dict[str, float] = {}
        for h in holdings:
            key = h.get(level, "unknown")
            if key is None:
                key = "unknown"
            mv = h.get("market_value", 0.0)
            agg[key] = agg.get(key, 0.0) + mv

        if total_value > 0:
            return {k: v / total_value * 100.0 for k, v in agg.items()}
        return agg

    def _aggregate_targets(
        self, targets: List[Dict[str, Any]], level: str
    ) -> Dict[str, Dict[str, float]]:
        """Aggregate target allocations by level."""
        agg: Dict[str, Dict[str, float]] = {}
        for t in targets:
            key = t.get(level, "unknown")
            if key is None:
                continue
            if key not in agg:
                agg[key] = {"target": 0.0, "lower": 0.0, "upper": 0.0}
            agg[key]["target"] += t.get("target_weight_pct", 0.0)
            agg[key]["lower"] += t.get("lower_band_pct", 0.0)
            agg[key]["upper"] += t.get("upper_band_pct", 0.0)
        return agg
