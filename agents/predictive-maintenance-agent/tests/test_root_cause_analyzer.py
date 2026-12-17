"""Tests for root cause analysis — fault tree, symptom correlation, probability,
recommended actions.  20+ tests.
"""

import pytest

from app.services.root_cause_analyzer import (
    FaultNode,
    SYMPTOM_CAUSE_MATRIX,
    analyze_root_cause,
    build_fault_tree,
    compute_gate_probability,
    correlate_symptoms_to_causes,
    get_recommended_actions,
)


# ---------------------------------------------------------------------------
# Symptom-cause correlation
# ---------------------------------------------------------------------------

class TestSymptomCorrelation:
    def test_pump_vibration_returns_causes(self):
        causes = correlate_symptoms_to_causes("pump", ["high_vibration"])
        assert len(causes) > 0
        assert causes[0]["probability"] > 0

    def test_multiple_symptoms_boost_probability(self):
        single = correlate_symptoms_to_causes("pump", ["high_vibration"])
        multi = correlate_symptoms_to_causes("pump", ["high_vibration", "noise"])
        # Bearing_wear appears in both, should have higher prob in multi
        bearing_single = next((c for c in single if c["cause"] == "bearing_wear"), None)
        bearing_multi = next((c for c in multi if c["cause"] == "bearing_wear"), None)
        assert bearing_multi is not None
        assert bearing_multi["probability"] >= bearing_single["probability"]

    def test_unknown_equipment_empty(self):
        causes = correlate_symptoms_to_causes("spacecraft", ["high_vibration"])
        assert causes == []

    def test_unknown_symptom_empty(self):
        causes = correlate_symptoms_to_causes("pump", ["teleportation_failure"])
        assert causes == []

    def test_motor_causes(self):
        causes = correlate_symptoms_to_causes("motor", ["overheating", "high_current"])
        assert len(causes) > 0
        cause_names = [c["cause"] for c in causes]
        assert "overload" in cause_names or "winding_insulation" in cause_names

    def test_compressor_causes(self):
        causes = correlate_symptoms_to_causes("compressor", ["low_pressure", "pressure_drop"])
        assert len(causes) > 0

    def test_conveyor_causes(self):
        causes = correlate_symptoms_to_causes("conveyor", ["belt_slip", "motor_current_high"])
        assert len(causes) > 0

    def test_transformer_causes(self):
        causes = correlate_symptoms_to_causes("transformer", ["dissolved_gas_high"])
        top = causes[0]
        assert top["cause"] == "insulation_degradation"

    def test_cnc_causes(self):
        causes = correlate_symptoms_to_causes("cnc_machine", ["high_vibration", "spindle_noise"])
        top = causes[0]
        assert "spindle" in top["cause"] or "bearing" in top["cause"]

    def test_evidence_count_increases(self):
        causes = correlate_symptoms_to_causes("pump", ["high_vibration", "noise", "high_temperature"])
        bearing = next((c for c in causes if c["cause"] == "bearing_wear"), None)
        if bearing:
            assert bearing["evidence_count"] >= 2

    def test_probability_capped_at_one(self):
        causes = correlate_symptoms_to_causes("pump", [
            "high_vibration", "noise", "high_temperature", "low_flow", "pressure_fluctuation", "seal_leak"
        ])
        for c in causes:
            assert c["probability"] <= 1.0

    def test_results_sorted_by_probability(self):
        causes = correlate_symptoms_to_causes("motor", ["high_vibration", "overheating"])
        for i in range(len(causes) - 1):
            assert causes[i]["probability"] >= causes[i + 1]["probability"]


# ---------------------------------------------------------------------------
# Fault tree
# ---------------------------------------------------------------------------

class TestFaultTree:
    def test_builds_tree(self):
        tree = build_fault_tree("pump", "pump_failure", ["high_vibration", "low_flow"])
        assert tree.name == "pump_failure"
        assert tree.gate == "OR"
        assert len(tree.children) > 0

    def test_probability_computed(self):
        tree = build_fault_tree("pump", "pump_failure", ["high_vibration"])
        assert tree.probability > 0

    def test_to_dict(self):
        tree = build_fault_tree("motor", "motor_failure", ["overheating"])
        d = tree.to_dict()
        assert "name" in d
        assert "children" in d
        assert "probability" in d

    def test_and_gate_probability(self):
        node = FaultNode("test", gate="AND", children=[
            FaultNode("a", probability=0.5),
            FaultNode("b", probability=0.5),
        ])
        p = compute_gate_probability(node)
        assert abs(p - 0.25) < 0.01

    def test_or_gate_probability(self):
        node = FaultNode("test", gate="OR", children=[
            FaultNode("a", probability=0.5),
            FaultNode("b", probability=0.5),
        ])
        p = compute_gate_probability(node)
        assert abs(p - 0.75) < 0.01

    def test_leaf_node_probability(self):
        node = FaultNode("leaf", probability=0.3)
        assert compute_gate_probability(node) == 0.3


# ---------------------------------------------------------------------------
# Recommended actions
# ---------------------------------------------------------------------------

class TestRecommendedActions:
    def test_returns_actions(self):
        causes = [{"cause": "bearing_wear", "probability": 0.5, "symptoms": ["high_vibration"]}]
        actions = get_recommended_actions("pump", causes)
        assert len(actions) > 0

    def test_high_criticality_urgent(self):
        causes = [{"cause": "bearing_wear", "probability": 0.5, "symptoms": []}]
        actions = get_recommended_actions("pump", causes, criticality=4)
        assert any("URGENT" in a for a in actions)

    def test_emergency_criticality(self):
        causes = [{"cause": "bearing_wear", "probability": 0.5, "symptoms": []}]
        actions = get_recommended_actions("pump", causes, criticality=5)
        assert any("EMERGENCY" in a for a in actions)

    def test_unknown_cause_still_returns_action(self):
        causes = [{"cause": "quantum_flux", "probability": 0.5, "symptoms": []}]
        actions = get_recommended_actions("pump", causes)
        assert len(actions) > 0


# ---------------------------------------------------------------------------
# Full analysis pipeline
# ---------------------------------------------------------------------------

class TestAnalyzeRootCause:
    def test_full_pipeline(self):
        result = analyze_root_cause("pump", "pump_failure", ["high_vibration", "low_flow"])
        assert "top_causes" in result
        assert "fault_tree" in result
        assert "recommended_actions" in result
        assert "confidence" in result
        assert result["confidence"] > 0

    def test_includes_equipment_type(self):
        result = analyze_root_cause("motor", "motor_failure", ["overheating"])
        assert result["equipment_type"] == "motor"

    def test_symptoms_preserved(self):
        symptoms = ["high_vibration", "noise"]
        result = analyze_root_cause("pump", "failure", symptoms)
        assert result["symptoms_analyzed"] == symptoms
