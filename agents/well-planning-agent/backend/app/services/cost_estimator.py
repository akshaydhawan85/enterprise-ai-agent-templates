"""AFE (Authorization for Expenditure) estimation service.

Generates detailed cost estimates, time-depth curves, and cost breakdowns
for drilling programs.
"""

from __future__ import annotations

import random
import string
from typing import Any


# Industry benchmark costs per foot by well type and region
BENCHMARK_COSTS: dict[str, dict[str, float]] = {
    "onshore_vertical": {"cost_per_foot": 150, "days_per_1000ft": 2.5},
    "onshore_deviated": {"cost_per_foot": 250, "days_per_1000ft": 3.5},
    "onshore_horizontal": {"cost_per_foot": 350, "days_per_1000ft": 4.0},
    "offshore_shallow": {"cost_per_foot": 600, "days_per_1000ft": 3.0},
    "offshore_deepwater": {"cost_per_foot": 1200, "days_per_1000ft": 4.5},
}

# Rig rate ranges by type (USD/day)
RIG_RATES: dict[str, dict[str, float]] = {
    "land_conventional": {"min": 15000, "max": 35000},
    "land_pad": {"min": 25000, "max": 55000},
    "jackup": {"min": 80000, "max": 150000},
    "semi_submersible": {"min": 200000, "max": 450000},
    "drillship": {"min": 300000, "max": 600000},
}


