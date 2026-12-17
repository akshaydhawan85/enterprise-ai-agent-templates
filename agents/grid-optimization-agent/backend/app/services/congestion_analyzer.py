"""Transmission congestion analysis and LMP calculation.

LMP = Energy + Congestion + Losses
Identifies congested transmission corridors and calculates locational marginal prices.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class TransmissionLine:
    """Transmission line representation."""
    id: str
    name: str
    from_zone: str
    to_zone: str
    capacity_mw: float
    impedance_pu: float
    current_flow_mw: float
    is_in_service: bool = True
    voltage_kv: float = 345.0


@dataclass
class ZoneData:
    """Zone data for LMP calculation."""
    id: str
    name: str
    load_mw: float
    generation_mw: float
    marginal_cost_per_mwh: float


@dataclass
class CongestionResult:
    """Congestion analysis result for a transmission line."""
    line_id: str
    line_name: str
    from_zone: str
    to_zone: str
    flow_mw: float
    capacity_mw: float
    utilization_pct: float
    is_congested: bool
    shadow_price_per_mwh: float  # Congestion cost
    overload_mw: float
    reliability_margin_mw: float


@dataclass
class LMPComponents:
    """Locational Marginal Price decomposition."""
    zone_id: str
    zone_name: str
    lmp_total: float
    energy_component: float
    congestion_component: float
    loss_component: float
    timestamp: datetime


@dataclass
class CongestionReport:
    """Complete congestion analysis report."""
    timestamp: datetime
    total_congestion_cost: float
    congested_lines: list[CongestionResult]
    uncongested_lines: list[CongestionResult]
    lmp_by_zone: list[LMPComponents]
    max_utilization_pct: float
    recommendations: list[str]


class CongestionAnalyzer:
    """Service for transmission congestion analysis and LMP calculation."""

    CONGESTION_THRESHOLD_PCT = 90.0  # Line considered congested above 90%
    RELIABILITY_MARGIN_PCT = 5.0      # 5% reliability margin on each line
    LOSS_FACTOR_PER_100_MILES = 0.02  # 2% losses per 100 miles (simplified)

    def __init__(
        self,
        congestion_threshold_pct: float = 90.0,
        reliability_margin_pct: float = 5.0,
    ):
        self.congestion_threshold = congestion_threshold_pct
        self.reliability_margin = reliability_margin_pct

    # ------------------------------------------------------------------
    # Line analysis
    # ------------------------------------------------------------------

    def analyze_line(self, line: TransmissionLine) -> CongestionResult:
        """Analyze a single transmission line for congestion."""
        if not line.is_in_service:
            return CongestionResult(
                line_id=line.id,
                line_name=line.name,
                from_zone=line.from_zone,
                to_zone=line.to_zone,
                flow_mw=0.0,
                capacity_mw=line.capacity_mw,
                utilization_pct=0.0,
                is_congested=False,
                shadow_price_per_mwh=0.0,
                overload_mw=0.0,
                reliability_margin_mw=line.capacity_mw * self.reliability_margin / 100.0,
            )

        effective_capacity = line.capacity_mw * (1.0 - self.reliability_margin / 100.0)
        utilization = abs(line.current_flow_mw) / line.capacity_mw * 100.0 if line.capacity_mw > 0 else 0.0
        is_congested = utilization >= self.congestion_threshold
        overload = max(0.0, abs(line.current_flow_mw) - effective_capacity)

        # Shadow price: increases steeply as utilization approaches 100%
        if utilization < self.congestion_threshold:
            shadow_price = 0.0
        else:
            # Exponential increase near capacity
            overage_pct = (utilization - self.congestion_threshold) / (100 - self.congestion_threshold)
            shadow_price = 10.0 * math.exp(3.0 * overage_pct)  # $10 to ~$200/MWh

        return CongestionResult(
            line_id=line.id,
            line_name=line.name,
            from_zone=line.from_zone,
            to_zone=line.to_zone,
            flow_mw=abs(line.current_flow_mw),
            capacity_mw=line.capacity_mw,
            utilization_pct=round(utilization, 2),
            is_congested=is_congested,
            shadow_price_per_mwh=round(shadow_price, 2),
            overload_mw=round(overload, 2),
            reliability_margin_mw=round(line.capacity_mw * self.reliability_margin / 100.0, 2),
        )

    def analyze_all_lines(self, lines: list[TransmissionLine]) -> list[CongestionResult]:
        """Analyze all transmission lines for congestion."""
        return [self.analyze_line(line) for line in lines]

    # ------------------------------------------------------------------
    # LMP calculation
    # ------------------------------------------------------------------

    def calculate_lmp(
        self,
        zone: ZoneData,
        congestion_component: float,
        loss_factor: float = 0.02,
    ) -> LMPComponents:
        """Calculate LMP for a zone.

        LMP = Energy + Congestion + Losses
        Energy = system marginal cost
        Congestion = shadow price impact (positive for constrained-on, negative for constrained-off)
        Losses = marginal loss factor * energy component
        """
        energy = zone.marginal_cost_per_mwh
        losses = energy * loss_factor
        lmp_total = energy + congestion_component + losses

        return LMPComponents(
            zone_id=zone.id,
            zone_name=zone.name,
            lmp_total=round(lmp_total, 2),
            energy_component=round(energy, 2),
            congestion_component=round(congestion_component, 2),
            loss_component=round(losses, 2),
            timestamp=datetime.utcnow(),
        )

    def calculate_zone_congestion_component(
        self,
        zone: ZoneData,
        lines: list[TransmissionLine],
        line_results: list[CongestionResult],
    ) -> float:
        """Calculate the congestion component of LMP for a zone.

        Positive if the zone is load-side of a congested path (constrained-on).
        Negative if generation-side (constrained-off).
        """
        congestion = 0.0
        for line, result in zip(lines, line_results):
            if not result.is_congested:
                continue

            if line.to_zone == zone.name:
                # Zone is on the receiving end — congestion increases LMP
                congestion += result.shadow_price_per_mwh
            elif line.from_zone == zone.name:
                # Zone is on the sending end — congestion decreases LMP
                congestion -= result.shadow_price_per_mwh

        return round(congestion, 2)

    def calculate_all_lmps(
        self,
        zones: list[ZoneData],
        lines: list[TransmissionLine],
    ) -> list[LMPComponents]:
        """Calculate LMP for all zones."""
        line_results = self.analyze_all_lines(lines)
        lmps = []

        for zone in zones:
            congestion_comp = self.calculate_zone_congestion_component(zone, lines, line_results)
            loss_factor = self._estimate_loss_factor(zone, lines)
            lmp = self.calculate_lmp(zone, congestion_comp, loss_factor)
            lmps.append(lmp)

        return lmps

    def _estimate_loss_factor(self, zone: ZoneData, lines: list[TransmissionLine]) -> float:
        """Estimate marginal loss factor for a zone based on connected lines."""
        connected = [l for l in lines if l.from_zone == zone.name or l.to_zone == zone.name]
        if not connected:
            return 0.02  # Default 2%

        # Higher losses for zones with heavily loaded lines
        avg_utilization = sum(
            abs(l.current_flow_mw) / l.capacity_mw for l in connected if l.capacity_mw > 0
        ) / len(connected)

        # Loss factor increases with loading (I^2*R relationship)
        return 0.01 + 0.03 * avg_utilization ** 2

    # ------------------------------------------------------------------
    # Congestion cost
    # ------------------------------------------------------------------

    def calculate_congestion_cost(
        self,
        line_results: list[CongestionResult],
        duration_hours: float = 1.0,
    ) -> float:
        """Calculate total congestion cost across all lines.

        Congestion cost = sum(shadow_price * flow * duration) for congested lines.
        """
        total = 0.0
        for r in line_results:
            if r.is_congested:
                total += r.shadow_price_per_mwh * r.flow_mw * duration_hours
        return round(total, 2)

    # ------------------------------------------------------------------
    # FTR valuation
    # ------------------------------------------------------------------

    def value_ftr(
        self,
        source_lmp: float,
        sink_lmp: float,
        mw_quantity: float,
        hours: float,
    ) -> dict:
        """Value a Financial Transmission Right (FTR).

        FTR value = (LMP_sink - LMP_source) * MW * hours
        Positive value = hedges congestion cost for load serving entity
        Negative value = obligation payment
        """
        price_diff = sink_lmp - source_lmp
        value = price_diff * mw_quantity * hours

        return {
            "source_lmp": source_lmp,
            "sink_lmp": sink_lmp,
            "price_differential": round(price_diff, 2),
            "mw_quantity": mw_quantity,
            "hours": hours,
            "ftr_value": round(value, 2),
            "direction": "pay" if value < 0 else "receive",
        }

    # ------------------------------------------------------------------
    # Full report
    # ------------------------------------------------------------------

    def generate_report(
        self,
        zones: list[ZoneData],
        lines: list[TransmissionLine],
    ) -> CongestionReport:
        """Generate a complete congestion analysis report."""
        line_results = self.analyze_all_lines(lines)
        congested = [r for r in line_results if r.is_congested]
        uncongested = [r for r in line_results if not r.is_congested]
        total_cost = self.calculate_congestion_cost(line_results)

        lmps = self.calculate_all_lmps(zones, lines)
        max_util = max((r.utilization_pct for r in line_results), default=0.0)

        recommendations = []
        for r in congested:
            recommendations.append(
                f"Line {r.line_name} ({r.from_zone} -> {r.to_zone}): "
                f"{r.utilization_pct:.1f}% utilized. "
                f"Consider re-dispatch or transmission upgrade."
            )

        if max_util > 95:
            recommendations.append(
                "CRITICAL: Lines near thermal limit. Immediate re-dispatch required."
            )

        lmp_spread = max(l.lmp_total for l in lmps) - min(l.lmp_total for l in lmps) if lmps else 0
        if lmp_spread > 50:
            recommendations.append(
                f"Large LMP spread (${lmp_spread:.2f}/MWh) indicates significant congestion. "
                f"Evaluate transmission investment."
            )

        return CongestionReport(
            timestamp=datetime.utcnow(),
            total_congestion_cost=total_cost,
            congested_lines=congested,
            uncongested_lines=uncongested,
            lmp_by_zone=lmps,
            max_utilization_pct=round(max_util, 2),
            recommendations=recommendations,
        )
