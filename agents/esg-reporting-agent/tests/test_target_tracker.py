"""Tests for SBTi target tracking service (20+ tests)."""

import pytest
from app.services.target_tracker import TargetTracker, SBTI_PATHWAYS, SECTOR_PATHWAYS


class TestProgressCalculation:
    def test_zero_progress(self, target_tracker):
        pct = target_tracker.calculate_progress(2020, 10000, 2030, 5000, 10000)
        assert pct == 0.0

    def test_full_progress(self, target_tracker):
        pct = target_tracker.calculate_progress(2020, 10000, 2030, 5000, 5000)
        assert pct == 100.0

    def test_half_progress(self, target_tracker):
        pct = target_tracker.calculate_progress(2020, 10000, 2030, 5000, 7500)
        assert pct == 50.0

    def test_exceeded_target(self, target_tracker):
        pct = target_tracker.calculate_progress(2020, 10000, 2030, 5000, 3000)
        assert pct > 100

    def test_negative_progress_clamped(self, target_tracker):
        pct = target_tracker.calculate_progress(2020, 10000, 2030, 5000, 12000)
        assert pct == 0.0

    def test_equal_base_and_target(self, target_tracker):
        pct = target_tracker.calculate_progress(2020, 5000, 2030, 5000, 5000)
        assert pct == 100.0


class TestLinearTrajectory:
    def test_trajectory_points(self, target_tracker):
        trajectory = target_tracker.calculate_linear_trajectory(2020, 10000, 2030, 5000)
        assert len(trajectory) == 11
        assert trajectory[0].required_value == 10000
        assert trajectory[-1].required_value == 5000

    def test_trajectory_with_actuals(self, target_tracker):
        actuals = {2020: 10000, 2022: 8500, 2024: 7200}
        trajectory = target_tracker.calculate_linear_trajectory(2020, 10000, 2030, 5000, actuals)
        pt_2022 = next(p for p in trajectory if p.year == 2022)
        assert pt_2022.actual_value == 8500
        assert pt_2022.variance is not None

    def test_trajectory_on_track(self, target_tracker):
        actuals = {2020: 10000, 2025: 7000}
        trajectory = target_tracker.calculate_linear_trajectory(2020, 10000, 2030, 5000, actuals)
        pt = next(p for p in trajectory if p.year == 2025)
        assert pt.on_track is True  # 7000 < 7500 required

    def test_trajectory_off_track(self, target_tracker):
        actuals = {2020: 10000, 2025: 8500}
        trajectory = target_tracker.calculate_linear_trajectory(2020, 10000, 2030, 5000, actuals)
        pt = next(p for p in trajectory if p.year == 2025)
        assert pt.on_track is False


class TestSBTiTrajectory:
    def test_1_5c_pathway(self, target_tracker):
        trajectory = target_tracker.calculate_sbti_trajectory(2020, 10000, "1.5C", 2030)
        assert len(trajectory) == 11
        assert trajectory[-1].required_value < trajectory[0].required_value

    def test_1_5c_annual_reduction(self, target_tracker):
        trajectory = target_tracker.calculate_sbti_trajectory(2020, 10000, "1.5C", 2030)
        reduction = 1 - (trajectory[1].required_value / trajectory[0].required_value)
        assert abs(reduction - 0.042) < 0.001

    def test_2c_less_aggressive(self, target_tracker):
        t15 = target_tracker.calculate_sbti_trajectory(2020, 10000, "1.5C", 2030)
        t2c = target_tracker.calculate_sbti_trajectory(2020, 10000, "2C", 2030)
        assert t2c[-1].required_value > t15[-1].required_value

    def test_unknown_pathway_raises(self, target_tracker):
        with pytest.raises(ValueError, match="Unknown pathway"):
            target_tracker.calculate_sbti_trajectory(2020, 10000, "4C")


