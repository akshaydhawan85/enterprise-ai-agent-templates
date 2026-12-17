"""Load forecasting service.

Implements temperature regression with HDD/CDD, time-of-use patterns,
holiday/calendar adjustments, and multi-horizon forecasting.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional


class DayType(str, Enum):
    WEEKDAY = "weekday"
    WEEKEND = "weekend"
    HOLIDAY = "holiday"


class Season(str, Enum):
    SUMMER = "summer"
    WINTER = "winter"
    SPRING = "spring"
    FALL = "fall"


@dataclass
class LoadForecastResult:
    """Result of a load forecast for a single interval."""
    timestamp: datetime
    load_mw: float
    confidence_lower_mw: float
    confidence_upper_mw: float
    temperature_f: float
    hdd: float
    cdd: float
    day_type: DayType
    components: dict = field(default_factory=dict)


@dataclass
class ForecastMetrics:
    """Forecast accuracy metrics."""
    mape: float  # Mean Absolute Percentage Error
    bias: float  # Systematic over/under prediction
    peak_day_accuracy: float  # % error on peak day
    rmse: float  # Root Mean Square Error


# ---------------------------------------------------------------------------
# Hourly load shape profiles (fraction of daily peak by hour, 0-23)
# ---------------------------------------------------------------------------

WEEKDAY_SHAPE = [
    0.62, 0.58, 0.56, 0.55, 0.56, 0.60,  # 0-5: overnight valley
    0.68, 0.78, 0.88, 0.93, 0.95, 0.96,  # 6-11: morning ramp + plateau
    0.97, 0.98, 0.97, 0.96, 0.94, 0.95,  # 12-17: daytime plateau + dip
    0.98, 1.00, 0.96, 0.90, 0.80, 0.70,  # 18-23: evening peak + decline
]

WEEKEND_SHAPE = [
    0.60, 0.56, 0.54, 0.53, 0.53, 0.55,  # 0-5
    0.58, 0.64, 0.72, 0.80, 0.85, 0.88,  # 6-11
    0.90, 0.91, 0.90, 0.88, 0.86, 0.88,  # 12-17
    0.92, 0.95, 0.90, 0.84, 0.76, 0.66,  # 18-23
]

HOLIDAY_SHAPE = [
    0.58, 0.54, 0.52, 0.51, 0.51, 0.53,  # 0-5
    0.55, 0.60, 0.68, 0.75, 0.80, 0.84,  # 6-11
    0.86, 0.87, 0.86, 0.84, 0.82, 0.85,  # 12-17
    0.90, 0.93, 0.88, 0.82, 0.74, 0.64,  # 18-23
]

# US federal holidays (month, day) — simplified list
US_HOLIDAYS = {
    (1, 1), (1, 15), (2, 19), (5, 27), (7, 4), (9, 2),
    (10, 14), (11, 11), (11, 28), (12, 25),
}


# ---------------------------------------------------------------------------
# Temperature regression coefficients (default, tunable per zone)
# ---------------------------------------------------------------------------

@dataclass
class TemperatureCoefficients:
    """Quadratic temperature regression coefficients.

    load_mw = alpha + beta1*HDD + beta2*CDD + beta3*HDD^2 + beta4*CDD^2
    """
    alpha: float = 5000.0   # Base load (MW) at 65 deg F
    beta1: float = 80.0     # Linear HDD coefficient
    beta2: float = 120.0    # Linear CDD coefficient (cooling drives more load)
    beta3: float = 1.5      # Quadratic HDD coefficient
    beta4: float = 2.5      # Quadratic CDD coefficient


class LoadForecaster:
    """Service for generating load forecasts."""

    BASE_TEMP_F = 65.0

    def __init__(
        self,
        coefficients: TemperatureCoefficients | None = None,
        base_load_mw: float = 5000.0,
        peak_load_mw: float = 12000.0,
        holidays: set[tuple[int, int]] | None = None,
    ):
        self.coefficients = coefficients or TemperatureCoefficients(alpha=base_load_mw)
        self.base_load_mw = base_load_mw
        self.peak_load_mw = peak_load_mw
        self.holidays = holidays if holidays is not None else US_HOLIDAYS

    # ------------------------------------------------------------------
    # Core calculations
    # ------------------------------------------------------------------

    @staticmethod
    def calculate_hdd(temperature_f: float, base: float = 65.0) -> float:
        """Heating Degree Days: max(0, base - T)."""
        return max(0.0, base - temperature_f)

    @staticmethod
    def calculate_cdd(temperature_f: float, base: float = 65.0) -> float:
        """Cooling Degree Days: max(0, T - base)."""
        return max(0.0, temperature_f - base)

    def temperature_regression(self, temperature_f: float) -> float:
        """Calculate base load from temperature using quadratic model.

        load = alpha + beta1*HDD + beta2*CDD + beta3*HDD^2 + beta4*CDD^2
        """
        c = self.coefficients
        hdd = self.calculate_hdd(temperature_f, self.BASE_TEMP_F)
        cdd = self.calculate_cdd(temperature_f, self.BASE_TEMP_F)
        load = (
            c.alpha
            + c.beta1 * hdd
            + c.beta2 * cdd
            + c.beta3 * hdd ** 2
            + c.beta4 * cdd ** 2
        )
        return max(0.0, load)

    def get_day_type(self, dt: datetime) -> DayType:
        """Classify a datetime as weekday, weekend, or holiday."""
        if (dt.month, dt.day) in self.holidays:
            return DayType.HOLIDAY
        if dt.weekday() >= 5:
            return DayType.WEEKEND
        return DayType.WEEKDAY

    def get_season(self, dt: datetime) -> Season:
        """Determine season from month."""
        month = dt.month
        if month in (6, 7, 8):
            return Season.SUMMER
        if month in (12, 1, 2):
            return Season.WINTER
        if month in (3, 4, 5):
            return Season.SPRING
        return Season.FALL

    def hourly_shape_factor(self, hour: int, day_type: DayType) -> float:
        """Return the load shape factor for a given hour and day type."""
        if day_type == DayType.HOLIDAY:
            return HOLIDAY_SHAPE[hour]
        if day_type == DayType.WEEKEND:
            return WEEKEND_SHAPE[hour]
        return WEEKDAY_SHAPE[hour]

    def seasonal_adjustment(self, season: Season) -> float:
        """Return a multiplicative seasonal adjustment factor."""
        adjustments = {
            Season.SUMMER: 1.15,  # AC load drives peak
            Season.WINTER: 1.10,  # Heating load
            Season.SPRING: 0.90,
            Season.FALL: 0.92,
        }
        return adjustments[season]

    # ------------------------------------------------------------------
    # Forecast generation
    # ------------------------------------------------------------------

    def forecast_single_hour(
        self,
        dt: datetime,
        temperature_f: float,
        special_event_factor: float = 1.0,
    ) -> LoadForecastResult:
        """Generate a load forecast for a single hour."""
        hdd = self.calculate_hdd(temperature_f, self.BASE_TEMP_F)
        cdd = self.calculate_cdd(temperature_f, self.BASE_TEMP_F)
        day_type = self.get_day_type(dt)
        season = self.get_season(dt)

        # Base load from temperature regression
        base = self.temperature_regression(temperature_f)

        # Apply hourly shape
        shape = self.hourly_shape_factor(dt.hour, day_type)

        # Apply seasonal adjustment
        seasonal = self.seasonal_adjustment(season)

        # Apply special event factor (heat wave, Super Bowl, etc.)
        load = base * shape * seasonal * special_event_factor

        # Clamp to physical limits
        load = max(self.base_load_mw * 0.3, min(load, self.peak_load_mw * 1.3))

        # Confidence interval widens with temperature extremes
        temp_deviation = abs(temperature_f - self.BASE_TEMP_F)
        uncertainty_pct = 0.03 + 0.001 * temp_deviation  # 3-8% range
        confidence_lower = load * (1 - uncertainty_pct)
        confidence_upper = load * (1 + uncertainty_pct)

        return LoadForecastResult(
            timestamp=dt,
            load_mw=round(load, 2),
            confidence_lower_mw=round(confidence_lower, 2),
            confidence_upper_mw=round(confidence_upper, 2),
            temperature_f=temperature_f,
            hdd=hdd,
            cdd=cdd,
            day_type=day_type,
            components={
                "base_regression_mw": round(base, 2),
                "shape_factor": shape,
                "seasonal_factor": seasonal,
                "special_event_factor": special_event_factor,
            },
        )

    def forecast_day_ahead(
        self,
        start: datetime,
        hourly_temperatures: list[float],
        special_event_factors: list[float] | None = None,
    ) -> list[LoadForecastResult]:
        """Generate 24-hour day-ahead forecast with hourly resolution."""
        if len(hourly_temperatures) != 24:
            raise ValueError("Must provide exactly 24 hourly temperatures")
        if special_event_factors and len(special_event_factors) != 24:
            raise ValueError("special_event_factors must have 24 entries if provided")

        results = []
        for hour in range(24):
            dt = start.replace(hour=hour, minute=0, second=0, microsecond=0)
            se_factor = special_event_factors[hour] if special_event_factors else 1.0
            result = self.forecast_single_hour(dt, hourly_temperatures[hour], se_factor)
            results.append(result)
        return results

    def forecast_week_ahead(
        self,
        start: datetime,
        daily_avg_temperatures: list[float],
    ) -> list[LoadForecastResult]:
        """Generate 7-day forecast with daily resolution (using daily avg temp)."""
        if len(daily_avg_temperatures) != 7:
            raise ValueError("Must provide exactly 7 daily average temperatures")

        results = []
        for day_offset in range(7):
            dt = start + timedelta(days=day_offset)
            dt = dt.replace(hour=12, minute=0, second=0, microsecond=0)
            temp = daily_avg_temperatures[day_offset]
            result = self.forecast_single_hour(dt, temp)
            # For daily forecast, scale up to represent daily energy (peak hour)
            peak_hour = 19  # 7 PM
            day_type = self.get_day_type(dt)
            peak_shape = self.hourly_shape_factor(peak_hour, day_type)
            noon_shape = self.hourly_shape_factor(12, day_type)
            result.load_mw = round(result.load_mw * (peak_shape / noon_shape), 2)
            # Widen confidence for longer horizon
            widen = 1.0 + 0.005 * day_offset
            result.confidence_lower_mw = round(result.confidence_lower_mw / widen, 2)
            result.confidence_upper_mw = round(result.confidence_upper_mw * widen, 2)
            results.append(result)
        return results

    def forecast_peak(
        self,
        temperatures: list[float],
        season: Season,
    ) -> float:
        """Forecast system peak demand for a set of temperature scenarios.

        Returns the maximum load across all scenarios.
        """
        peak = 0.0
        for temp in temperatures:
            base = self.temperature_regression(temp)
            seasonal = self.seasonal_adjustment(season)
            # Peak occurs at hour 19 on a weekday
            shape = self.hourly_shape_factor(19, DayType.WEEKDAY)
            load = base * shape * seasonal
            peak = max(peak, load)
        return round(peak, 2)

    # ------------------------------------------------------------------
    # Accuracy metrics
    # ------------------------------------------------------------------

    @staticmethod
    def calculate_metrics(
        actual: list[float],
        forecast: list[float],
    ) -> ForecastMetrics:
        """Calculate forecast accuracy metrics."""
        if len(actual) != len(forecast) or len(actual) == 0:
            raise ValueError("actual and forecast must be non-empty lists of equal length")

        n = len(actual)
        errors = [f - a for a, f in zip(actual, forecast)]
        abs_pct_errors = [abs(e) / a * 100 for a, e in zip(actual, errors) if a != 0]

        mape = sum(abs_pct_errors) / len(abs_pct_errors) if abs_pct_errors else 0.0
        bias = sum(errors) / n
        rmse = math.sqrt(sum(e ** 2 for e in errors) / n)

        # Peak day accuracy
        peak_idx = actual.index(max(actual))
        peak_actual = actual[peak_idx]
        peak_forecast = forecast[peak_idx]
        peak_accuracy = abs(peak_forecast - peak_actual) / peak_actual * 100 if peak_actual != 0 else 0.0

        return ForecastMetrics(
            mape=round(mape, 2),
            bias=round(bias, 2),
            peak_day_accuracy=round(peak_accuracy, 2),
            rmse=round(rmse, 2),
        )

    # ------------------------------------------------------------------
    # DST transition handling
    # ------------------------------------------------------------------

    @staticmethod
    def adjust_for_dst(
        forecasts: list[LoadForecastResult],
        spring_forward: bool = False,
    ) -> list[LoadForecastResult]:
        """Adjust forecast for DST transition.

        Spring forward: 23-hour day (remove 2 AM).
        Fall back: 25-hour day (duplicate 1 AM).
        """
        if spring_forward:
            return [f for f in forecasts if f.timestamp.hour != 2]
        else:
            # Fall back: duplicate hour 1
            adjusted = []
            for f in forecasts:
                adjusted.append(f)
                if f.timestamp.hour == 1:
                    duplicate = LoadForecastResult(
                        timestamp=f.timestamp,
                        load_mw=f.load_mw * 0.98,  # Slight reduction for duplicate
                        confidence_lower_mw=f.confidence_lower_mw * 0.98,
                        confidence_upper_mw=f.confidence_upper_mw * 0.98,
                        temperature_f=f.temperature_f,
                        hdd=f.hdd,
                        cdd=f.cdd,
                        day_type=f.day_type,
                        components=f.components.copy(),
                    )
                    adjusted.append(duplicate)
            return adjusted
