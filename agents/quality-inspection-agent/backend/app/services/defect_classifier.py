"""Defect type classification and severity grading engine.

Supports multiple industry taxonomies: mechanical, electronics, pharmaceutical, automotive.
Provides defect code assignment, severity grading, and root cause categorization.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class Industry(str, Enum):
    MECHANICAL = "mechanical"
    ELECTRONICS = "electronics"
    PHARMACEUTICAL = "pharmaceutical"
    AUTOMOTIVE = "automotive"
    GENERAL = "general"


class Severity(str, Enum):
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    OBSERVATION = "observation"


@dataclass
class DefectDefinition:
    code: str
    name: str
    category: str
    industry: Industry
    default_severity: Severity
    description: str
    keywords: list[str] = field(default_factory=list)
    root_cause_categories: list[str] = field(default_factory=list)


@dataclass
class ClassificationResult:
    defect_code: str
    defect_name: str
    category: str
    severity: Severity
    industry: Industry
    confidence: float
    root_cause_category: str
    description: str
    recommended_actions: list[str]


# ---------- Defect taxonomy ----------

DEFECT_TAXONOMY: list[DefectDefinition] = [
    # Mechanical
    DefectDefinition("MECH-DIM-001", "Out of Tolerance - Oversize", "dimensional", Industry.MECHANICAL,
                     Severity.MAJOR, "Dimension exceeds upper specification limit",
                     ["oversize", "too large", "over tolerance", "over spec", "high dimension"],
                     ["tooling_wear", "setup_error", "thermal_expansion"]),
    DefectDefinition("MECH-DIM-002", "Out of Tolerance - Undersize", "dimensional", Industry.MECHANICAL,
                     Severity.MAJOR, "Dimension below lower specification limit",
                     ["undersize", "too small", "under tolerance", "under spec", "low dimension"],
                     ["tooling_wear", "material_removal", "setup_error"]),
    DefectDefinition("MECH-DIM-003", "Out of Roundness", "dimensional", Industry.MECHANICAL,
                     Severity.MAJOR, "Circular feature exceeds roundness tolerance",
                     ["ovality", "out of round", "roundness", "circularity"],
                     ["workholding", "spindle_error", "vibration"]),
    DefectDefinition("MECH-SRF-001", "Scratch", "surface", Industry.MECHANICAL,
                     Severity.MINOR, "Linear surface damage from contact or handling",
                     ["scratch", "scrape", "scuff", "abrasion", "mar"],
                     ["handling", "tooling_contact", "packaging"]),
    DefectDefinition("MECH-SRF-002", "Dent", "surface", Industry.MECHANICAL,
                     Severity.MINOR, "Localized surface depression from impact",
                     ["dent", "ding", "depression", "impact mark"],
                     ["handling", "dropping", "tooling_impact"]),
    DefectDefinition("MECH-SRF-003", "Porosity", "surface", Industry.MECHANICAL,
                     Severity.MAJOR, "Voids or gas pockets on surface from casting/welding",
                     ["porosity", "porous", "voids", "gas pockets", "pinholes"],
                     ["gas_entrapment", "moisture", "contamination", "process_parameters"]),
    DefectDefinition("MECH-SRF-004", "Crack", "surface", Industry.MECHANICAL,
                     Severity.CRITICAL, "Fracture propagation in material",
                     ["crack", "fracture", "fissure", "split", "break"],
                     ["fatigue", "stress_concentration", "material_defect", "overload"]),
    DefectDefinition("MECH-STR-001", "Void", "structural", Industry.MECHANICAL,
                     Severity.CRITICAL, "Internal cavity or void in material",
                     ["void", "internal cavity", "hollow", "internal defect"],
                     ["casting_shrinkage", "gas_entrapment", "incomplete_fill"]),
    DefectDefinition("MECH-STR-002", "Delamination", "structural", Industry.MECHANICAL,
                     Severity.CRITICAL, "Separation of material layers",
                     ["delamination", "layer separation", "disbond", "peeling layers"],
                     ["bonding_failure", "contamination", "cure_issue", "impact"]),

    # Electronics
    DefectDefinition("ELEC-SLD-001", "Solder Bridge", "solder", Industry.ELECTRONICS,
                     Severity.CRITICAL, "Unintended solder connection between adjacent pads/pins",
                     ["bridge", "solder bridge", "short", "bridging"],
                     ["excess_solder", "stencil_design", "placement_accuracy"]),
    DefectDefinition("ELEC-SLD-002", "Cold Joint", "solder", Industry.ELECTRONICS,
                     Severity.MAJOR, "Solder joint with insufficient heat resulting in grainy appearance",
                     ["cold joint", "cold solder", "grainy", "dull joint", "disturbed joint"],
                     ["insufficient_heat", "profile_error", "contamination"]),
    DefectDefinition("ELEC-SLD-003", "Tombstone", "solder", Industry.ELECTRONICS,
                     Severity.CRITICAL, "Component standing upright on one pad due to uneven reflow",
                     ["tombstone", "manhattan", "drawbridge", "standing component"],
                     ["pad_imbalance", "paste_volume", "reflow_profile"]),
    DefectDefinition("ELEC-SLD-004", "Insufficient Solder", "solder", Industry.ELECTRONICS,
                     Severity.MAJOR, "Not enough solder to form reliable joint",
                     ["insufficient solder", "starved joint", "dry joint", "no solder"],
                     ["paste_volume", "stencil_blockage", "oxidation"]),
    DefectDefinition("ELEC-CMP-001", "Wrong Component", "component", Industry.ELECTRONICS,
                     Severity.CRITICAL, "Incorrect component placed at location",
                     ["wrong component", "wrong part", "incorrect value", "mispick"],
                     ["feeder_setup", "bom_error", "programming"]),
    DefectDefinition("ELEC-CMP-002", "Missing Component", "component", Industry.ELECTRONICS,
                     Severity.CRITICAL, "Component absent from required location",
                     ["missing", "absent", "no component", "empty pad"],
                     ["placement_error", "feeder_empty", "vacuum_failure"]),
    DefectDefinition("ELEC-CMP-003", "Reversed Component", "component", Industry.ELECTRONICS,
                     Severity.CRITICAL, "Polarized component placed in wrong orientation",
                     ["reversed", "backward", "wrong polarity", "rotated", "wrong orientation"],
                     ["programming", "marking", "feeder_orientation"]),
    DefectDefinition("ELEC-PCB-001", "Trace Break", "pcb", Industry.ELECTRONICS,
                     Severity.CRITICAL, "Broken or incomplete copper trace",
                     ["trace break", "open trace", "broken trace", "cracked trace"],
                     ["etching", "mechanical_damage", "design"]),
    DefectDefinition("ELEC-PCB-002", "PCB Short", "pcb", Industry.ELECTRONICS,
                     Severity.CRITICAL, "Unintended copper connection between traces",
                     ["pcb short", "copper bridge", "short circuit"],
                     ["etching", "contamination", "design_clearance"]),

    # Pharmaceutical
    DefectDefinition("PHRM-PRT-001", "Particulate Contamination", "particulate", Industry.PHARMACEUTICAL,
                     Severity.CRITICAL, "Foreign particles present in product",
                     ["particulate", "foreign matter", "particle", "contamination", "foreign body"],
                     ["environment", "equipment", "raw_material", "process"]),
    DefectDefinition("PHRM-CLR-001", "Color Deviation", "color", Industry.PHARMACEUTICAL,
                     Severity.MAJOR, "Product color outside acceptable range",
                     ["color", "discoloration", "off-color", "color deviation", "color change"],
                     ["raw_material", "process_temperature", "degradation", "mixing"]),
    DefectDefinition("PHRM-WGT-001", "Weight Variation", "weight", Industry.PHARMACEUTICAL,
                     Severity.MAJOR, "Tablet/capsule weight outside specification",
                     ["weight variation", "underweight", "overweight", "weight"],
                     ["fill_volume", "powder_flow", "compression_force", "granulation"]),
    DefectDefinition("PHRM-DSL-001", "Dissolution Failure", "dissolution", Industry.PHARMACEUTICAL,
                     Severity.CRITICAL, "Drug release rate outside specification",
                     ["dissolution", "release rate", "dissolution failure"],
                     ["coating", "compression", "formulation", "particle_size"]),
    DefectDefinition("PHRM-POT-001", "Potency Out of Spec", "potency", Industry.PHARMACEUTICAL,
                     Severity.CRITICAL, "Active ingredient content outside specification",
                     ["potency", "assay", "content", "active ingredient", "API"],
                     ["blending", "degradation", "raw_material", "process"]),

    # Automotive
    DefectDefinition("AUTO-PNT-001", "Orange Peel", "paint", Industry.AUTOMOTIVE,
                     Severity.MINOR, "Textured paint surface resembling orange skin",
                     ["orange peel", "texture", "rough paint"],
                     ["spray_technique", "viscosity", "booth_conditions"]),
    DefectDefinition("AUTO-PNT-002", "Paint Run", "paint", Industry.AUTOMOTIVE,
                     Severity.MAJOR, "Excess paint dripping/running on surface",
                     ["run", "sag", "drip", "curtain"],
                     ["excess_paint", "viscosity", "spray_distance"]),
    DefectDefinition("AUTO-PNT-003", "Fisheye", "paint", Industry.AUTOMOTIVE,
                     Severity.MAJOR, "Crater in paint caused by surface contamination",
                     ["fisheye", "crater", "silicone contamination"],
                     ["contamination", "silicone", "surface_prep"]),
    DefectDefinition("AUTO-WLD-001", "Weld Undercut", "weld", Industry.AUTOMOTIVE,
                     Severity.MAJOR, "Groove melted into base metal at weld toe",
                     ["undercut", "weld groove", "toe undercut"],
                     ["excessive_current", "travel_speed", "electrode_angle"]),
    DefectDefinition("AUTO-WLD-002", "Weld Porosity", "weld", Industry.AUTOMOTIVE,
                     Severity.MAJOR, "Gas pockets trapped in weld bead",
                     ["weld porosity", "gas pocket", "weld void"],
                     ["shielding_gas", "contamination", "moisture", "travel_speed"]),
    DefectDefinition("AUTO-WLD-003", "Incomplete Fusion", "weld", Industry.AUTOMOTIVE,
                     Severity.CRITICAL, "Weld metal did not fuse with base metal",
                     ["incomplete fusion", "lack of fusion", "cold lap", "LOF"],
                     ["heat_input", "joint_prep", "technique"]),
    DefectDefinition("AUTO-FIT-001", "Gap Defect", "fit_finish", Industry.AUTOMOTIVE,
                     Severity.MINOR, "Panel gap exceeds specification",
                     ["gap", "panel gap", "clearance", "gap too wide", "gap too narrow"],
                     ["tooling", "assembly_sequence", "part_variation"]),
    DefectDefinition("AUTO-FIT-002", "Flush Defect", "fit_finish", Industry.AUTOMOTIVE,
                     Severity.MINOR, "Surface flush between panels out of specification",
                     ["flush", "step", "offset", "surface mismatch"],
                     ["tooling", "fixturing", "part_variation"]),
]

# Build lookup indices
_TAXONOMY_BY_CODE: dict[str, DefectDefinition] = {d.code: d for d in DEFECT_TAXONOMY}
_TAXONOMY_BY_INDUSTRY: dict[Industry, list[DefectDefinition]] = {}
for _d in DEFECT_TAXONOMY:
    _TAXONOMY_BY_INDUSTRY.setdefault(_d.industry, []).append(_d)

# Root cause Ishikawa categories
ISHIKAWA_CATEGORIES = {
    "man": "Operator/Personnel related causes",
    "machine": "Equipment/Tooling related causes",
    "method": "Process/Procedure related causes",
    "material": "Raw material/Input related causes",
    "measurement": "Measurement system related causes",
    "environment": "Environmental condition related causes",
}

# Severity decision matrix
SEVERITY_CRITERIA = {
    Severity.CRITICAL: {
        "description": "Affects safety, regulatory compliance, or renders product non-functional",
        "action": "Stop shipment, quarantine lot, immediate containment required",
        "examples": ["structural crack", "electrical short", "contamination", "wrong component"],
    },
    Severity.MAJOR: {
        "description": "Affects performance, fit, or function but not safety",
        "action": "Segregate, review disposition with quality engineering",
        "examples": ["out of tolerance", "color deviation", "cold solder joint"],
    },
    Severity.MINOR: {
        "description": "Cosmetic defect that does not affect function",
        "action": "Document, review at lot level for accept/reject",
        "examples": ["scratch", "orange peel", "minor dent"],
    },
    Severity.OBSERVATION: {
        "description": "Noteworthy condition not yet a defect",
        "action": "Document for trending, no immediate action required",
        "examples": ["marginal dimension", "slight discoloration", "tool mark"],
    },
}


def classify_defect(
    description: str,
    industry: Industry | str = Industry.GENERAL,
    measurements: Optional[dict[str, Any]] = None,
    context: Optional[dict[str, Any]] = None,
) -> ClassificationResult:
    """Classify a defect based on description, industry, and optional measurement data.

    Args:
        description: Free-text description of the defect.
        industry: Industry context for classification.
        measurements: Optional measurement data (e.g., {"actual": 10.05, "usl": 10.02}).
        context: Optional additional context (e.g., {"part_type": "housing"}).

    Returns:
        ClassificationResult with defect code, severity, root cause category, and actions.
    """
    if isinstance(industry, str):
        try:
            industry = Industry(industry)
        except ValueError:
            industry = Industry.GENERAL

    description_lower = description.lower()

    # Score each defect definition by keyword match
    best_match: DefectDefinition | None = None
    best_score = 0.0

    candidates = DEFECT_TAXONOMY if industry == Industry.GENERAL else (
        _TAXONOMY_BY_INDUSTRY.get(industry, []) + DEFECT_TAXONOMY
    )

    seen_codes: set[str] = set()
    for defect_def in candidates:
        if defect_def.code in seen_codes:
            continue
        seen_codes.add(defect_def.code)

        score = 0.0
        matched_keywords = 0
        for kw in defect_def.keywords:
            if kw in description_lower:
                matched_keywords += 1
                score += len(kw)  # longer keyword matches get more weight

        if matched_keywords > 0:
            # Bonus for industry match
            if defect_def.industry == industry:
                score *= 1.5
            # Normalize by number of keywords
            score = score / max(len(defect_def.keywords), 1) * (matched_keywords / max(len(defect_def.keywords), 1))

            if score > best_score:
                best_score = score
                best_match = defect_def

    # If no keyword match, try category-based matching
    if best_match is None:
        best_match = _fallback_classify(description_lower, industry)

    if best_match is None:
        # Default unknown defect
        return ClassificationResult(
            defect_code="GEN-UNK-001",
            defect_name="Unclassified Defect",
            category="other",
            severity=Severity.MAJOR,
            industry=industry,
            confidence=0.1,
            root_cause_category="unknown",
            description=description,
            recommended_actions=[
                "Document defect with photos",
                "Have quality engineer review and classify",
                "Check if defect matches any known failure modes",
            ],
        )

    # Determine severity (may override default based on measurements)
    severity = _determine_severity(best_match, measurements, context)
    confidence = min(best_score / 5.0, 0.99) if best_score > 0 else 0.5
    root_cause = best_match.root_cause_categories[0] if best_match.root_cause_categories else "unknown"
    actions = _get_recommended_actions(best_match, severity)

    return ClassificationResult(
        defect_code=best_match.code,
        defect_name=best_match.name,
        category=best_match.category,
        severity=severity,
        industry=best_match.industry,
        confidence=round(confidence, 2),
        root_cause_category=root_cause,
        description=best_match.description,
        recommended_actions=actions,
    )


def _fallback_classify(desc: str, industry: Industry) -> DefectDefinition | None:
    """Attempt category-level matching when keyword matching fails."""
    category_keywords = {
        "dimensional": ["dimension", "size", "length", "width", "height", "diameter", "tolerance"],
        "surface": ["surface", "finish", "appearance", "visual"],
        "structural": ["structure", "integrity", "internal"],
        "solder": ["solder", "joint", "reflow"],
        "component": ["component", "part", "placement"],
        "paint": ["paint", "coating", "color"],
        "weld": ["weld", "welding", "joint"],
    }
    for cat, keywords in category_keywords.items():
        for kw in keywords:
            if kw in desc:
                # Return first defect of this category in the industry
                for d in _TAXONOMY_BY_INDUSTRY.get(industry, DEFECT_TAXONOMY):
                    if d.category == cat:
                        return d
    return None


def _determine_severity(
    defect_def: DefectDefinition,
    measurements: Optional[dict[str, Any]] = None,
    context: Optional[dict[str, Any]] = None,
) -> Severity:
    """Determine severity, potentially overriding default based on measurement data."""
    severity = defect_def.default_severity

    if measurements:
        actual = measurements.get("actual")
        usl = measurements.get("usl")
        lsl = measurements.get("lsl")

        if actual is not None and usl is not None and lsl is not None:
            tolerance_range = usl - lsl
            if tolerance_range > 0:
                # How far outside spec?
                if actual > usl:
                    deviation_pct = (actual - usl) / tolerance_range * 100
                elif actual < lsl:
                    deviation_pct = (lsl - actual) / tolerance_range * 100
                else:
                    deviation_pct = 0

                # Escalate severity based on deviation magnitude
                if deviation_pct > 50:
                    severity = Severity.CRITICAL
                elif deviation_pct > 20:
                    severity = max(severity, Severity.MAJOR, key=lambda s: list(Severity).index(s))

    if context:
        if context.get("safety_critical", False):
            severity = Severity.CRITICAL
        if context.get("customer_reported", False) and severity == Severity.MINOR:
            severity = Severity.MAJOR

    return severity


def _get_recommended_actions(defect_def: DefectDefinition, severity: Severity) -> list[str]:
    """Generate recommended actions based on defect and severity."""
    actions = []

    # Severity-based actions
    if severity == Severity.CRITICAL:
        actions.extend([
            "STOP: Quarantine affected lot immediately",
            "Notify quality manager and customer (if shipped)",
            "Initiate CAPA with 8D problem-solving",
            "Perform 100% sort of suspect inventory",
        ])
    elif severity == Severity.MAJOR:
        actions.extend([
            "Segregate non-conforming material",
            "Issue Non-Conformance Report (NCR)",
            "Review disposition: rework, use-as-is, or scrap",
            "Evaluate need for CAPA",
        ])
    elif severity == Severity.MINOR:
        actions.extend([
            "Document defect in inspection record",
            "Accept/reject per sampling plan results",
            "Monitor trend for escalation",
        ])
    else:
        actions.extend([
            "Log observation for trending purposes",
            "No immediate action required",
        ])

    # Category-specific actions
    if defect_def.category == "dimensional":
        actions.append("Verify measurement system (gage R&R current?)")
        actions.append("Check tooling wear and setup parameters")
    elif defect_def.category == "surface":
        actions.append("Review handling and packaging procedures")
    elif defect_def.category == "solder":
        actions.append("Review reflow profile and solder paste condition")
    elif defect_def.category in ("paint", "coating"):
        actions.append("Review spray parameters and booth conditions")
    elif defect_def.category == "weld":
        actions.append("Review weld parameters and operator certification")

    return actions


def get_defect_by_code(code: str) -> DefectDefinition | None:
    """Look up a defect definition by its code."""
    return _TAXONOMY_BY_CODE.get(code)


def list_defect_codes(industry: Industry | str | None = None) -> list[dict[str, str]]:
    """List available defect codes, optionally filtered by industry."""
    if industry is not None:
        if isinstance(industry, str):
            try:
                industry = Industry(industry)
            except ValueError:
                industry = None

    results = []
    for d in DEFECT_TAXONOMY:
        if industry is None or d.industry == industry:
            results.append({
                "code": d.code,
                "name": d.name,
                "category": d.category,
                "industry": d.industry.value,
                "severity": d.default_severity.value,
            })
    return results


def get_severity_criteria() -> dict[str, dict]:
    """Return severity level definitions and criteria."""
    return {s.value: v for s, v in SEVERITY_CRITERIA.items()}


def classify_severity_from_measurements(
    actual: float, nominal: float, usl: float, lsl: float
) -> Severity:
    """Classify severity purely from measurement deviation."""
    if actual > usl or actual < lsl:
        tolerance_range = usl - lsl
        if tolerance_range <= 0:
            return Severity.MAJOR
        if actual > usl:
            deviation_pct = (actual - usl) / tolerance_range * 100
        else:
            deviation_pct = (lsl - actual) / tolerance_range * 100

        if deviation_pct > 50:
            return Severity.CRITICAL
        elif deviation_pct > 20:
            return Severity.MAJOR
        else:
            return Severity.MINOR
    else:
        # In spec but check proximity to limits
        margin_upper = (usl - actual) / (usl - lsl) * 100 if usl != lsl else 100
        margin_lower = (actual - lsl) / (usl - lsl) * 100 if usl != lsl else 100
        min_margin = min(margin_upper, margin_lower)
        if min_margin < 5:
            return Severity.OBSERVATION
    return Severity.OBSERVATION