class CostEstimator:
    """Generates AFE cost estimates for drilling programs."""

    def generate_afe(
        self,
        total_depth_ft: float,
        drilling_days: float,
        rig_day_rate: float,
        directional_services: float = 0.0,
        mud_chemicals: float = 0.0,
        bits: float = 0.0,
        logging: float = 0.0,
        cementing: float = 0.0,
        casing_tubing: float = 0.0,
        completion: float = 0.0,
        stimulation: float = 0.0,
        facilities: float = 0.0,
        overhead: float = 0.0,
        contingency_percent: float = 15.0,
    ) -> dict[str, Any]:
        """Generate a comprehensive AFE cost estimate.

        Args:
            total_depth_ft: Total measured depth in feet.
            drilling_days: Estimated drilling days.
            rig_day_rate: Rig day rate in USD.
            directional_services: Directional drilling services cost.
            mud_chemicals: Mud and chemical costs.
            bits: Drill bit costs.
            logging: Wireline and LWD logging costs.
            cementing: Cementing services cost.
            casing_tubing: Casing and tubing material costs.
            completion: Completion equipment and services.
            stimulation: Stimulation (fracturing) costs.
            facilities: Surface facilities costs.
            overhead: Engineering, supervision, regulatory overhead.
            contingency_percent: Contingency percentage (0-50%).

        Returns:
            Dict with AFE number, line items, totals, time-depth curve, and breakdown.
        """
        afe_number = self._generate_afe_number()

        # Calculate rig cost
        rig_cost = drilling_days * rig_day_rate

        # Auto-estimate zero-value line items if they are 0
        if mud_chemicals == 0:
            mud_chemicals = self._estimate_mud_cost(total_depth_ft, drilling_days)
        if bits == 0:
            bits = self._estimate_bit_cost(total_depth_ft)
        if logging == 0:
            logging = self._estimate_logging_cost(total_depth_ft)
        if cementing == 0:
            cementing = self._estimate_cementing_cost(total_depth_ft)
        if casing_tubing == 0:
            casing_tubing = self._estimate_casing_cost(total_depth_ft)
        if overhead == 0:
            overhead = self._estimate_overhead(rig_cost)

        # Subtotals by category
        drilling_subtotal = rig_cost + directional_services + mud_chemicals + bits + logging + cementing
        completion_subtotal = casing_tubing + completion + stimulation
        facilities_subtotal = facilities
        overhead_subtotal = overhead

        # Grand total before contingency
        base_total = drilling_subtotal + completion_subtotal + facilities_subtotal + overhead_subtotal

        # Contingency
        contingency_usd = base_total * contingency_percent / 100.0

        # Total with contingency
        total_estimate = base_total + contingency_usd

        # Cost per foot
        cost_per_foot = total_estimate / total_depth_ft if total_depth_ft > 0 else 0

        # Generate time-depth curve
        time_depth_curve = self._generate_time_depth_curve(total_depth_ft, drilling_days)

        # Build cost breakdown
        cost_breakdown = {
            "drilling": {
                "rig_cost": round(rig_cost, 2),
                "directional_services": round(directional_services, 2),
                "mud_chemicals": round(mud_chemicals, 2),
                "bits": round(bits, 2),
                "logging": round(logging, 2),
                "cementing": round(cementing, 2),
                "subtotal": round(drilling_subtotal, 2),
                "percentage_of_total": round(drilling_subtotal / total_estimate * 100, 1) if total_estimate > 0 else 0,
            },
            "completion": {
                "casing_tubing": round(casing_tubing, 2),
                "completion_equipment": round(completion, 2),
                "stimulation": round(stimulation, 2),
                "subtotal": round(completion_subtotal, 2),
                "percentage_of_total": round(completion_subtotal / total_estimate * 100, 1) if total_estimate > 0 else 0,
            },
            "facilities": {
                "surface_facilities": round(facilities, 2),
                "subtotal": round(facilities_subtotal, 2),
                "percentage_of_total": round(facilities_subtotal / total_estimate * 100, 1) if total_estimate > 0 else 0,
            },
            "overhead": {
                "engineering_supervision": round(overhead, 2),
                "subtotal": round(overhead_subtotal, 2),
                "percentage_of_total": round(overhead_subtotal / total_estimate * 100, 1) if total_estimate > 0 else 0,
            },
            "contingency": {
                "percentage": contingency_percent,
                "amount": round(contingency_usd, 2),
            },
        }

        return {
            "afe_number": afe_number,
            "rig_cost_usd": round(rig_cost, 2),
            "contingency_usd": round(contingency_usd, 2),
            "total_estimate_usd": round(total_estimate, 2),
            "cost_per_foot_usd": round(cost_per_foot, 2),
            "base_total_usd": round(base_total, 2),
            "time_depth_curve": time_depth_curve,
            "cost_breakdown": cost_breakdown,
        }

    @staticmethod
    def _generate_afe_number() -> str:
        """Generate a unique AFE number."""
        prefix = "AFE"
        year = "2026"
        seq = "".join(random.choices(string.digits, k=5))
        return f"{prefix}-{year}-{seq}"

    @staticmethod
    def _estimate_mud_cost(total_depth: float, drilling_days: float) -> float:
        """Estimate mud and chemical costs based on depth and drilling days."""
        # Base cost: $800/day for mud engineering + $15/ft for chemicals
        daily_cost = 800 * drilling_days
        depth_cost = 15 * total_depth
        return daily_cost + depth_cost

    @staticmethod
    def _estimate_bit_cost(total_depth: float) -> float:
        """Estimate drill bit costs. Assumes bit change every 3000-5000 ft."""
        bits_needed = max(1, int(total_depth / 4000))
        cost_per_bit = 25000  # Average PDC bit cost
        return bits_needed * cost_per_bit

    @staticmethod
    def _estimate_logging_cost(total_depth: float) -> float:
        """Estimate wireline and LWD logging costs."""
        # LWD: ~$25/ft for standard suite
        # Wireline: ~$50,000 per run, typically 2-3 runs
        lwd_cost = total_depth * 25
        wireline_cost = 50000 * 2
        return lwd_cost + wireline_cost

    @staticmethod
    def _estimate_cementing_cost(total_depth: float) -> float:
        """Estimate cementing costs for all casing strings."""
        # Approximate: $20/ft for cement jobs across all strings
        return total_depth * 20

    @staticmethod
    def _estimate_casing_cost(total_depth: float) -> float:
        """Estimate casing and tubing material costs."""
        # Average casing cost: $40-80/ft depending on grade and size
        return total_depth * 60

    @staticmethod
    def _estimate_overhead(rig_cost: float) -> float:
        """Estimate overhead costs as percentage of rig cost."""
        return rig_cost * 0.08  # 8% of rig cost

    def _generate_time_depth_curve(
        self, total_depth: float, total_days: float
    ) -> list[dict[str, Any]]:
        """Generate a planned time-depth curve.

        Models the typical drilling progress with slower rates at start (surface hole),
        faster in the middle, and slower again near TD. Includes flat time for
        casing runs, logging, and cementing.
        """
        curve: list[dict[str, Any]] = []
        curve.append({"day": 0.0, "depth_ft": 0.0, "activity": "Rig up / spud"})

        # Define drilling phases with relative rates
        phases = [
            {"name": "Surface hole", "depth_fraction": 0.10, "day_fraction": 0.15, "rop_mult": 0.8},
            {"name": "Surface casing", "depth_fraction": 0.00, "day_fraction": 0.05, "rop_mult": 0.0},  # flat time
            {"name": "Intermediate hole", "depth_fraction": 0.35, "day_fraction": 0.25, "rop_mult": 1.2},
            {"name": "Intermediate casing", "depth_fraction": 0.00, "day_fraction": 0.08, "rop_mult": 0.0},
            {"name": "Production hole", "depth_fraction": 0.40, "day_fraction": 0.25, "rop_mult": 1.0},
            {"name": "Production casing + logging", "depth_fraction": 0.00, "day_fraction": 0.07, "rop_mult": 0.0},
            {"name": "Final section / lateral", "depth_fraction": 0.15, "day_fraction": 0.10, "rop_mult": 0.9},
            {"name": "Completion / rig down", "depth_fraction": 0.00, "day_fraction": 0.05, "rop_mult": 0.0},
        ]

        current_day = 0.0
        current_depth = 0.0

        for phase in phases:
            phase_days = total_days * phase["day_fraction"]
            phase_depth = total_depth * phase["depth_fraction"]

            if phase["rop_mult"] == 0.0:
                # Flat time (casing, logging, etc.)
                current_day += phase_days
                curve.append({
                    "day": round(current_day, 1),
                    "depth_ft": round(current_depth, 0),
                    "activity": phase["name"],
                })
            else:
                # Drilling phase - add intermediate points
                steps = max(3, int(phase_days))
                day_step = phase_days / steps
                depth_step = phase_depth / steps

                for _ in range(steps):
                    current_day += day_step
                    current_depth += depth_step
                    curve.append({
                        "day": round(current_day, 1),
                        "depth_ft": round(min(current_depth, total_depth), 0),
                        "activity": phase["name"],
                    })

        return curve

    @staticmethod
    def compute_npt_cost(
        npt_hours: float,
        rig_day_rate: float,
        spread_rate_multiplier: float = 1.5,
    ) -> dict[str, Any]:
        """Calculate the cost of nonproductive time (NPT).

        Spread rate includes rig rate plus all daily operational costs,
        typically 1.3-1.8x the rig day rate.

        Args:
            npt_hours: Hours of nonproductive time.
            rig_day_rate: Rig day rate in USD.
            spread_rate_multiplier: Multiplier for total daily spread rate.

        Returns:
            Dict with NPT cost analysis.
        """
        spread_rate = rig_day_rate * spread_rate_multiplier
        npt_days = npt_hours / 24.0
        npt_cost = npt_days * spread_rate

        return {
            "npt_hours": npt_hours,
            "npt_days": round(npt_days, 2),
            "rig_day_rate_usd": rig_day_rate,
            "spread_rate_usd_per_day": round(spread_rate, 2),
            "total_npt_cost_usd": round(npt_cost, 2),
        }

    @staticmethod
    def compare_estimates(
        estimates: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Compare multiple cost estimates and provide variance analysis.

        Args:
            estimates: List of cost estimate dicts from generate_afe.

        Returns:
            Dict with comparison statistics and variance data.
        """
        if not estimates:
            return {"error": "No estimates to compare"}

        totals = [e["total_estimate_usd"] for e in estimates]
        avg_total = sum(totals) / len(totals)
        min_total = min(totals)
        max_total = max(totals)

        return {
            "count": len(estimates),
            "average_total_usd": round(avg_total, 2),
            "min_total_usd": round(min_total, 2),
            "max_total_usd": round(max_total, 2),
            "range_usd": round(max_total - min_total, 2),
            "variance_percent": round((max_total - min_total) / avg_total * 100, 1) if avg_total > 0 else 0,
            "afe_numbers": [e.get("afe_number", "N/A") for e in estimates],
        }