class TestSectorTrajectory:
    def test_power_sector(self, target_tracker):
        trajectory = target_tracker.calculate_sector_trajectory("power")
        assert trajectory[0].required_value > 0
        assert trajectory[-1].required_value < trajectory[0].required_value

    def test_cement_sector(self, target_tracker):
        trajectory = target_tracker.calculate_sector_trajectory("cement", production_value=1000000)
        assert len(trajectory) > 0

    def test_unknown_sector_raises(self, target_tracker):
        with pytest.raises(ValueError, match="Unknown sector"):
            target_tracker.calculate_sector_trajectory("antimatter")


class TestCarbonBudget:
    def test_budget_calculation(self, target_tracker):
        budget = target_tracker.calculate_carbon_budget(2020, 10000, 2030, 5000, 30000, 2024)
        assert budget["total_budget"] > 0
        assert budget["remaining"] >= 0
        assert budget["pct_used"] > 0

    def test_budget_exhausted(self, target_tracker):
        budget = target_tracker.calculate_carbon_budget(2020, 10000, 2030, 5000, 100000, 2024)
        assert budget["remaining"] == 0

    def test_budget_years_remaining(self, target_tracker):
        budget = target_tracker.calculate_carbon_budget(2020, 10000, 2030, 5000, 0, 2025)
        assert budget["years_remaining"] == 5


class TestTargetAnalysis:
    def test_on_track_target(self, target_tracker):
        result = target_tracker.analyze_target(
            target_name="Test", base_year=2020, base_value=10000,
            target_year=2030, target_value=5000, current_value=7000,
            current_year=2025, unit="tCO2e",
        )
        assert result.progress_pct > 0
        assert result.years_remaining == 5
        assert result.required_annual_reduction > 0

    def test_achieved_target(self, target_tracker):
        result = target_tracker.analyze_target(
            target_name="Test", base_year=2020, base_value=10000,
            target_year=2030, target_value=5000, current_value=4000,
            current_year=2025, unit="tCO2e",
        )
        assert result.status == "achieved"
        assert result.progress_pct > 100

    def test_off_track_target(self, target_tracker):
        result = target_tracker.analyze_target(
            target_name="Test", base_year=2020, base_value=10000,
            target_year=2030, target_value=5000, current_value=9500,
            current_year=2028, unit="tCO2e",
        )
        assert result.status in ("off_track", "at_risk")
        assert result.acceleration_needed > 0

    def test_trajectory_included(self, target_tracker):
        result = target_tracker.analyze_target(
            target_name="Test", base_year=2020, base_value=10000,
            target_year=2030, target_value=5000, current_value=7000,
            current_year=2025,
        )
        assert len(result.trajectory) > 0


class TestPortfolioAnalysis:
    def test_portfolio(self, target_tracker, sample_targets):
        portfolio = target_tracker.analyze_portfolio(sample_targets)
        assert portfolio.total_targets == 2
        assert portfolio.overall_progress_pct > 0

    def test_status_counts(self, target_tracker, sample_targets):
        portfolio = target_tracker.analyze_portfolio(sample_targets)
        total = portfolio.on_track_count + portfolio.at_risk_count + portfolio.off_track_count + portfolio.achieved_count
        assert total == portfolio.total_targets


class TestSBTiValidation:
    def test_valid_target(self, target_tracker):
        result = target_tracker.validate_sbti_alignment(2020, 10000, 2030, 5000, pathway="1.5C")
        # 50% reduction over 10 years should be sufficient for 1.5C
        assert result["valid"] is True

    def test_insufficient_ambition(self, target_tracker):
        result = target_tracker.validate_sbti_alignment(2020, 10000, 2030, 9000, pathway="1.5C")
        assert result["valid"] is False
        assert len(result["errors"]) > 0

    def test_too_short_timeframe(self, target_tracker):
        result = target_tracker.validate_sbti_alignment(2024, 10000, 2026, 5000, pathway="1.5C")
        assert result["valid"] is False

    def test_projections(self, target_tracker):
        projections = target_tracker.project_future_emissions(10000, 0.042, 10, 2024)
        assert len(projections) == 11
        assert projections[-1]["projected_emissions"] < projections[0]["projected_emissions"]
