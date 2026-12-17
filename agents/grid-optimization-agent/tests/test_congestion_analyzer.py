"""Tests for the congestion analyzer — 22 tests.

Covers: line analysis, LMP calculation, LMP decomposition, congestion cost,
FTR valuation, congestion reporting.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.services.congestion_analyzer import (
    CongestionAnalyzer,
    TransmissionLine,
    ZoneData,
)


class TestLineAnalysis:
    """Transmission line congestion analysis."""

    def test_uncongested_line(self, congestion_analyzer):
        line = TransmissionLine(id="L1", name="Test", from_zone="A", to_zone="B",
                                capacity_mw=1000, impedance_pu=0.01, current_flow_mw=500)
        result = congestion_analyzer.analyze_line(line)
        assert not result.is_congested
        assert result.utilization_pct == 50.0
        assert result.shadow_price_per_mwh == 0.0

    def test_congested_line(self, congestion_analyzer):
        line = TransmissionLine(id="L1", name="Test", from_zone="A", to_zone="B",
                                capacity_mw=1000, impedance_pu=0.01, current_flow_mw=950)
        result = congestion_analyzer.analyze_line(line)
        assert result.is_congested
        assert result.utilization_pct == 95.0
        assert result.shadow_price_per_mwh > 0

    def test_overloaded_line(self, congestion_analyzer):
        line = TransmissionLine(id="L1", name="Test", from_zone="A", to_zone="B",
                                capacity_mw=1000, impedance_pu=0.01, current_flow_mw=1050)
        result = congestion_analyzer.analyze_line(line)
        assert result.is_congested
        assert result.utilization_pct > 100
        assert result.overload_mw > 0

    def test_out_of_service_line(self, congestion_analyzer):
        line = TransmissionLine(id="L1", name="Test", from_zone="A", to_zone="B",
                                capacity_mw=1000, impedance_pu=0.01, current_flow_mw=0,
                                is_in_service=False)
        result = congestion_analyzer.analyze_line(line)
        assert not result.is_congested
        assert result.utilization_pct == 0.0

    def test_shadow_price_increases_with_loading(self, congestion_analyzer):
        line_90 = TransmissionLine(id="L1", name="A", from_zone="A", to_zone="B",
                                   capacity_mw=1000, impedance_pu=0.01, current_flow_mw=910)
        line_99 = TransmissionLine(id="L2", name="B", from_zone="A", to_zone="B",
                                   capacity_mw=1000, impedance_pu=0.01, current_flow_mw=990)
        r90 = congestion_analyzer.analyze_line(line_90)
        r99 = congestion_analyzer.analyze_line(line_99)
        assert r99.shadow_price_per_mwh > r90.shadow_price_per_mwh

    def test_analyze_all_lines(self, congestion_analyzer, sample_transmission_lines):
        results = congestion_analyzer.analyze_all_lines(sample_transmission_lines)
        assert len(results) == len(sample_transmission_lines)

    def test_reliability_margin(self, congestion_analyzer):
        line = TransmissionLine(id="L1", name="Test", from_zone="A", to_zone="B",
                                capacity_mw=1000, impedance_pu=0.01, current_flow_mw=500)
        result = congestion_analyzer.analyze_line(line)
        assert result.reliability_margin_mw == 50.0  # 5% of 1000


class TestLMPCalculation:
    """Locational Marginal Price decomposition."""

    def test_lmp_no_congestion_no_losses(self, congestion_analyzer):
        zone = ZoneData(id="Z1", name="Test", load_mw=1000, generation_mw=1000,
                        marginal_cost_per_mwh=35)
        lmp = congestion_analyzer.calculate_lmp(zone, congestion_component=0, loss_factor=0)
        assert lmp.lmp_total == 35.0
        assert lmp.energy_component == 35.0
        assert lmp.congestion_component == 0.0
        assert lmp.loss_component == 0.0

    def test_lmp_with_congestion(self, congestion_analyzer):
        zone = ZoneData(id="Z1", name="Test", load_mw=1000, generation_mw=1000,
                        marginal_cost_per_mwh=35)
        lmp = congestion_analyzer.calculate_lmp(zone, congestion_component=15)
        assert lmp.lmp_total == 35.0 + 15.0 + 35.0 * 0.02  # energy + congestion + loss
        assert lmp.congestion_component == 15.0

    def test_lmp_negative_congestion(self, congestion_analyzer):
        zone = ZoneData(id="Z1", name="ExportZone", load_mw=500, generation_mw=2000,
                        marginal_cost_per_mwh=30)
        lmp = congestion_analyzer.calculate_lmp(zone, congestion_component=-10)
        assert lmp.congestion_component == -10.0
        assert lmp.lmp_total < 30  # Negative congestion lowers LMP

    def test_lmp_with_losses(self, congestion_analyzer):
        zone = ZoneData(id="Z1", name="Test", load_mw=1000, generation_mw=1000,
                        marginal_cost_per_mwh=40)
        lmp = congestion_analyzer.calculate_lmp(zone, congestion_component=0, loss_factor=0.05)
        assert lmp.loss_component == 2.0  # 40 * 0.05


class TestZoneCongestion:
    """Zone-level congestion component calculation."""

    def test_sink_zone_positive_congestion(self, congestion_analyzer):
        zone = ZoneData(id="Z1", name="South", load_mw=4000, generation_mw=3000,
                        marginal_cost_per_mwh=45)
        lines = [TransmissionLine(id="L1", name="N-S", from_zone="North", to_zone="South",
                                  capacity_mw=1000, impedance_pu=0.01, current_flow_mw=950)]
        line_results = congestion_analyzer.analyze_all_lines(lines)
        comp = congestion_analyzer.calculate_zone_congestion_component(zone, lines, line_results)
        assert comp > 0  # Sink of congested line => positive congestion

    def test_source_zone_negative_congestion(self, congestion_analyzer):
        zone = ZoneData(id="Z1", name="North", load_mw=2000, generation_mw=4000,
                        marginal_cost_per_mwh=30)
        lines = [TransmissionLine(id="L1", name="N-S", from_zone="North", to_zone="South",
                                  capacity_mw=1000, impedance_pu=0.01, current_flow_mw=950)]
        line_results = congestion_analyzer.analyze_all_lines(lines)
        comp = congestion_analyzer.calculate_zone_congestion_component(zone, lines, line_results)
        assert comp < 0  # Source of congested line => negative congestion

    def test_unrelated_zone_no_congestion(self, congestion_analyzer):
        zone = ZoneData(id="Z3", name="West", load_mw=1000, generation_mw=1000,
                        marginal_cost_per_mwh=40)
        lines = [TransmissionLine(id="L1", name="N-S", from_zone="North", to_zone="South",
                                  capacity_mw=1000, impedance_pu=0.01, current_flow_mw=950)]
        line_results = congestion_analyzer.analyze_all_lines(lines)
        comp = congestion_analyzer.calculate_zone_congestion_component(zone, lines, line_results)
        assert comp == 0.0


class TestCongestionCost:
    """Congestion cost calculation."""

    def test_congestion_cost_congested(self, congestion_analyzer):
        lines = [TransmissionLine(id="L1", name="Test", from_zone="A", to_zone="B",
                                  capacity_mw=1000, impedance_pu=0.01, current_flow_mw=950)]
        results = congestion_analyzer.analyze_all_lines(lines)
        cost = congestion_analyzer.calculate_congestion_cost(results, duration_hours=1)
        assert cost > 0

    def test_congestion_cost_uncongested(self, congestion_analyzer):
        lines = [TransmissionLine(id="L1", name="Test", from_zone="A", to_zone="B",
                                  capacity_mw=1000, impedance_pu=0.01, current_flow_mw=500)]
        results = congestion_analyzer.analyze_all_lines(lines)
        cost = congestion_analyzer.calculate_congestion_cost(results)
        assert cost == 0.0


class TestFTR:
    """Financial Transmission Rights valuation."""

    def test_ftr_positive_value(self, congestion_analyzer):
        result = congestion_analyzer.value_ftr(30, 50, 100, 24)
        assert result["ftr_value"] > 0
        assert result["direction"] == "receive"

    def test_ftr_negative_value(self, congestion_analyzer):
        result = congestion_analyzer.value_ftr(50, 30, 100, 24)
        assert result["ftr_value"] < 0
        assert result["direction"] == "pay"


class TestCongestionReport:
    """Full congestion report generation."""

    def test_report_has_all_sections(self, congestion_analyzer, sample_zones, sample_transmission_lines):
        report = congestion_analyzer.generate_report(sample_zones, sample_transmission_lines)
        assert report.timestamp is not None
        assert report.lmp_by_zone is not None
        assert len(report.congested_lines) + len(report.uncongested_lines) == len(sample_transmission_lines)

    def test_report_recommendations_for_congestion(self, congestion_analyzer):
        zones = [ZoneData(id="Z1", name="A", load_mw=1000, generation_mw=1000, marginal_cost_per_mwh=30)]
        lines = [TransmissionLine(id="L1", name="Congested-Line", from_zone="A", to_zone="B",
                                  capacity_mw=100, impedance_pu=0.01, current_flow_mw=98)]
        report = congestion_analyzer.generate_report(zones, lines)
        assert len(report.recommendations) > 0
