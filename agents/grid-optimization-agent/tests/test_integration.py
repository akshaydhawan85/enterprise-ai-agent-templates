"""Integration tests — 20 tests.

End-to-end scenarios: summer peak, wind ramp, duck curve, winter storm,
transmission outage. Tests tool interactions and multi-service coordination.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import pytest

from app.services.load_forecaster import LoadForecaster, Season
from app.services.renewable_forecaster import CloudCover, SolarForecaster, WindForecaster
from app.services.economic_dispatch import EconomicDispatcher, GeneratorUnit
from app.services.stability_monitor import AlertLevel, StabilityMonitor
from app.services.demand_response import DemandResponseManager, DRProgram, DRProgramType
from app.services.congestion_analyzer import CongestionAnalyzer, TransmissionLine, ZoneData


class TestSummerPeakScenario:
    """Summer peak day: 40C heat wave, AC load spike, solar dip, DR activation."""

    def test_heat_wave_load_increase(self, load_forecaster):
        normal = load_forecaster.forecast_single_hour(
            datetime(2024, 7, 15, 15, 0), 85.0,
        )
        heat_wave = load_forecaster.forecast_single_hour(
            datetime(2024, 7, 15, 15, 0), 104.0,  # 40C = 104F
        )
        assert heat_wave.load_mw > normal.load_mw * 1.1

    def test_heat_wave_triggers_dr(self, load_forecaster, dr_manager):
        result = load_forecaster.forecast_single_hour(
            datetime(2024, 7, 15, 15, 0), 104.0,
        )
        should_trigger, _, ptype = dr_manager.should_trigger_dr(
            result.load_mw, result.load_mw * 0.95, 15,
        )
        assert should_trigger

    def test_solar_afternoon_dip(self):
        solar = SolarForecaster(capacity_mw=2000)
        noon = solar.forecast_hour(datetime(2024, 7, 15, 12, 0), CloudCover.CLEAR, 40)
        afternoon = solar.forecast_hour(datetime(2024, 7, 15, 17, 0), CloudCover.CLEAR, 38)
        assert afternoon.power_mw < noon.power_mw

    def test_dispatch_meets_peak_load(self, sample_fleet, dispatcher):
        now = datetime(2024, 7, 15, 15, 0, tzinfo=timezone.utc)
        sol = dispatcher.dispatch(sample_fleet, 2500, now, now + timedelta(hours=1))
        assert sol.total_generation_mw >= 2500


class TestWindRampScenario:
    """Wind ramp: rapid generation drop from 2000 MW to 500 MW in 2 hours."""

    def test_ramp_event_detected(self):
        wind = WindForecaster(capacity_mw=2000)
        dt = datetime(2024, 10, 15, 0, 0, tzinfo=timezone.utc)
        speeds = [12.0] * 10 + [4.0] * 2 + [4.0] * 12  # Crash at hour 10-11
        forecasts = wind.forecast_day(dt, speeds)
        ramps = wind.detect_ramp_events(forecasts)
        assert len(ramps) > 0

    def test_stability_impact_of_ramp(self, stability_monitor):
        # After losing 1500 MW wind
        result = stability_monitor.check_frequency(59.85)
        assert result.alert_level in (AlertLevel.WARNING, AlertLevel.WATCH)

    def test_reserve_check_after_ramp(self, stability_monitor):
        result = stability_monitor.check_reserves(
            total_load_mw=5000, total_available_capacity_mw=5500,
            spinning_reserve_mw=200, non_spinning_reserve_mw=100,
            largest_contingency_mw=800,
        )
        assert result.alert_level in (AlertLevel.WARNING, AlertLevel.EMERGENCY)

    def test_dispatch_compensates_ramp(self, dispatcher):
        fleet = [
            GeneratorUnit(id="nuc", name="Nuclear", fuel_type="nuclear", capacity_mw=2000,
                          min_output_mw=1500, ramp_rate_mw_per_min=3, marginal_cost_per_mwh=10,
                          startup_cost=0, no_load_cost_per_hr=0, min_run_time_hrs=168,
                          min_down_time_hrs=72, vom_per_mwh=1, must_run=True, is_online=True,
                          current_output_mw=1800, hours_running=1000),
            GeneratorUnit(id="gas", name="Gas-CC", fuel_type="gas_cc", capacity_mw=1000,
                          min_output_mw=200, ramp_rate_mw_per_min=15, marginal_cost_per_mwh=35,
                          startup_cost=20000, no_load_cost_per_hr=300, min_run_time_hrs=4,
                          min_down_time_hrs=4, vom_per_mwh=2, is_online=True,
                          current_output_mw=500, hours_running=20),
            GeneratorUnit(id="ct", name="Gas-CT", fuel_type="gas_ct", capacity_mw=400,
                          min_output_mw=100, ramp_rate_mw_per_min=30, marginal_cost_per_mwh=65,
                          startup_cost=5000, no_load_cost_per_hr=100, min_run_time_hrs=1,
                          min_down_time_hrs=1, vom_per_mwh=5, is_online=False, hours_down=10),
            GeneratorUnit(id="wind", name="Wind", fuel_type="wind", capacity_mw=500,
                          min_output_mw=0, ramp_rate_mw_per_min=100, marginal_cost_per_mwh=0,
                          startup_cost=0, no_load_cost_per_hr=0, min_run_time_hrs=0,
                          min_down_time_hrs=0, vom_per_mwh=0, is_online=True,
                          current_output_mw=500, hours_running=12),
        ]
        now = datetime.now(timezone.utc)
        sol = dispatcher.dispatch(fleet, 3500, now, now + timedelta(hours=1))
        assert sol.total_generation_mw >= 3500


class TestDuckCurveScenario:
    """Duck curve: high solar midday, steep evening ramp."""

    def test_midday_solar_surplus(self):
        solar = SolarForecaster(capacity_mw=3000)
        noon = solar.forecast_hour(datetime(2024, 4, 15, 12, 0), CloudCover.CLEAR, 25)
        assert noon.power_mw > 2000

    def test_evening_ramp_when_solar_drops(self, load_forecaster):
        """Load increases as solar drops off => net load ramps up steeply."""
        # Same temperature, so only the hourly shape differs (a cooler 7pm cut load more than
        # the evening shape added)
        load_5pm = load_forecaster.forecast_single_hour(datetime(2024, 4, 15, 17, 0), 72)
        load_7pm = load_forecaster.forecast_single_hour(datetime(2024, 4, 15, 19, 0), 72)
        # Evening peak shape factor is higher
        assert load_7pm.components["shape_factor"] > load_5pm.components["shape_factor"]
        assert load_7pm.load_mw > load_5pm.load_mw

    def test_fast_ramping_needed(self, dispatcher):
        """Peakers needed for evening ramp."""
        fleet = [
            GeneratorUnit(id="nuc", name="Nuclear", fuel_type="nuclear", capacity_mw=1000,
                          min_output_mw=800, ramp_rate_mw_per_min=2, marginal_cost_per_mwh=10,
                          startup_cost=0, no_load_cost_per_hr=0, min_run_time_hrs=168,
                          min_down_time_hrs=72, vom_per_mwh=1, must_run=True, is_online=True,
                          current_output_mw=900, hours_running=5000),
            GeneratorUnit(id="ct1", name="Peaker-1", fuel_type="gas_ct", capacity_mw=200,
                          min_output_mw=50, ramp_rate_mw_per_min=25, marginal_cost_per_mwh=65,
                          startup_cost=3000, no_load_cost_per_hr=50, min_run_time_hrs=1,
                          min_down_time_hrs=1, vom_per_mwh=5, is_online=False, hours_down=10),
        ]
        now = datetime.now(timezone.utc)
        sol = dispatcher.dispatch(fleet, 1100, now, now + timedelta(hours=1))
        peaker = [d for d in sol.dispatch if d.fuel_type == "gas_ct"]
        assert any(d.output_mw > 0 for d in peaker)


class TestWinterStormScenario:
    """Winter storm: extreme cold, heating load spike, gas constraints."""

    def test_extreme_cold_load(self, load_forecaster):
        normal = load_forecaster.forecast_single_hour(datetime(2024, 1, 15, 8, 0), 30)
        extreme = load_forecaster.forecast_single_hour(datetime(2024, 1, 15, 8, 0), -10)
        assert extreme.load_mw > normal.load_mw

    def test_emergency_dr_during_storm(self, dr_manager):
        should_trigger, reason, ptype = dr_manager.should_trigger_dr(
            load_forecast_mw=12000,
            available_capacity_mw=11000,
            reserve_margin_pct=15,
        )
        assert should_trigger
        assert ptype == DRProgramType.EMERGENCY

    def test_stability_during_storm(self, stability_monitor):
        assessment = stability_monitor.assess_stability(
            frequency_hz=59.88,
            voltages=[{"zone_name": "System", "voltage_pu": 0.96}],
            total_load_mw=12000,
            total_available_capacity_mw=12500,
            spinning_reserve_mw=300,
            non_spinning_reserve_mw=100,
            largest_contingency_mw=1000,
        )
        assert assessment.overall_level != AlertLevel.NORMAL
        assert len(assessment.recommendations) > 0


class TestTransmissionOutageScenario:
    """Transmission outage: N-1-1 contingency, congestion pricing."""

    def test_n1_1_assessment(self, stability_monitor):
        result = stability_monitor.analyze_contingency_n1_1(
            "Gen-A", 800, "Line-X", 500,
            total_load_mw=5000, total_gen_mw=6000, spinning_reserve_mw=600,
        )
        assert result.contingency_type == "N-1-1"
        assert result.post_contingency_gen_mw == 4700

    def test_congestion_after_outage(self, congestion_analyzer):
        lines = [
            TransmissionLine(id="L1", name="Primary", from_zone="A", to_zone="B",
                             capacity_mw=500, impedance_pu=0.01, current_flow_mw=0,
                             is_in_service=False),  # Outaged line
            TransmissionLine(id="L2", name="Alternate", from_zone="A", to_zone="B",
                             capacity_mw=300, impedance_pu=0.02, current_flow_mw=290),
        ]
        results = congestion_analyzer.analyze_all_lines(lines)
        congested = [r for r in results if r.is_congested]
        assert len(congested) > 0  # Alternate route congested

    def test_lmp_spread_during_outage(self, congestion_analyzer):
        zones = [
            ZoneData(id="Z1", name="Gen-Rich", load_mw=1000, generation_mw=3000, marginal_cost_per_mwh=25),
            ZoneData(id="Z2", name="Load-Center", load_mw=3000, generation_mw=1000, marginal_cost_per_mwh=60),
        ]
        lines = [
            TransmissionLine(id="L1", name="Congested", from_zone="Gen-Rich", to_zone="Load-Center",
                             capacity_mw=500, impedance_pu=0.01, current_flow_mw=490),
        ]
        lmps = congestion_analyzer.calculate_all_lmps(zones, lines)
        gen_lmp = next(l for l in lmps if l.zone_name == "Gen-Rich")
        load_lmp = next(l for l in lmps if l.zone_name == "Load-Center")
        assert load_lmp.lmp_total > gen_lmp.lmp_total
