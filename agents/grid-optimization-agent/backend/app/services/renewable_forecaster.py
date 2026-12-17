"""Renewable generation forecaster for solar and wind assets.

Solar: capacity * irradiance_ratio * temperature_factor * inverter_efficiency
Wind:  power curve with cut-in/rated/cut-out, hub height adjustment, ramp detection
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional


class CloudCover(str, Enum):
    CLEAR = "clear"
    SCATTERED = "scattered"
    BROKEN = "broken"
    OVERCAST = "overcast"


class RampSeverity(str, Enum):
    NONE = "none"
    MODERATE = "moderate"   # 25-50% change in 1 hour
    SEVERE = "severe"       # >50% change in 1 hour


CLOUD_FACTORS = {
    CloudCover.CLEAR: 1.0,
    CloudCover.SCATTERED: 0.70,
    CloudCover.BROKEN: 0.45,
    CloudCover.OVERCAST: 0.20,
}


@dataclass
class SolarForecastResult:
    """Solar generation forecast for a single interval."""
    timestamp: datetime
    power_mw: float
    capacity_mw: float
    capacity_factor: float
    irradiance_ratio: float
    temperature_factor: float
    cloud_cover: CloudCover
    confidence_lower_mw: float
    confidence_upper_mw: float


@dataclass
class WindForecastResult:
    """Wind generation forecast for a single interval."""
    timestamp: datetime
    power_mw: float
    capacity_mw: float
    capacity_factor: float
    wind_speed_ms: float
    hub_height_speed_ms: float
    ramp_severity: RampSeverity
    confidence_lower_mw: float
    confidence_upper_mw: float


@dataclass
class RampEvent:
    """Detected wind ramp event."""
    start_time: datetime
    end_time: datetime
    power_change_mw: float
    change_pct: float
    severity: RampSeverity
    direction: str  # "up" or "down"


# ---------------------------------------------------------------------------
# Solar time-of-day profile (fraction of peak irradiance by hour, 0-23)
# Assumes ~6 AM sunrise, ~8 PM sunset for summer mid-latitude
# ---------------------------------------------------------------------------

SOLAR_PROFILE = [
    0.00, 0.00, 0.00, 0.00, 0.00, 0.00,  # 0-5: night
    0.05, 0.20, 0.45, 0.70, 0.88, 0.96,  # 6-11: sunrise ramp to peak
    1.00, 0.98, 0.92, 0.82, 0.65, 0.42,  # 12-17: solar noon peak, decline
    0.18, 0.03, 0.00, 0.00, 0.00, 0.00,  # 18-23: sunset
]


class SolarForecaster:
    """Forecaster for solar photovoltaic generation."""

    STC_IRRADIANCE_WM2 = 1000.0  # Standard Test Conditions
    TEMP_COEFFICIENT = -0.004    # -0.4%/deg C above 25 deg C
    STC_TEMP_C = 25.0

    def __init__(
        self,
        capacity_mw: float,
        inverter_efficiency: float = 0.96,
        panel_degradation: float = 0.0,
        latitude: float = 35.0,
    ):
        self.capacity_mw = capacity_mw
        self.inverter_efficiency = inverter_efficiency
        self.panel_degradation = panel_degradation
        self.latitude = latitude

    def irradiance_ratio(self, ghi_wm2: float) -> float:
        """Actual GHI / STC irradiance."""
        return max(0.0, min(ghi_wm2 / self.STC_IRRADIANCE_WM2, 1.2))

    def temperature_derate(self, cell_temp_c: float) -> float:
        """Temperature derating factor.

        -0.4%/deg C above 25 deg C for crystalline silicon.
        """
        if cell_temp_c <= self.STC_TEMP_C:
            return 1.0
        derate = 1.0 + self.TEMP_COEFFICIENT * (cell_temp_c - self.STC_TEMP_C)
        return max(0.0, derate)

    def estimate_cell_temp(self, ambient_temp_c: float, ghi_wm2: float) -> float:
        """Estimate cell temperature from ambient temp and irradiance (NOCT model)."""
        noct = 45.0  # Nominal Operating Cell Temperature
        return ambient_temp_c + (noct - 20.0) * ghi_wm2 / 800.0

    def solar_profile_factor(self, hour: int) -> float:
        """Return solar irradiance profile factor for hour of day."""
        return SOLAR_PROFILE[hour % 24]

    def forecast_hour(
        self,
        dt: datetime,
        cloud_cover: CloudCover,
        ambient_temp_c: float = 25.0,
        ghi_override: float | None = None,
    ) -> SolarForecastResult:
        """Forecast solar generation for a single hour."""
        # Determine GHI from profile and cloud cover
        profile = self.solar_profile_factor(dt.hour)
        cloud_factor = CLOUD_FACTORS[cloud_cover]

        if ghi_override is not None:
            ghi = ghi_override
        else:
            ghi = self.STC_IRRADIANCE_WM2 * profile * cloud_factor

        irr_ratio = self.irradiance_ratio(ghi)
        cell_temp = self.estimate_cell_temp(ambient_temp_c, ghi)
        temp_factor = self.temperature_derate(cell_temp)

        power = (
            self.capacity_mw
            * irr_ratio
            * temp_factor
            * self.inverter_efficiency
            * (1.0 - self.panel_degradation)
        )
        power = max(0.0, power)
        cap_factor = power / self.capacity_mw if self.capacity_mw > 0 else 0.0

        # Confidence interval
        uncertainty = 0.05 + 0.15 * (1.0 - cloud_factor)  # Higher uncertainty in cloudy conditions
        lower = power * (1 - uncertainty)
        upper = power * (1 + uncertainty)

        return SolarForecastResult(
            timestamp=dt,
            power_mw=round(power, 2),
            capacity_mw=self.capacity_mw,
            capacity_factor=round(cap_factor, 4),
            irradiance_ratio=round(irr_ratio, 4),
            temperature_factor=round(temp_factor, 4),
            cloud_cover=cloud_cover,
            confidence_lower_mw=round(max(0.0, lower), 2),
            confidence_upper_mw=round(upper, 2),
        )

    def forecast_day(
        self,
        start: datetime,
        hourly_cloud_cover: list[CloudCover],
        hourly_temps_c: list[float],
    ) -> list[SolarForecastResult]:
        """Forecast 24 hours of solar generation."""
        if len(hourly_cloud_cover) != 24 or len(hourly_temps_c) != 24:
            raise ValueError("Must provide 24 entries for cloud cover and temperature")
        results = []
        for hour in range(24):
            dt = start.replace(hour=hour, minute=0, second=0, microsecond=0)
            result = self.forecast_hour(dt, hourly_cloud_cover[hour], hourly_temps_c[hour])
            results.append(result)
        return results


class WindForecaster:
    """Forecaster for wind generation assets."""

    def __init__(
        self,
        capacity_mw: float,
        cut_in_speed_ms: float = 3.0,
        rated_speed_ms: float = 12.0,
        cut_out_speed_ms: float = 25.0,
        hub_height_m: float = 80.0,
        reference_height_m: float = 10.0,
        hellmann_exponent: float = 0.14,
        availability: float = 0.97,
    ):
        self.capacity_mw = capacity_mw
        self.cut_in = cut_in_speed_ms
        self.rated = rated_speed_ms
        self.cut_out = cut_out_speed_ms
        self.hub_height = hub_height_m
        self.ref_height = reference_height_m
        self.hellmann = hellmann_exponent
        self.availability = availability

    def adjust_wind_speed_to_hub_height(self, v_ref: float) -> float:
        """Adjust wind speed from reference height to hub height using Hellmann exponent.

        v_hub = v_ref * (h_hub / h_ref)^alpha
        """
        if self.ref_height <= 0:
            return v_ref
        ratio = self.hub_height / self.ref_height
        return v_ref * (ratio ** self.hellmann)

    def power_curve(self, wind_speed_ms: float) -> float:
        """Calculate power output from wind speed using standard power curve.

        Below cut-in: 0
        Cut-in to rated: cubic relationship P = capacity * ((v - cut_in) / (rated - cut_in))^3
        Rated to cut-out: rated power (capacity)
        Above cut-out: 0 (protection shutdown)
        """
        if wind_speed_ms < self.cut_in:
            return 0.0
        if wind_speed_ms > self.cut_out:
            return 0.0
        if wind_speed_ms >= self.rated:
            return self.capacity_mw * self.availability
        # Cubic region
        fraction = (wind_speed_ms - self.cut_in) / (self.rated - self.cut_in)
        return self.capacity_mw * (fraction ** 3) * self.availability

    def forecast_hour(
        self,
        dt: datetime,
        wind_speed_ms: float,
        at_hub_height: bool = False,
    ) -> WindForecastResult:
        """Forecast wind generation for a single hour."""
        if at_hub_height:
            hub_speed = wind_speed_ms
        else:
            hub_speed = self.adjust_wind_speed_to_hub_height(wind_speed_ms)

        power = self.power_curve(hub_speed)
        cap_factor = power / self.capacity_mw if self.capacity_mw > 0 else 0.0

        # Confidence interval: wider for moderate winds (more variable)
        if hub_speed < self.cut_in or hub_speed > self.cut_out:
            uncertainty = 0.02
        elif hub_speed >= self.rated:
            uncertainty = 0.05
        else:
            # Mid-range: cubic sensitivity means small speed changes = large power changes
            uncertainty = 0.10 + 0.05 * (1 - cap_factor)

        lower = max(0.0, power * (1 - uncertainty))
        upper = power * (1 + uncertainty)

        return WindForecastResult(
            timestamp=dt,
            power_mw=round(power, 2),
            capacity_mw=self.capacity_mw,
            capacity_factor=round(cap_factor, 4),
            wind_speed_ms=wind_speed_ms,
            hub_height_speed_ms=round(hub_speed, 2),
            ramp_severity=RampSeverity.NONE,
            confidence_lower_mw=round(lower, 2),
            confidence_upper_mw=round(upper, 2),
        )

    def forecast_day(
        self,
        start: datetime,
        hourly_wind_speeds_ms: list[float],
        at_hub_height: bool = False,
    ) -> list[WindForecastResult]:
        """Forecast 24 hours of wind generation."""
        if len(hourly_wind_speeds_ms) != 24:
            raise ValueError("Must provide 24 hourly wind speed values")
        results = []
        for hour in range(24):
            dt = start.replace(hour=hour, minute=0, second=0, microsecond=0)
            result = self.forecast_hour(dt, hourly_wind_speeds_ms[hour], at_hub_height)
            results.append(result)
        return results

    def detect_ramp_events(
        self,
        forecasts: list[WindForecastResult],
        threshold_pct: float = 0.25,
    ) -> list[RampEvent]:
        """Detect rapid ramp events in a wind forecast sequence.

        A ramp event is detected when power changes by more than threshold_pct
        of rated capacity within 1 hour.
        """
        events = []
        for i in range(1, len(forecasts)):
            prev = forecasts[i - 1]
            curr = forecasts[i]
            change = curr.power_mw - prev.power_mw
            change_pct = abs(change) / self.capacity_mw if self.capacity_mw > 0 else 0

            if change_pct >= threshold_pct:
                if change_pct >= 0.50:
                    severity = RampSeverity.SEVERE
                else:
                    severity = RampSeverity.MODERATE

                curr.ramp_severity = severity

                events.append(RampEvent(
                    start_time=prev.timestamp,
                    end_time=curr.timestamp,
                    power_change_mw=round(change, 2),
                    change_pct=round(change_pct * 100, 1),
                    severity=severity,
                    direction="up" if change > 0 else "down",
                ))
        return events

    def estimate_capacity_factor(
        self,
        avg_wind_speed_ms: float,
        at_hub_height: bool = False,
    ) -> float:
        """Estimate annual capacity factor from average wind speed.

        Uses Rayleigh distribution approximation.
        """
        if not at_hub_height:
            v = self.adjust_wind_speed_to_hub_height(avg_wind_speed_ms)
        else:
            v = avg_wind_speed_ms

        # Approximate using Weibull k=2 (Rayleigh)
        # CF ~ 1 - exp(-(v/rated)^k)  simplified
        if v <= 0:
            return 0.0
        ratio = v / self.rated
        cf = 0.087 * v - (self.capacity_mw * 0.00001)  # Simplified empirical
        cf = max(0.0, min(0.55, ratio ** 2 * 0.6))
        return round(cf, 4)
