"""SBTi-aligned target setting and progress tracking.

Supports absolute and intensity targets with 1.5C pathway alignment,
linear and required trajectory calculation, and carbon budget tracking.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


# ---------------------------------------------------------------------------
# SBTi pathway parameters
# ---------------------------------------------------------------------------

# Annual reduction rates for 1.5C alignment (absolute contraction approach)
SBTI_PATHWAYS: dict[str, dict[str, float]] = {
    "1.5C": {
        "annual_reduction_rate": 0.042,  # 4.2% per year
        "2030_reduction_from_2020": 0.42,  # 42% reduction by 2030
        "2050_reduction_from_2020": 0.90,  # 90% reduction by 2050
    },
    "well_below_2C": {
        "annual_reduction_rate": 0.025,  # 2.5% per year
        "2030_reduction_from_2020": 0.25,
        "2050_reduction_from_2020": 0.75,
    },
    "2C": {
        "annual_reduction_rate": 0.015,  # 1.5% per year
        "2030_reduction_from_2020": 0.15,
        "2050_reduction_from_2020": 0.50,
    },
}

# Sector-specific decarbonization pathways (SDA)
SECTOR_PATHWAYS: dict[str, dict[str, float]] = {
    "power": {"intensity_2020": 0.45, "intensity_2030": 0.14, "intensity_2050": 0.00, "unit": "tCO2/MWh"},
    "steel": {"intensity_2020": 1.81, "intensity_2030": 1.20, "intensity_2050": 0.10, "unit": "tCO2/t_steel"},
    "cement": {"intensity_2020": 0.60, "intensity_2030": 0.47, "intensity_2050": 0.12, "unit": "tCO2/t_cement"},
    "transport": {"intensity_2020": 0.12, "intensity_2030": 0.08, "intensity_2050": 0.01, "unit": "tCO2/pkm"},
    "buildings": {"intensity_2020": 0.035, "intensity_2030": 0.020, "intensity_2050": 0.002, "unit": "tCO2/m2"},
}


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------

@dataclass
class TrajectoryPoint:
    """A single point on the target trajectory."""
    year: int
    required_value: float
    actual_value: Optional[float] = None
    variance: Optional[float] = None
    on_track: Optional[bool] = None


@dataclass
class TargetProgress:
    """Detailed progress analysis for a single target."""
    target_name: str
    target_type: str  # absolute | intensity
    base_year: int
    base_value: float
    target_year: int
    target_value: float
    current_year: int
    current_value: float
    unit: str
    progress_pct: float
    status: str  # on_track, at_risk, off_track, achieved
    years_elapsed: int
    years_remaining: int
    required_annual_reduction: float
    actual_annual_reduction: float
    on_trajectory: bool
    trajectory: list[TrajectoryPoint]
    carbon_budget_remaining: Optional[float]
    sbti_aligned: bool
    pathway: Optional[str]
    gap_to_trajectory: float
    acceleration_needed: float


@dataclass
class PortfolioProgress:
    """Progress across all targets."""
    total_targets: int
    on_track_count: int
    at_risk_count: int
    off_track_count: int
    achieved_count: int
    overall_progress_pct: float
    targets: list[TargetProgress]


# ---------------------------------------------------------------------------
# Tracker
# ---------------------------------------------------------------------------

class TargetTracker:
    """SBTi-aligned target tracking and progress calculation."""

    def calculate_progress(
        self,
        base_year: int,
        base_value: float,
        target_year: int,
        target_value: float,
        current_value: float,
        current_year: Optional[int] = None,
    ) -> float:
        """Calculate progress percentage toward a target.

        Formula: (base_value - current_value) / (base_value - target_value) * 100

        Returns a percentage (can exceed 100 if target achieved/exceeded).
        """
        if current_year is None:
            current_year = datetime.now(timezone.utc).year

        if base_value == target_value:
            return 100.0 if current_value <= target_value else 0.0

        progress = ((base_value - current_value) / (base_value - target_value)) * 100
        return round(max(0.0, progress), 2)

    def calculate_linear_trajectory(
        self,
        base_year: int,
        base_value: float,
        target_year: int,
        target_value: float,
        actual_values: Optional[dict[int, float]] = None,
    ) -> list[TrajectoryPoint]:
        """Calculate linear reduction trajectory from base year to target year.

        Args:
            base_year: Starting year.
            base_value: Starting emissions value.
            target_year: Target year.
            target_value: Target emissions value.
            actual_values: Dict mapping year to actual emissions values.
        """
        if actual_values is None:
            actual_values = {}

        years = target_year - base_year
        if years <= 0:
            return []

        annual_reduction = (base_value - target_value) / years
        points: list[TrajectoryPoint] = []

        for y in range(base_year, target_year + 1):
            years_from_base = y - base_year
            required = base_value - (annual_reduction * years_from_base)
            actual = actual_values.get(y)

            point = TrajectoryPoint(
                year=y,
                required_value=round(required, 4),
                actual_value=round(actual, 4) if actual is not None else None,
            )
            if actual is not None:
                point.variance = round(actual - required, 4)
                point.on_track = actual <= required
            points.append(point)

        return points

    def calculate_sbti_trajectory(
        self,
        base_year: int,
        base_value: float,
        pathway: str = "1.5C",
        target_year: Optional[int] = None,
    ) -> list[TrajectoryPoint]:
        """Calculate SBTi-aligned trajectory using compound reduction.

        Args:
            base_year: Starting year.
            base_value: Starting emissions value.
            pathway: SBTi pathway (1.5C, well_below_2C, 2C).
            target_year: End year (defaults to 2050).
        """
        if target_year is None:
            target_year = 2050

        pathway_params = SBTI_PATHWAYS.get(pathway)
        if pathway_params is None:
            raise ValueError(f"Unknown pathway: {pathway}. Valid: {list(SBTI_PATHWAYS.keys())}")

        rate = pathway_params["annual_reduction_rate"]
        points: list[TrajectoryPoint] = []

        for y in range(base_year, target_year + 1):
            years_from_base = y - base_year
            required = base_value * ((1 - rate) ** years_from_base)
            points.append(TrajectoryPoint(year=y, required_value=round(required, 4)))

        return points

    def calculate_sector_trajectory(
        self,
        sector: str,
        base_year: int = 2020,
        production_value: float = 1.0,
        target_year: int = 2050,
    ) -> list[TrajectoryPoint]:
        """Calculate sector decarbonization approach (SDA) trajectory.

        Args:
            sector: Industry sector.
            production_value: Annual production in sector-specific units.
            base_year: Starting year.
            target_year: End year.
        """
        pathway = SECTOR_PATHWAYS.get(sector.lower())
        if pathway is None:
            raise ValueError(f"Unknown sector: {sector}. Valid: {list(SECTOR_PATHWAYS.keys())}")

        # Linear interpolation between known pathway points
        points: list[TrajectoryPoint] = []
        i_2020 = pathway["intensity_2020"]
        i_2030 = pathway["intensity_2030"]
        i_2050 = pathway["intensity_2050"]

        for y in range(base_year, target_year + 1):
            if y <= 2030:
                t = (y - 2020) / 10 if y >= 2020 else 0
                intensity = i_2020 + (i_2030 - i_2020) * t
            else:
                t = (y - 2030) / 20
                intensity = i_2030 + (i_2050 - i_2030) * t

            required_emissions = intensity * production_value
            points.append(TrajectoryPoint(year=y, required_value=round(required_emissions, 4)))

        return points

    def calculate_carbon_budget(
        self,
        base_year: int,
        base_value: float,
        target_year: int,
        target_value: float,
        cumulative_emissions: float,
        current_year: Optional[int] = None,
    ) -> dict[str, float]:
        """Calculate remaining carbon budget.

        The carbon budget is the total cumulative emissions allowed between
        base year and target year while staying on the linear trajectory.
        """
        if current_year is None:
            current_year = datetime.now(timezone.utc).year

        total_years = target_year - base_year
        if total_years <= 0:
            return {"total_budget": 0, "used": cumulative_emissions, "remaining": 0}

        # Total budget = trapezoid area under linear trajectory
        total_budget = (base_value + target_value) / 2 * total_years

        remaining = max(0, total_budget - cumulative_emissions)
        years_remaining = max(0, target_year - current_year)
        annual_budget = remaining / years_remaining if years_remaining > 0 else 0

        return {
            "total_budget": round(total_budget, 4),
            "used": round(cumulative_emissions, 4),
            "remaining": round(remaining, 4),
            "pct_used": round((cumulative_emissions / total_budget) * 100, 2) if total_budget > 0 else 0,
            "years_remaining": years_remaining,
            "annual_budget_remaining": round(annual_budget, 4),
        }

    def determine_status(
        self,
        progress_pct: float,
        on_trajectory: bool,
        years_remaining: int,
        gap_to_trajectory: float,
    ) -> str:
        """Determine target status based on progress metrics.

        Returns one of: achieved, on_track, at_risk, off_track.
        """
        if progress_pct >= 100:
            return "achieved"
        if on_trajectory and gap_to_trajectory <= 0:
            return "on_track"
        if gap_to_trajectory <= 0.05 * progress_pct or years_remaining > 5:
            return "at_risk"
        return "off_track"

    def analyze_target(
        self,
        target_name: str,
        base_year: int,
        base_value: float,
        target_year: int,
        target_value: float,
        current_value: float,
        current_year: Optional[int] = None,
        target_type: str = "absolute",
        unit: str = "tCO2e",
        sbti_aligned: bool = False,
        pathway: Optional[str] = None,
        actual_values: Optional[dict[int, float]] = None,
        cumulative_emissions: Optional[float] = None,
    ) -> TargetProgress:
        """Comprehensive analysis of a single target.

        Args:
            target_name: Human-readable target name.
            base_year: Base year for the target.
            base_value: Base year emissions value.
            target_year: Target year.
            target_value: Target emissions value.
            current_value: Current year emissions value.
            current_year: Current reporting year.
            target_type: absolute | intensity.
            unit: Unit of measurement.
            sbti_aligned: Whether target is SBTi-validated.
            pathway: SBTi pathway if aligned.
            actual_values: Historical values by year.
            cumulative_emissions: Total emissions since base year.
        """
        if current_year is None:
            current_year = datetime.now(timezone.utc).year

        years_elapsed = current_year - base_year
        years_remaining = max(0, target_year - current_year)

        # Progress
        progress = self.calculate_progress(
            base_year, base_value, target_year, target_value, current_value
        )

        # Trajectory
        trajectory = self.calculate_linear_trajectory(
            base_year, base_value, target_year, target_value, actual_values
        )

        # Required vs actual annual reduction
        total_years = target_year - base_year
        required_total_reduction = base_value - target_value
        required_annual = required_total_reduction / total_years if total_years > 0 else 0
        actual_total_reduction = base_value - current_value
        actual_annual = actual_total_reduction / years_elapsed if years_elapsed > 0 else 0

        # Gap to trajectory
        if trajectory and years_elapsed < len(trajectory):
            expected_now = trajectory[years_elapsed].required_value
            gap = current_value - expected_now
        else:
            gap = 0.0

        on_trajectory = gap <= 0

        # Acceleration needed: additional annual reduction needed to get back on track
        if years_remaining > 0 and gap > 0:
            acceleration = gap / years_remaining
        else:
            acceleration = 0.0

        # Carbon budget
        carbon_budget = None
        if cumulative_emissions is not None:
            budget = self.calculate_carbon_budget(
                base_year, base_value, target_year, target_value,
                cumulative_emissions, current_year,
            )
            carbon_budget = budget["remaining"]

        status = self.determine_status(progress, on_trajectory, years_remaining, gap)

        return TargetProgress(
            target_name=target_name,
            target_type=target_type,
            base_year=base_year,
            base_value=base_value,
            target_year=target_year,
            target_value=target_value,
            current_year=current_year,
            current_value=current_value,
            unit=unit,
            progress_pct=progress,
            status=status,
            years_elapsed=years_elapsed,
            years_remaining=years_remaining,
            required_annual_reduction=round(required_annual, 4),
            actual_annual_reduction=round(actual_annual, 4),
            on_trajectory=on_trajectory,
            trajectory=trajectory,
            carbon_budget_remaining=round(carbon_budget, 4) if carbon_budget is not None else None,
            sbti_aligned=sbti_aligned,
            pathway=pathway,
            gap_to_trajectory=round(gap, 4),
            acceleration_needed=round(acceleration, 4),
        )

    def analyze_portfolio(
        self, targets: list[dict[str, Any]]
    ) -> PortfolioProgress:
        """Analyze progress across a portfolio of targets.

        Args:
            targets: List of target dicts with the same keys as analyze_target.
        """
        results: list[TargetProgress] = []
        for t in targets:
            result = self.analyze_target(**t)
            results.append(result)

        on_track = sum(1 for r in results if r.status == "on_track")
        at_risk = sum(1 for r in results if r.status == "at_risk")
        off_track = sum(1 for r in results if r.status == "off_track")
        achieved = sum(1 for r in results if r.status == "achieved")

        avg_progress = (
            sum(r.progress_pct for r in results) / len(results)
            if results
            else 0.0
        )

        return PortfolioProgress(
            total_targets=len(results),
            on_track_count=on_track,
            at_risk_count=at_risk,
            off_track_count=off_track,
            achieved_count=achieved,
            overall_progress_pct=round(avg_progress, 2),
            targets=results,
        )

    def validate_sbti_alignment(
        self,
        base_year: int,
        base_value: float,
        target_year: int,
        target_value: float,
        scope_coverage: str = "scope_1_2",
        pathway: str = "1.5C",
    ) -> dict[str, Any]:
        """Validate whether a target meets SBTi minimum criteria.

        SBTi requirements:
        - Near-term targets: 5-10 years from submission
        - Must cover at least Scope 1 + 2
        - Minimum ambition level depends on pathway
        """
        pathway_params = SBTI_PATHWAYS.get(pathway)
        if pathway_params is None:
            return {"valid": False, "errors": [f"Unknown pathway: {pathway}"]}

        errors: list[str] = []
        warnings: list[str] = []

        # Check timeframe
        years = target_year - base_year
        if years < 5:
            errors.append(f"Target timeframe ({years} years) is less than SBTi minimum of 5 years")
        if years > 15:
            warnings.append(f"Target timeframe ({years} years) exceeds typical SBTi near-term range of 5-10 years")

        # Check ambition
        total_reduction_pct = (base_value - target_value) / base_value if base_value > 0 else 0
        required_reduction = 1 - ((1 - pathway_params["annual_reduction_rate"]) ** years)

        if total_reduction_pct < required_reduction:
            errors.append(
                f"Target reduction ({total_reduction_pct:.1%}) is below {pathway} pathway requirement ({required_reduction:.1%} over {years} years)"
            )

        # Check scope coverage
        if scope_coverage not in ("scope_1_2", "scope_1_2_3"):
            errors.append("SBTi requires targets to cover at least Scope 1 and 2")

        # Check base year
        current_year = datetime.now(timezone.utc).year
        if base_year < current_year - 5:
            warnings.append(f"Base year ({base_year}) is more than 5 years old; SBTi recommends recent base years")

        return {
            "valid": len(errors) == 0,
            "pathway": pathway,
            "required_annual_reduction": pathway_params["annual_reduction_rate"],
            "actual_annual_reduction": total_reduction_pct / years if years > 0 else 0,
            "total_reduction_pct": round(total_reduction_pct * 100, 2),
            "required_total_reduction_pct": round(required_reduction * 100, 2),
            "errors": errors,
            "warnings": warnings,
        }

    def project_future_emissions(
        self,
        current_value: float,
        annual_reduction_rate: float,
        years_forward: int = 10,
        current_year: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        """Project future emissions based on current reduction rate.

        Args:
            current_value: Current annual emissions.
            annual_reduction_rate: Annual reduction rate (e.g., 0.042 for 4.2%).
            years_forward: Number of years to project.
            current_year: Starting year.
        """
        if current_year is None:
            current_year = datetime.now(timezone.utc).year

        projections = []
        value = current_value
        for i in range(years_forward + 1):
            projections.append({
                "year": current_year + i,
                "projected_emissions": round(value, 4),
                "cumulative_reduction_pct": round((1 - value / current_value) * 100, 2) if i > 0 else 0,
            })
            value *= (1 - annual_reduction_rate)

        return projections
