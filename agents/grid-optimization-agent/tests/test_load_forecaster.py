"""Tests for the load forecasting service — 30 tests.

Covers: HDD/CDD calculation, temperature regression, hourly shapes,
day type classification, seasonal adjustment, day-ahead forecast,
week-ahead forecast, peak forecast, accuracy metrics, DST handling.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone

import pytest

from app.services.load_forecaster import (
    DayType,
    LoadForecaster,
    Season,
    TemperatureCoefficients,
    WEEKDAY_SHAPE,
    WEEKEND_SHAPE,
    HOLIDAY_SHAPE,
)


class TestHDDCDD:
    """Heating and cooling degree day calculations."""

    def test_hdd_below_base(self, load_forecaster):
        assert load_forecaster.calculate_hdd(30.0) == 35.0

    def test_hdd_at_base(self, load_forecaster):
        assert load_forecaster.calculate_hdd(65.0) == 0.0

    def test_hdd_above_base(self, load_forecaster):
        assert load_forecaster.calculate_hdd(80.0) == 0.0

    def test_cdd_below_base(self, load_forecaster):
        assert load_forecaster.calculate_cdd(50.0) == 0.0

    def test_cdd_at_base(self, load_forecaster):
        assert load_forecaster.calculate_cdd(65.0) == 0.0

    def test_cdd_above_base(self, load_forecaster):
        assert load_forecaster.calculate_cdd(95.0) == 30.0

    def test_hdd_extreme_cold(self, load_forecaster):
        assert load_forecaster.calculate_hdd(-10.0) == 75.0

    def test_cdd_extreme_heat(self, load_forecaster):
        assert load_forecaster.calculate_cdd(110.0) == 45.0


class TestTemperatureRegression:
    """Quadratic temperature regression model."""

    def test_regression_at_base_temp(self, load_forecaster):
        """At 65F, HDD=CDD=0, load should equal alpha (base_load)."""
        load = load_forecaster.temperature_regression(65.0)
        assert load == load_forecaster.coefficients.alpha

    def test_regression_increases_with_cold(self, load_forecaster):
        load_65 = load_forecaster.temperature_regression(65.0)
        load_30 = load_forecaster.temperature_regression(30.0)
        assert load_30 > load_65  # Heating load increases

    def test_regression_increases_with_heat(self, load_forecaster):
        load_65 = load_forecaster.temperature_regression(65.0)
        load_100 = load_forecaster.temperature_regression(100.0)
        assert load_100 > load_65  # Cooling load increases

    def test_regression_quadratic_cooling(self, load_forecaster):
        """Cooling load should increase faster at extreme temperatures (quadratic)."""
        load_80 = load_forecaster.temperature_regression(80.0)
        load_95 = load_forecaster.temperature_regression(95.0)
        delta_80 = load_80 - load_forecaster.temperature_regression(65.0)
        delta_95 = load_95 - load_forecaster.temperature_regression(65.0)
        # 95F is 2x CDD of 80F (30 vs 15), but quadratic means > 2x load increase
        assert delta_95 / delta_80 > 2.0

    def test_regression_never_negative(self, load_forecaster):
        """Load should never be negative regardless of temperature."""
        for temp in range(-40, 130):
            assert load_forecaster.temperature_regression(float(temp)) >= 0.0

    def test_custom_coefficients(self):
        """Custom coefficients should change regression output."""
        coeff = TemperatureCoefficients(alpha=8000, beta1=100, beta2=200, beta3=2, beta4=5)
        forecaster = LoadForecaster(coefficients=coeff)
        load = forecaster.temperature_regression(95.0)
        assert load > 8000  # Should be above alpha due to CDD


class TestDayTypeAndSeason:
    """Day type classification and seasonal adjustments."""

    def test_weekday_classification(self, load_forecaster):
        monday = datetime(2024, 7, 15, 12, 0)  # Monday
        assert load_forecaster.get_day_type(monday) == DayType.WEEKDAY

    def test_weekend_classification(self, load_forecaster):
        saturday = datetime(2024, 7, 13, 12, 0)
        assert load_forecaster.get_day_type(saturday) == DayType.WEEKEND

    def test_holiday_classification(self, load_forecaster):
        july4 = datetime(2024, 7, 4, 12, 0)
        assert load_forecaster.get_day_type(july4) == DayType.HOLIDAY

    def test_summer_season(self, load_forecaster):
        assert load_forecaster.get_season(datetime(2024, 7, 15)) == Season.SUMMER

    def test_winter_season(self, load_forecaster):
        assert load_forecaster.get_season(datetime(2024, 1, 15)) == Season.WINTER

    def test_summer_adjustment_highest(self, load_forecaster):
        summer = load_forecaster.seasonal_adjustment(Season.SUMMER)
        spring = load_forecaster.seasonal_adjustment(Season.SPRING)
        assert summer > spring


class TestHourlyShapes:
    """Time-of-use load shape patterns."""

    def test_weekday_evening_peak(self, load_forecaster):
        """Hour 19 should be the peak for weekday shape."""
        peak_factor = load_forecaster.hourly_shape_factor(19, DayType.WEEKDAY)
        assert peak_factor == 1.0

    def test_weekday_overnight_valley(self, load_forecaster):
        valley_factor = load_forecaster.hourly_shape_factor(3, DayType.WEEKDAY)
        assert valley_factor < 0.6

    def test_weekend_lower_than_weekday(self, load_forecaster):
        """Weekend peak should be lower than weekday peak."""
        wd_peak = max(load_forecaster.hourly_shape_factor(h, DayType.WEEKDAY) for h in range(24))
        we_peak = max(load_forecaster.hourly_shape_factor(h, DayType.WEEKEND) for h in range(24))
        assert we_peak <= wd_peak

    def test_holiday_lowest_peak(self, load_forecaster):
        hol_peak = max(load_forecaster.hourly_shape_factor(h, DayType.HOLIDAY) for h in range(24))
        wd_peak = max(load_forecaster.hourly_shape_factor(h, DayType.WEEKDAY) for h in range(24))
        assert hol_peak <= wd_peak


class TestForecasting:
    """Day-ahead, week-ahead, and peak forecasting."""

    def test_day_ahead_returns_24_hours(self, load_forecaster, summer_weekday_noon):
        temps = [75 + 5 * math.sin(math.pi * h / 12) for h in range(24)]
        results = load_forecaster.forecast_day_ahead(summer_weekday_noon, temps)
        assert len(results) == 24

    def test_day_ahead_requires_24_temps(self, load_forecaster, summer_weekday_noon):
        with pytest.raises(ValueError):
            load_forecaster.forecast_day_ahead(summer_weekday_noon, [75] * 12)

    def test_week_ahead_returns_7_days(self, load_forecaster, summer_weekday_noon):
        temps = [80, 82, 85, 88, 90, 85, 80]
        results = load_forecaster.forecast_week_ahead(summer_weekday_noon, temps)
        assert len(results) == 7

    def test_peak_forecast_summer(self, load_forecaster):
        temps = [95, 98, 100, 102, 105]
        peak = load_forecaster.forecast_peak(temps, Season.SUMMER)
        assert peak > 0

    def test_confidence_interval_valid(self, load_forecaster, summer_weekday_noon):
        result = load_forecaster.forecast_single_hour(summer_weekday_noon, 85.0)
        assert result.confidence_lower_mw < result.load_mw < result.confidence_upper_mw

    def test_special_event_increases_load(self, load_forecaster, summer_weekday_noon):
        normal = load_forecaster.forecast_single_hour(summer_weekday_noon, 85.0, 1.0)
        event = load_forecaster.forecast_single_hour(summer_weekday_noon, 85.0, 1.2)
        assert event.load_mw > normal.load_mw


class TestMetrics:
    """Forecast accuracy metrics calculation."""

    def test_perfect_forecast_zero_mape(self):
        actual = [100, 200, 300]
        forecast = [100, 200, 300]
        metrics = LoadForecaster.calculate_metrics(actual, forecast)
        assert metrics.mape == 0.0
        assert metrics.bias == 0.0
        assert metrics.rmse == 0.0

    def test_biased_forecast(self):
        actual = [100, 200, 300]
        forecast = [110, 210, 310]
        metrics = LoadForecaster.calculate_metrics(actual, forecast)
        assert metrics.bias > 0  # Over-prediction

    def test_metrics_require_equal_lengths(self):
        with pytest.raises(ValueError):
            LoadForecaster.calculate_metrics([100, 200], [100])


class TestDST:
    """DST transition handling."""

    def test_spring_forward_removes_hour_2(self, load_forecaster, summer_weekday_noon):
        temps = [70 + h * 0.5 for h in range(24)]
        forecasts = load_forecaster.forecast_day_ahead(summer_weekday_noon, temps)
        adjusted = LoadForecaster.adjust_for_dst(forecasts, spring_forward=True)
        assert len(adjusted) == 23
        hours = [f.timestamp.hour for f in adjusted]
        assert 2 not in hours

    def test_fall_back_duplicates_hour_1(self, load_forecaster, summer_weekday_noon):
        temps = [70 + h * 0.5 for h in range(24)]
        forecasts = load_forecaster.forecast_day_ahead(summer_weekday_noon, temps)
        adjusted = LoadForecaster.adjust_for_dst(forecasts, spring_forward=False)
        assert len(adjusted) == 25
