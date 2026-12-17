"""Integration tests — end-to-end scenarios across multiple services.
15+ tests.
"""

import asyncio
from datetime import datetime, timezone

import pytest

from app.services.anomaly_detector import (
    SensorStream,
    detect_multi_sensor_anomalies,
    detect_zscore_anomalies,
)
from app.services.degradation_modeler import fit_best_model
from app.services.failure_predictor import SensorChannel, predict_rul
from app.services.maintenance_scheduler import ScheduleInput, schedule_maintenance
from app.services.parts_optimizer import PartDemand, check_reorder_needed, optimize_inventory
from app.services.root_cause_analyzer import analyze_root_cause
from app.tools.tool_registry import execute_tool


# ---------------------------------------------------------------------------
# CNC spindle scenario: detect -> predict -> schedule -> work order
# ---------------------------------------------------------------------------

class TestCNCSpindleEndToEnd:
    def test_anomaly_detection_to_prediction(self, cnc_spindle_scenario):
        vib = cnc_spindle_scenario["vibration"]
        timestamps = [datetime(2026, 10, 1, tzinfo=timezone.utc)] * len(vib["values"])

        # Step 1: Detect anomalies
        anomalies = detect_zscore_anomalies("vib-sensor", vib["values"], timestamps, threshold=3.0)

        # Step 2: Predict RUL
        ch = SensorChannel("vib-sensor", "vibration", vib["values"], vib["times"], vib["threshold"])
        prediction = predict_rul([ch], anomalies=anomalies)
        assert prediction.rul_days > 0
        assert prediction.health_index < 100

    def test_prediction_to_scheduling(self, cnc_spindle_scenario):
        vib = cnc_spindle_scenario["vibration"]
        ch = SensorChannel("vib-sensor", "vibration", vib["values"], vib["times"], vib["threshold"])
        prediction = predict_rul([ch])

        inp = ScheduleInput(
            asset_id="cnc-001",
            rul_days=prediction.rul_days,
            health_index=prediction.health_index,
            failure_cost_per_hour=15000,
            maintenance_cost=5000,
            failure_probability_30d=prediction.failure_probability_30d,
            criticality=4,
        )
        window = schedule_maintenance(inp)
        assert window.strategy in ["predictive", "prescriptive"]

    def test_root_cause_analysis(self):
        result = analyze_root_cause(
            "cnc_machine", "spindle_failure",
            ["high_vibration", "spindle_noise", "high_temperature"],
            criticality=4,
        )
        assert result["confidence"] > 0
        top_cause = result["top_causes"][0]["cause"]
        assert "spindle" in top_cause or "bearing" in top_cause

    def test_full_tool_chain(self, cnc_spindle_scenario):
        """Run detect -> predict -> schedule -> work order via tools."""
        vib = cnc_spindle_scenario["vibration"]

        # Detect anomalies
        anomaly_result = asyncio.get_event_loop().run_until_complete(
            execute_tool("detect_anomalies", {
                "asset_id": "cnc-001",
                "sensor_data": [{
                    "sensor_id": "vib-sensor",
                    "values": vib["values"][:50],
                    "timestamps": [f"2026-10-01T{i:02d}:00:00Z" for i in range(50)],
                }],
            })
        )
        assert isinstance(anomaly_result, list)

        # Predict failure
        pred_result = asyncio.get_event_loop().run_until_complete(
            execute_tool("predict_failure", {
                "asset_id": "cnc-001",
                "sensor_channels": [{
                    "sensor_id": "vib-sensor", "sensor_type": "vibration",
                    "values": vib["values"][:100],
                    "times_hours": vib["times"][:100],
                    "failure_threshold": vib["threshold"],
                }],
            })
        )
        assert "rul_days" in pred_result

        # Schedule maintenance
        sched_result = asyncio.get_event_loop().run_until_complete(
            execute_tool("schedule_maintenance", {
                "asset_id": "cnc-001",
                "rul_days": pred_result["rul_days"],
                "health_index": pred_result["health_index"],
                "failure_cost_per_hour": 15000,
                "maintenance_cost": 5000,
            })
        )
        assert "optimal_start" in sched_result

        # Generate work order
        wo_result = asyncio.get_event_loop().run_until_complete(
            execute_tool("generate_work_order", {
                "asset_id": "cnc-001",
                "title": "Spindle bearing replacement",
                "priority": "high",
                "maintenance_strategy": sched_result["strategy"],
            })
        )
        assert wo_result["status"] == "created"


# ---------------------------------------------------------------------------
# Pump cavitation scenario
# ---------------------------------------------------------------------------

