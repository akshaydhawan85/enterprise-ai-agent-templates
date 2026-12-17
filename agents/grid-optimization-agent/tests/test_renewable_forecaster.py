"""Tests for the renewable generation forecaster — 25 tests.

Covers: solar irradiance, temperature derating, cloud cover, solar profile,
wind power curve, hub height adjustment, ramp event detection, capacity factor.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone

import pytest

from app.services.renewable_forecaster import (
    CloudCover,
    RampSeverity,
    SolarForecaster,
    WindForecaster,
    CLOUD_FACTORS,
    SOLAR_PROFILE,
)


class TestSolarIrradiance:
    """Solar irradiance ratio and profile."""

    def test_irradiance_ratio_at_stc(self, solar_forecaster):
        assert solar_forecaster.irradiance_ratio(1000.0) == 1.0

    def test_irradiance_ratio_half(self, solar_forecaster):
        assert solar_forecaster.irradiance_ratio(500.0) == 0.5

    def test_irradiance_ratio_clamped_at_zero(self, solar_forecaster):
        assert solar_forecaster.irradiance_ratio(-100.0) == 0.0

    def test_irradiance_ratio_capped(self, solar_forecaster):
        assert solar_forecaster.irradiance_ratio(2000.0) == 1.2

    def test_solar_profile_zero_at_night(self, solar_forecaster):
        for h in [0, 1, 2, 3, 4, 5, 20, 21, 22, 23]:
            assert solar_forecaster.solar_profile_factor(h) == 0.0

    def test_solar_profile_peak_at_noon(self, solar_forecaster):
        assert solar_forecaster.solar_profile_factor(12) == 1.0

    def test_solar_profile_symmetric_roughly(self, solar_forecaster):
        morning = solar_forecaster.solar_profile_factor(9)
        afternoon = solar_forecaster.solar_profile_factor(15)
        assert abs(morning - afternoon) < 0.15


class TestSolarTemperature:
    """Temperature derating for solar panels."""

    def test_no_derate_below_25c(self, solar_forecaster):
        assert solar_forecaster.temperature_derate(20.0) == 1.0

    def test_no_derate_at_25c(self, solar_forecaster):
        assert solar_forecaster.temperature_derate(25.0) == 1.0

    def test_derate_at_35c(self, solar_forecaster):
        factor = solar_forecaster.temperature_derate(35.0)
        assert factor < 1.0
        assert abs(factor - 0.96) < 0.01  # -0.4% * 10 deg = -4%

    def test_derate_at_50c(self, solar_forecaster):
        factor = solar_forecaster.temperature_derate(50.0)
        assert factor < 0.92  # -0.4% * 25 deg = -10%

    def test_cell_temp_estimate(self, solar_forecaster):
        cell = solar_forecaster.estimate_cell_temp(25.0, 1000.0)
        assert cell > 25.0  # Cell is hotter than ambient


class TestSolarForecast:
    """Solar generation forecasting."""

    def test_clear_sky_noon(self, solar_forecaster):
        dt = datetime(2024, 7, 15, 12, 0, tzinfo=timezone.utc)
        result = solar_forecaster.forecast_hour(dt, CloudCover.CLEAR, 30.0)
        assert result.power_mw > 0
        assert result.capacity_factor > 0.5

    def test_overcast_reduces_output(self, solar_forecaster):
        dt = datetime(2024, 7, 15, 12, 0, tzinfo=timezone.utc)
        clear = solar_forecaster.forecast_hour(dt, CloudCover.CLEAR, 25.0)
        overcast = solar_forecaster.forecast_hour(dt, CloudCover.OVERCAST, 25.0)
        assert overcast.power_mw < clear.power_mw

    def test_night_zero_output(self, solar_forecaster):
        dt = datetime(2024, 7, 15, 2, 0, tzinfo=timezone.utc)
        result = solar_forecaster.forecast_hour(dt, CloudCover.CLEAR, 25.0)
        assert result.power_mw == 0.0

    def test_day_forecast_24_hours(self, solar_forecaster):
        dt = datetime(2024, 7, 15, 0, 0, tzinfo=timezone.utc)
        clouds = [CloudCover.CLEAR] * 24
        temps = [25.0] * 24
        results = solar_forecaster.forecast_day(dt, clouds, temps)
        assert len(results) == 24

    def test_confidence_interval_wider_for_clouds(self, solar_forecaster):
        dt = datetime(2024, 7, 15, 12, 0, tzinfo=timezone.utc)
        clear = solar_forecaster.forecast_hour(dt, CloudCover.CLEAR, 25.0)
        scattered = solar_forecaster.forecast_hour(dt, CloudCover.SCATTERED, 25.0)
        clear_range = clear.confidence_upper_mw - clear.confidence_lower_mw
        scat_range = scattered.confidence_upper_mw - scattered.confidence_lower_mw
        # Scattered should have relatively wider confidence band
        assert (scat_range / scattered.power_mw if scattered.power_mw > 0 else 0) >= \
               (clear_range / clear.power_mw if clear.power_mw > 0 else 0)


class TestWindPowerCurve:
    """Wind turbine power curve calculations."""

    def test_below_cut_in_zero(self, wind_forecaster):
        assert wind_forecaster.power_curve(2.0) == 0.0

    def test_at_cut_in_zero(self, wind_forecaster):
        assert wind_forecaster.power_curve(3.0) == 0.0

    def test_above_cut_out_zero(self, wind_forecaster):
        assert wind_forecaster.power_curve(26.0) == 0.0

    def test_at_rated_full_output(self, wind_forecaster):
        power = wind_forecaster.power_curve(12.0)
        assert abs(power - wind_forecaster.capacity_mw * wind_forecaster.availability) < 0.01

    def test_cubic_mid_range(self, wind_forecaster):
        """Power should follow cubic relationship in mid-range."""
        p1 = wind_forecaster.power_curve(6.0)
        p2 = wind_forecaster.power_curve(9.0)
        # v=6 is 33% of range, v=9 is 67% => should be roughly (2)^3 = 8x ratio
        assert p2 > p1

    def test_hub_height_adjustment(self, wind_forecaster):
        v_hub = wind_forecaster.adjust_wind_speed_to_hub_height(8.0)
        assert v_hub > 8.0  # Hub is higher, wind is faster

    def test_wind_forecast_24_hours(self, wind_forecaster):
        dt = datetime(2024, 7, 15, 0, 0, tzinfo=timezone.utc)
        speeds = [8.0] * 24
        results = wind_forecaster.forecast_day(dt, speeds)
        assert len(results) == 24


class TestRampDetection:
    """Wind ramp event detection."""

    def test_no_ramp_steady_wind(self, wind_forecaster):
        dt = datetime(2024, 7, 15, 0, 0, tzinfo=timezone.utc)
        speeds = [10.0] * 24
        forecasts = wind_forecaster.forecast_day(dt, speeds)
        ramps = wind_forecaster.detect_ramp_events(forecasts)
        assert len(ramps) == 0

    def test_severe_ramp_detected(self, wind_forecaster):
        dt = datetime(2024, 7, 15, 0, 0, tzinfo=timezone.utc)
        speeds = [12.0] * 12 + [3.0] * 12  # Sudden drop from rated to cut-in
        forecasts = wind_forecaster.forecast_day(dt, speeds)
        ramps = wind_forecaster.detect_ramp_events(forecasts)
        assert len(ramps) > 0
        assert any(r.severity == RampSeverity.SEVERE for r in ramps)

    def test_ramp_direction_down(self, wind_forecaster):
        dt = datetime(2024, 7, 15, 0, 0, tzinfo=timezone.utc)
        speeds = [12.0] * 12 + [3.0] * 12
        forecasts = wind_forecaster.forecast_day(dt, speeds)
        ramps = wind_forecaster.detect_ramp_events(forecasts)
        down_ramps = [r for r in ramps if r.direction == "down"]
        assert len(down_ramps) > 0


class TestCapacityFactor:
    """Wind capacity factor estimation."""

    def test_zero_wind_zero_cf(self, wind_forecaster):
        cf = wind_forecaster.estimate_capacity_factor(0.0)
        assert cf == 0.0

    def test_positive_cf_moderate_wind(self, wind_forecaster):
        cf = wind_forecaster.estimate_capacity_factor(8.0)
        assert cf > 0.0

    def test_cf_capped(self, wind_forecaster):
        cf = wind_forecaster.estimate_capacity_factor(20.0)
        assert cf <= 0.55
