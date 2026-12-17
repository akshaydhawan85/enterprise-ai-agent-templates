"""Root cause analysis with fault tree logic and symptom-cause correlation.

Provides fault tree construction (AND/OR gates), symptom-cause correlation
matrices, and common failure modes for industrial equipment types.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Fault tree data structures
# ---------------------------------------------------------------------------


@dataclass
class FaultNode:
    """Node in a fault tree."""

    name: str
    gate: Optional[str] = None  # "AND", "OR", or None for basic event
    probability: float = 0.0
    children: list["FaultNode"] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "gate": self.gate,
            "probability": round(self.probability, 4),
            "evidence": self.evidence,
            "children": [c.to_dict() for c in self.children],
        }


def compute_gate_probability(node: FaultNode) -> float:
    """Recursively compute fault tree probabilities.

    AND gate: P = prod(P_i)
    OR gate:  P = 1 - prod(1 - P_i)
    """
    if not node.children:
        return node.probability

    child_probs = [compute_gate_probability(c) for c in node.children]

    if node.gate == "AND":
        prob = 1.0
        for p in child_probs:
            prob *= p
    elif node.gate == "OR":
        prob = 1.0
        for p in child_probs:
            prob *= (1 - p)
        prob = 1 - prob
    else:
        prob = max(child_probs) if child_probs else 0.0

    node.probability = prob
    return prob


# ---------------------------------------------------------------------------
# Symptom-cause correlation matrix
# ---------------------------------------------------------------------------

# Maps (equipment_type, symptom) -> list of (cause, base_probability)
SYMPTOM_CAUSE_MATRIX: dict[str, dict[str, list[tuple[str, float]]]] = {
    "pump": {
        "high_vibration": [
            ("bearing_wear", 0.45),
            ("impeller_damage", 0.25),
            ("misalignment", 0.20),
            ("cavitation", 0.10),
        ],
        "low_flow": [
            ("cavitation", 0.35),
            ("impeller_damage", 0.30),
            ("inlet_valve_blockage", 0.20),
            ("seal_failure", 0.15),
        ],
        "high_temperature": [
            ("bearing_wear", 0.40),
            ("seal_failure", 0.30),
            ("low_lubrication", 0.20),
            ("overload", 0.10),
        ],
        "pressure_fluctuation": [
            ("cavitation", 0.45),
            ("inlet_valve_blockage", 0.30),
            ("air_entrainment", 0.15),
            ("impeller_damage", 0.10),
        ],
        "noise": [
            ("cavitation", 0.50),
            ("bearing_wear", 0.30),
            ("impeller_damage", 0.15),
            ("misalignment", 0.05),
        ],
        "seal_leak": [
            ("seal_failure", 0.60),
            ("shaft_wear", 0.25),
            ("misalignment", 0.10),
            ("high_pressure", 0.05),
        ],
    },
    "motor": {
        "high_vibration": [
            ("bearing_failure", 0.40),
            ("misalignment", 0.30),
            ("rotor_imbalance", 0.20),
            ("loose_foundation", 0.10),
        ],
        "overheating": [
            ("winding_insulation", 0.35),
            ("overload", 0.25),
            ("cooling_failure", 0.20),
            ("bearing_failure", 0.20),
        ],
        "high_current": [
            ("overload", 0.35),
            ("winding_insulation", 0.30),
            ("bearing_failure", 0.20),
            ("voltage_imbalance", 0.15),
        ],
        "noise": [
            ("bearing_failure", 0.45),
            ("misalignment", 0.25),
            ("rotor_imbalance", 0.20),
            ("loose_parts", 0.10),
        ],
        "sparking": [
            ("brush_wear", 0.40),
            ("commutator_damage", 0.30),
            ("winding_insulation", 0.20),
            ("overload", 0.10),
        ],
    },
    "compressor": {
        "low_pressure": [
            ("valve_failure", 0.35),
            ("piston_wear", 0.25),
            ("gasket_leak", 0.20),
            ("refrigerant_leak", 0.20),
        ],
        "high_temperature": [
            ("oil_contamination", 0.30),
            ("cooling_failure", 0.25),
            ("valve_failure", 0.25),
            ("overload", 0.20),
        ],
        "high_vibration": [
            ("piston_wear", 0.35),
            ("bearing_wear", 0.30),
            ("valve_failure", 0.20),
            ("loose_mounting", 0.15),
        ],
        "oil_contamination": [
            ("seal_wear", 0.40),
            ("oil_degradation", 0.30),
            ("filter_clogged", 0.20),
            ("wrong_oil_type", 0.10),
        ],
        "pressure_drop": [
            ("refrigerant_leak", 0.40),
            ("valve_failure", 0.25),
            ("gasket_failure", 0.20),
            ("expansion_valve", 0.15),
        ],
    },
    "conveyor": {
        "belt_slip": [
            ("belt_misalignment", 0.35),
            ("belt_tension_low", 0.30),
            ("pulley_wear", 0.20),
            ("overload", 0.15),
        ],
        "high_temperature": [
            ("belt_misalignment", 0.30),
            ("roller_bearing_failure", 0.30),
            ("motor_overload", 0.25),
            ("friction_increase", 0.15),
        ],
        "motor_current_high": [
            ("motor_overload", 0.35),
            ("chain_wear", 0.25),
            ("belt_misalignment", 0.25),
            ("bearing_failure", 0.15),
        ],
        "noise": [
            ("chain_wear", 0.35),
            ("roller_bearing_failure", 0.30),
            ("belt_misalignment", 0.20),
            ("loose_components", 0.15),
        ],
        "belt_damage": [
            ("belt_misalignment", 0.40),
            ("foreign_object", 0.25),
            ("overload", 0.20),
            ("belt_age", 0.15),
        ],
    },
    "transformer": {
        "high_temperature": [
            ("insulation_degradation", 0.35),
            ("overload", 0.25),
            ("cooling_failure", 0.25),
            ("tap_changer_fault", 0.15),
        ],
        "dissolved_gas_high": [
            ("insulation_degradation", 0.40),
            ("hot_spot", 0.25),
            ("partial_discharge", 0.20),
            ("oil_contamination", 0.15),
        ],
        "oil_level_low": [
            ("oil_leak", 0.50),
            ("gasket_failure", 0.25),
            ("weld_crack", 0.15),
            ("breather_fault", 0.10),
        ],
        "noise": [
            ("core_looseness", 0.35),
            ("magnetostriction", 0.25),
            ("cooling_fan_fault", 0.20),
            ("loose_windings", 0.20),
        ],
        "voltage_fluctuation": [
            ("tap_changer_fault", 0.40),
            ("winding_fault", 0.30),
            ("connection_loose", 0.20),
            ("load_variation", 0.10),
        ],
    },
    "cnc_machine": {
        "high_vibration": [
            ("spindle_bearing_wear", 0.40),
            ("tool_wear", 0.25),
            ("misalignment", 0.20),
            ("unbalanced_workpiece", 0.15),
        ],
        "poor_surface_finish": [
            ("tool_wear", 0.40),
            ("spindle_bearing_wear", 0.25),
            ("vibration", 0.20),
            ("feed_rate_issue", 0.15),
        ],
        "high_temperature": [
            ("spindle_bearing_wear", 0.35),
            ("coolant_failure", 0.30),
            ("overload", 0.20),
            ("chip_evacuation", 0.15),
        ],
        "dimensional_error": [
            ("thermal_expansion", 0.30),
            ("tool_wear", 0.30),
            ("backlash", 0.25),
            ("encoder_fault", 0.15),
        ],
        "spindle_noise": [
            ("spindle_bearing_wear", 0.50),
            ("lubrication_failure", 0.25),
            ("misalignment", 0.15),
            ("preload_loss", 0.10),
        ],
    },
}


# ---------------------------------------------------------------------------
# Analysis functions
# ---------------------------------------------------------------------------


def correlate_symptoms_to_causes(
    equipment_type: str,
    symptoms: list[str],
) -> list[dict]:
    """Given observed symptoms for an equipment type, compute probable causes
    ranked by composite probability.

    When multiple symptoms point to the same cause, confidence increases.
    """
    type_matrix = SYMPTOM_CAUSE_MATRIX.get(equipment_type, {})
    cause_scores: dict[str, list[float]] = {}
    cause_evidence: dict[str, list[str]] = {}

    for symptom in symptoms:
        causes = type_matrix.get(symptom, [])
        for cause, prob in causes:
            cause_scores.setdefault(cause, []).append(prob)
            cause_evidence.setdefault(cause, []).append(symptom)

    # Composite: average probability boosted by number of corroborating symptoms
    ranked: list[dict] = []
    for cause, probs in cause_scores.items():
        avg_prob = statistics.mean(probs)
        # Boost for multiple corroborating symptoms
        corroboration_boost = 1 + 0.15 * (len(probs) - 1)
        composite = min(1.0, avg_prob * corroboration_boost)
        ranked.append({
            "cause": cause,
            "probability": round(composite, 4),
            "evidence_count": len(probs),
            "symptoms": cause_evidence[cause],
        })

    ranked.sort(key=lambda x: x["probability"], reverse=True)
    return ranked


def build_fault_tree(
    equipment_type: str,
    failure_mode: str,
    symptoms: list[str],
) -> FaultNode:
    """Build a fault tree for a failure mode given observed symptoms.

    The top event is the failure mode, intermediate events are grouped causes
    connected via OR gates (any cause can lead to failure).
    """
    causes = correlate_symptoms_to_causes(equipment_type, symptoms)

    top = FaultNode(
        name=failure_mode,
        gate="OR",
        evidence=symptoms,
    )

    for cause_info in causes[:5]:  # Top 5 causes
        cause_node = FaultNode(
            name=cause_info["cause"],
            probability=cause_info["probability"],
            evidence=cause_info["symptoms"],
        )

        # Add sub-causes as basic events
        type_matrix = SYMPTOM_CAUSE_MATRIX.get(equipment_type, {})
        sub_symptoms = cause_info["symptoms"]
        for symptom in sub_symptoms:
            symptom_node = FaultNode(
                name=f"{symptom} (observed)",
                probability=0.9,  # Observed symptoms have high probability
                evidence=[symptom],
            )
            cause_node.children.append(symptom_node)

        if cause_node.children:
            cause_node.gate = "AND"

        top.children.append(cause_node)

    compute_gate_probability(top)
    return top


def get_recommended_actions(
    equipment_type: str,
    top_causes: list[dict],
    criticality: int = 3,
) -> list[str]:
    """Generate recommended maintenance actions based on identified causes.

    Higher criticality assets get more aggressive recommendations.
    """
    actions: list[str] = []

    action_map: dict[str, list[str]] = {
        "bearing_wear": [
            "Inspect bearings for wear and pitting",
            "Check lubrication levels and quality",
            "Measure bearing clearance",
            "Schedule bearing replacement if wear exceeds limits",
        ],
        "bearing_failure": [
            "Replace bearings immediately",
            "Inspect shaft for damage",
            "Check alignment after replacement",
        ],
        "spindle_bearing_wear": [
            "Measure spindle runout",
            "Check spindle bearing preload",
            "Schedule spindle rebuild if degradation confirmed",
        ],
        "misalignment": [
            "Perform laser alignment check",
            "Correct alignment using precision methods",
            "Verify coupling condition",
        ],
        "cavitation": [
            "Check inlet pressure and NPSH",
            "Inspect inlet valve and piping for blockage",
            "Verify pump speed is within design range",
            "Check for air leaks in suction piping",
        ],
        "seal_failure": [
            "Replace mechanical seal",
            "Check shaft sleeve for scoring",
            "Verify seal flush system operation",
        ],
        "impeller_damage": [
            "Inspect impeller for erosion or damage",
            "Check for foreign objects in pump",
            "Consider impeller replacement",
        ],
        "winding_insulation": [
            "Perform insulation resistance test (megger)",
            "Check winding temperature rise",
            "Consider motor rewind or replacement",
        ],
        "valve_failure": [
            "Inspect valve seats and discs",
            "Test valve operation and sealing",
            "Replace valve if leaking",
        ],
        "refrigerant_leak": [
            "Perform leak detection test",
            "Check all joints and connections",
            "Repair leak and recharge system",
        ],
        "belt_misalignment": [
            "Check belt tracking and alignment",
            "Inspect pulleys for wear",
            "Adjust belt tension to specification",
        ],
        "insulation_degradation": [
            "Perform dissolved gas analysis",
            "Check oil quality and dielectric strength",
            "Consider oil regeneration or replacement",
            "Monitor temperature rise pattern",
        ],
        "tool_wear": [
            "Measure tool wear with micrometer",
            "Replace cutting tool",
            "Adjust feed rate and cutting parameters",
        ],
        "overload": [
            "Review operating load against design capacity",
            "Check for mechanical binding",
            "Reduce load or upgrade equipment capacity",
        ],
        "oil_contamination": [
            "Sample and test oil quality",
            "Replace oil and filters",
            "Identify contamination source",
        ],
        "motor_overload": [
            "Check motor current draw",
            "Inspect driven equipment for binding",
            "Verify motor sizing is adequate",
        ],
        "inlet_valve_blockage": [
            "Clean or replace inlet valve",
            "Check strainer and filters",
            "Verify inlet piping is clear",
        ],
    }

    seen: set[str] = set()
    for cause_info in top_causes:
        cause = cause_info["cause"]
        cause_actions = action_map.get(cause, [f"Investigate {cause.replace('_', ' ')}"])
        for action in cause_actions:
            if action not in seen:
                actions.append(action)
                seen.add(action)

    # Add criticality-based urgency
    if criticality >= 4:
        actions.insert(0, "URGENT: Escalate to maintenance supervisor immediately")
    if criticality >= 5:
        actions.insert(0, "EMERGENCY: Consider immediate shutdown for inspection")

    return actions


def analyze_root_cause(
    equipment_type: str,
    failure_mode: str,
    symptoms: list[str],
    criticality: int = 3,
) -> dict:
    """Full root cause analysis pipeline.

    Returns top causes, fault tree, recommended actions, and overall confidence.
    """
    top_causes = correlate_symptoms_to_causes(equipment_type, symptoms)
    fault_tree = build_fault_tree(equipment_type, failure_mode, symptoms)
    actions = get_recommended_actions(equipment_type, top_causes, criticality)

    # Overall confidence based on symptom coverage and cause clarity
    if top_causes:
        top_prob = top_causes[0]["probability"]
        second_prob = top_causes[1]["probability"] if len(top_causes) > 1 else 0
        separation = top_prob - second_prob
        confidence = min(0.95, top_prob * 0.6 + separation * 0.4)
    else:
        confidence = 0.1

    return {
        "top_causes": top_causes,
        "fault_tree": fault_tree.to_dict(),
        "recommended_actions": actions,
        "confidence": round(confidence, 4),
        "equipment_type": equipment_type,
        "failure_mode": failure_mode,
        "symptoms_analyzed": symptoms,
    }