class TestPumpCavitationEndToEnd:
    def test_multi_sensor_correlation(self, pump_cavitation_scenario):
        pressure = pump_cavitation_scenario["pressure"]
        flow = pump_cavitation_scenario["flow"]
        timestamps = [datetime(2026, 10, 1, tzinfo=timezone.utc)] * len(pressure["values"])

        streams = [
            SensorStream("pressure-sensor", pressure["values"][:50], timestamps[:50]),
            SensorStream("flow-sensor", flow["values"][:50], timestamps[:50]),
        ]
        correlated = detect_multi_sensor_anomalies(streams, zscore_threshold=3.0, min_simultaneous=2)
        assert isinstance(correlated, list)

    def test_root_cause_identifies_cavitation(self):
        result = analyze_root_cause(
            "pump", "flow_loss",
            ["low_flow", "pressure_fluctuation", "noise"],
        )
        causes = [c["cause"] for c in result["top_causes"]]
        assert "cavitation" in causes

    def test_prediction_with_multi_channel(self, pump_cavitation_scenario):
        channels = [
            SensorChannel("p-sensor", "pressure",
                         pump_cavitation_scenario["pressure"]["values"],
                         pump_cavitation_scenario["pressure"]["times"],
                         pump_cavitation_scenario["pressure"]["threshold"]),
            SensorChannel("f-sensor", "flow_rate",
                         pump_cavitation_scenario["flow"]["values"],
                         pump_cavitation_scenario["flow"]["times"],
                         pump_cavitation_scenario["flow"]["threshold"]),
        ]
        prediction = predict_rul(channels)
        assert prediction.rul_days > 0


# ---------------------------------------------------------------------------
# HVAC compressor leak scenario
# ---------------------------------------------------------------------------

class TestHVACLeakEndToEnd:
    def test_slow_degradation_detected(self, hvac_compressor_scenario):
        pressure = hvac_compressor_scenario["pressure"]
        model = fit_best_model(pressure["times"], pressure["values"], pressure["threshold"])
        assert model.time_to_threshold is not None or model.r_squared > 0.5

    def test_root_cause_leak(self):
        result = analyze_root_cause(
            "compressor", "pressure_loss",
            ["low_pressure", "pressure_drop"],
        )
        causes = [c["cause"] for c in result["top_causes"]]
        assert "refrigerant_leak" in causes or "valve_failure" in causes


# ---------------------------------------------------------------------------
# Parts inventory integration
# ---------------------------------------------------------------------------

class TestPartsIntegration:
    def test_maintenance_triggers_parts_check(self, sample_parts):
        """After scheduling maintenance, check parts availability."""
        # Check parts
        for p in sample_parts:
            demand = PartDemand(
                part_id=p["part_id"], part_number=p["part_number"],
                annual_demand=p["annual_demand"], demand_std_dev=0.5,
                unit_cost=p["unit_cost"], order_cost=150,
                holding_cost_rate=0.25, lead_time_days=p["lead_time_days"],
                service_level=0.95, criticality=p["criticality"],
                current_stock=p["current_stock"],
            )
            inv = optimize_inventory(demand)
            reorder = check_reorder_needed(p["current_stock"], inv.reorder_point)
            assert "needs_reorder" in reorder

    def test_parts_tool_integration(self, sample_parts):
        result = asyncio.get_event_loop().run_until_complete(
            execute_tool("check_parts_inventory", {
                "parts": sample_parts,
                "service_level": 0.95,
            })
        )
        assert result["total_parts_checked"] == len(sample_parts)
        assert "reorder_alerts" in result


# ---------------------------------------------------------------------------
# Conveyor misalignment
# ---------------------------------------------------------------------------

class TestConveyorEndToEnd:
    def test_diagnosis_flow(self, conveyor_misalignment_scenario):
        current = conveyor_misalignment_scenario["current"]
        ch = SensorChannel("current-sensor", "current", current["values"], current["times"], current["threshold"])
        prediction = predict_rul([ch])
        assert prediction.health_index < 100

        result = analyze_root_cause(
            "conveyor", "belt_failure",
            ["motor_current_high", "high_temperature"],
        )
        assert result["confidence"] > 0


# ---------------------------------------------------------------------------
# Transformer DGA
# ---------------------------------------------------------------------------

class TestTransformerEndToEnd:
    def test_insulation_degradation_path(self, transformer_dga_scenario):
        gas = transformer_dga_scenario["dissolved_gas"]
        ch = SensorChannel("gas-sensor", "dissolved_gas", gas["values"], gas["times"], gas["threshold"])
        prediction = predict_rul([ch])
        assert prediction.rul_days > 0

        result = analyze_root_cause(
            "transformer", "insulation_failure",
            ["dissolved_gas_high", "high_temperature"],
        )
        top = result["top_causes"][0]["cause"]
        assert "insulation" in top
