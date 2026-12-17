"""Drilling risk assessment service.

Identifies and scores drilling hazards including lost circulation,
stuck pipe, kicks, wellbore instability, equipment failure, H2S,
shallow water flow, and environmental risks.
"""

from __future__ import annotations

from typing import Any


# Risk category definitions with factors and mitigations
RISK_DEFINITIONS: dict[str, dict[str, Any]] = {
    "lost_circulation": {
        "description": "Partial or total loss of drilling fluid into the formation",
        "risk_factors": [
            "Naturally fractured zones (carbonates, chalk)",
            "Depleted reservoir zones (lower pore pressure from production)",
            "Unconsolidated formations (gravel, sand)",
            "Cavernous zones (vugs, karst)",
            "High mud weight exceeding fracture gradient",
            "Surge pressure during tripping",
        ],
        "mitigations": [
            "Pre-treat mud with lost circulation material (LCM): nut shells, fibrous, granular blend",
            "Maintain mud weight within 0.5 ppg of planned to avoid induced fractures",
            "Use managed pressure drilling (MPD) through narrow-margin zones",
            "Stage cementing through weak zones",
            "Pre-spot LCM pill ahead of drilling known loss zones",
            "Monitor flow returns continuously for early detection",
        ],
        "indicators": [
            "Decreasing flow returns (partial losses)",
            "Complete loss of returns (total losses)",
            "Drop in standpipe pressure",
            "Unable to fill annulus on trips",
        ],
        "severity_base": {"probability": 3, "consequence": 3},
    },
    "stuck_pipe": {
        "description": "Inability to move drill string axially or rotationally",
        "risk_factors": [
            "Differential sticking in permeable zones with high overbalance",
            "Mechanical sticking from key seating in dogleg areas",
            "Packoff from sloughing shales or inadequate hole cleaning",
            "Ledges in interbedded formations",
            "Swelling clays (montmorillonite) contacting WBM",
            "Undergauge hole in hard abrasive formations",
        ],
        "mitigations": [
            "Minimize stationary time in open hole (keep pipe moving)",
            "Reduce overbalance where possible (use MPD if needed)",
            "Maintain proper hole cleaning: flow rate, pipe rotation, wiper trips",
            "Use OBM/SBM in reactive shale sections for better lubricity",
            "Ream through tight spots and doglegs",
            "Spot free pipe agent if differential sticking occurs",
            "Maintain jar placement in BHA for stuck pipe recovery",
        ],
        "indicators": [
            "Increasing drag and torque trends",
            "Overpull on connections",
            "Tight spots while tripping",
            "Excessive reaming required",
        ],
        "severity_base": {"probability": 3, "consequence": 4},
    },
    "kick": {
        "description": "Uncontrolled influx of formation fluid into wellbore",
        "risk_factors": [
            "Abnormal pore pressure (geopressured zones)",
            "Insufficient mud weight to balance formation pressure",
            "Swabbing effect during trip out (pulling too fast)",
            "Gas-cut mud reducing hydrostatic pressure",
            "Drilling into pressurized fault zones",
            "Failure to keep hole full while tripping",
        ],
        "mitigations": [
            "Maintain mud weight at or above pore pressure plus trip margin (0.2-0.5 ppg)",
            "Monitor pit volume continuously with pit volume totalizer (PVT)",
            "Flow check before and after connections",
            "Control trip speed to minimize swab/surge pressure",
            "Pre-recorded kicksheet available at all times",
            "Regular BOP drills and equipment testing per regulations",
            "Kill mud mixed and available before entering overpressured zones",
        ],
        "indicators": [
            "Pit volume gain (primary indicator)",
            "Increased flow rate (flow rate increase while pumps off)",
            "Drilling break (sudden increase in ROP)",
            "Decrease in pump pressure",
            "Gas cut in mud returns",
        ],
        "severity_base": {"probability": 2, "consequence": 5},
    },
    "wellbore_instability": {
        "description": "Hole enlargement, collapse, or breakout causing operational difficulties",
        "risk_factors": [
            "Reactive shales (smectite/montmorillonite-rich)",
            "Tectonic stress anisotropy (high σH/σh ratio)",
            "Mud/formation chemical incompatibility",
            "Insufficient mud weight to support borehole wall",
            "Time-dependent shale degradation",
            "High deviation through stressed formations",
        ],
        "mitigations": [
            "Use inhibitive mud system (KCl/glycol WBM or OBM/SBM)",
            "Maintain mud weight within geomechanical safe window",
            "Minimize open hole exposure time (drill and case quickly)",
            "Control filtrate invasion with proper fluid loss additives",
            "Consider wellbore strengthening techniques (stress cage)",
            "Adjust trajectory to favorable stress orientation",
        ],
        "indicators": [
            "Cavings in shale shaker (splintery = stress, tabular = underbalance)",
            "Increasing torque and drag",
            "Fill on bottom after connections",
            "Tight hole / reaming required",
            "Pack-offs while tripping",
        ],
        "severity_base": {"probability": 3, "consequence": 3},
    },
    "equipment_failure": {
        "description": "Failure of drilling equipment causing NPT or safety incidents",
        "risk_factors": [
            "Drill pipe fatigue (repeated bending in high-dogleg areas)",
            "BHA component failure",
            "Rig equipment breakdown (top drive, pumps, drawworks)",
            "BOP malfunction",
            "Downhole tool failure (MWD/LWD, motors, RSS)",
        ],
        "mitigations": [
            "Implement preventive maintenance program",
            "Inspect drill pipe (EMI, visual) per API RP 7G-2",
            "BOP testing per regulatory requirements (weekly, after disconnect)",
            "Maintain critical spare inventory on location",
            "Fatigue management: limit DLS exposure, rotate pipe strings",
        ],
        "indicators": [
            "Washout in drill pipe (drop in standpipe pressure)",
            "MWD/LWD signal loss",
            "Erratic torque indicating motor stall",
            "BOP function test failures",
        ],
        "severity_base": {"probability": 2, "consequence": 3},
    },
    "h2s_exposure": {
        "description": "Hydrogen sulfide gas exposure risk during drilling operations",
        "risk_factors": [
            "Known H2S-bearing formations in the area",
            "Drilling through anhydrite or carbonate reservoirs",
            "Thermal cracking of sulfate-containing minerals",
            "Historical H2S encounters in offset wells",
        ],
        "mitigations": [
            "H2S contingency plan in place per OSHA 29 CFR 1910.1000",
            "Fixed and portable H2S monitors at critical locations",
            "Breathing apparatus (SCBA) available for all personnel",
            "H2S scavenger in mud system (zinc-based compounds)",
            "Conduct H2S safety training and drills",
            "Wind indicators and escape route planning",
            "Sour service metallurgy for all exposed equipment (NACE MR0175)",
        ],
        "indicators": [
            "H2S detector alarms at 10 ppm action level",
            "Sulfide levels in mud returns (Garrett Gas Train)",
            "Tarnishing of copper/brass fittings",
            "Rotten egg odor (extremely dangerous indicator)",
        ],
        "severity_base": {"probability": 2, "consequence": 5},
    },
    "shallow_water_flow": {
        "description": "Uncontrolled flow of water from shallow sands (deepwater wells)",
        "risk_factors": [
            "Deepwater Gulf of Mexico operations",
            "Overpressured shallow sands above structural closure",
            "Drilling without riser (36\" and 26\" hole sections)",
        ],
        "mitigations": [
            "Seismic evaluation of shallow hazards before drilling",
            "Pilot hole with LWD for pore pressure detection",
            "Weighted mud in surface holes if pressured sands expected",
            "Rapid cement placement after drilling through sand bodies",
        ],
        "indicators": [
            "Water flow from seafloor around conductor",
            "Mudline displacement visible on ROV",
            "Loss of cement returns",
        ],
        "severity_base": {"probability": 2, "consequence": 4},
    },
    "environmental": {
        "description": "Environmental contamination or regulatory non-compliance",
        "risk_factors": [
            "Spills of drilling fluid or chemicals on surface",
            "Release of formation fluids (oil, gas, H2S)",
            "Cuttings discharge in environmentally sensitive areas",
            "Groundwater contamination from surface casing integrity failure",
        ],
        "mitigations": [
            "Secondary containment for all chemical storage",
            "Closed-loop mud system where required",
            "Proper cuttings management (box and haul, re-injection)",
            "Cement surface casing to surface to protect groundwater",
            "Spill response plan and equipment on location",
            "Regular environmental audits and inspections",
        ],
        "indicators": [
            "Visible sheen on nearby water bodies",
            "Soil discoloration around well site",
            "Failed casing integrity tests",
            "Abnormal fluid in monitoring wells",
        ],
        "severity_base": {"probability": 2, "consequence": 4},
    },
}


class RiskAssessor:
    """Assesses and scores drilling risks for well planning."""

    def analyze_risk(
        self,
        category: str,
        probability: int,
        consequence: int,
        depth_from: float | None = None,
        depth_to: float | None = None,
    ) -> dict[str, Any]:
        """Analyze a specific risk category and return detailed assessment.

        Args:
            category: Risk category key.
            probability: User-assigned probability (1-5).
            consequence: User-assigned consequence (1-5).
            depth_from: Depth range start (optional).
            depth_to: Depth range end (optional).

        Returns:
            Dict with risk score, level, factors, mitigations, and recommended actions.
        """
        definition = RISK_DEFINITIONS.get(category, {})
        risk_score = probability * consequence
        risk_level = self._risk_level(risk_score)

        return {
            "category": category,
            "probability": probability,
            "consequence": consequence,
            "risk_score": risk_score,
            "risk_level": risk_level,
            "risk_color": self._risk_color(risk_score),
            "depth_range": {
                "from_ft": depth_from,
                "to_ft": depth_to,
            },
            "description": definition.get("description", ""),
            "risk_factors": definition.get("risk_factors", []),
            "mitigations": definition.get("mitigations", []),
            "indicators": definition.get("indicators", []),
            "recommended_actions": self._get_recommended_actions(category, risk_score),
            "monitoring_plan": self._get_monitoring_plan(category),
        }

    def generate_risk_register(
        self,
        well_depth: float,
        well_type: str,
        has_h2s: bool = False,
        is_offshore: bool = False,
        has_depleted_zones: bool = False,
        has_reactive_shales: bool = False,
        has_abnormal_pressure: bool = False,
    ) -> list[dict[str, Any]]:
        """Auto-generate a risk register based on well conditions.

        Adjusts base probabilities and consequences based on well parameters.
        """
        register = []

        for cat_key, cat_def in RISK_DEFINITIONS.items():
            base_prob = cat_def["severity_base"]["probability"]
            base_cons = cat_def["severity_base"]["consequence"]

            # Adjust based on well conditions
            adj_prob = base_prob
            adj_cons = base_cons

            if well_depth > 15000:
                adj_prob = min(adj_prob + 1, 5)
            if well_depth > 20000:
                adj_cons = min(adj_cons + 1, 5)

            if cat_key == "lost_circulation" and has_depleted_zones:
                adj_prob = min(adj_prob + 2, 5)
            if cat_key == "stuck_pipe" and has_reactive_shales:
                adj_prob = min(adj_prob + 1, 5)
            if cat_key == "kick" and has_abnormal_pressure:
                adj_prob = min(adj_prob + 2, 5)
                adj_cons = 5
            if cat_key == "wellbore_instability" and has_reactive_shales:
                adj_prob = min(adj_prob + 2, 5)
            if cat_key == "h2s_exposure" and not has_h2s:
                adj_prob = 1
                adj_cons = 1
            if cat_key == "shallow_water_flow" and not is_offshore:
                adj_prob = 1
                adj_cons = 1
            if cat_key == "environmental" and is_offshore:
                adj_cons = min(adj_cons + 1, 5)

            risk_data = self.analyze_risk(
                category=cat_key,
                probability=adj_prob,
                consequence=adj_cons,
            )
            register.append(risk_data)

        # Sort by risk score descending
        register.sort(key=lambda r: r["risk_score"], reverse=True)
        return register

    @staticmethod
    def build_risk_matrix() -> dict[str, Any]:
        """Build a 5x5 risk matrix with color coding.

        Returns a matrix structure suitable for frontend rendering.
        """
        matrix = {}
        for prob in range(1, 6):
            for cons in range(1, 6):
                score = prob * cons
                if score >= 15:
                    color = "red"
                    level = "Extreme"
                elif score >= 10:
                    color = "orange"
                    level = "High"
                elif score >= 5:
                    color = "yellow"
                    level = "Medium"
                else:
                    color = "green"
                    level = "Low"
                matrix[f"{prob}_{cons}"] = {
                    "probability": prob,
                    "consequence": cons,
                    "score": score,
                    "color": color,
                    "level": level,
                }

        return {
            "matrix": matrix,
            "probability_labels": {
                1: "Rare (<5%)",
                2: "Unlikely (5-20%)",
                3: "Possible (20-50%)",
                4: "Likely (50-80%)",
                5: "Almost Certain (>80%)",
            },
            "consequence_labels": {
                1: "Negligible (<$50K, no injury)",
                2: "Minor ($50K-$250K, first aid)",
                3: "Moderate ($250K-$1M, medical treatment)",
                4: "Major ($1M-$10M, serious injury)",
                5: "Catastrophic (>$10M, fatality, blowout)",
            },
        }

    @staticmethod
    def _risk_level(score: int) -> str:
        """Map risk score to level."""
        if score >= 15:
            return "Extreme"
        if score >= 10:
            return "High"
        if score >= 5:
            return "Medium"
        return "Low"

    @staticmethod
    def _risk_color(score: int) -> str:
        """Map risk score to color for UI display."""
        if score >= 15:
            return "#EF4444"  # red
        if score >= 10:
            return "#F97316"  # orange
        if score >= 5:
            return "#EAB308"  # yellow
        return "#22C55E"  # green

    @staticmethod
    def _get_recommended_actions(category: str, risk_score: int) -> list[str]:
        """Get recommended actions based on risk category and score."""
        actions = []

        if risk_score >= 15:
            actions.append("STOP: Conduct toolbox talk with all crew before proceeding")
            actions.append("Ensure senior supervisor is present for this operation")
            actions.append("Review contingency plan with driller and company man")

        if risk_score >= 10:
            actions.append("Brief all crew on specific hazard and response procedures")
            actions.append("Pre-position mitigation equipment and materials")

        # Category-specific actions
        category_actions: dict[str, list[str]] = {
            "lost_circulation": [
                "Pre-mix LCM pills (10 ppb fine/medium/coarse blend)",
                "Have cement unit on standby for severe losses",
            ],
            "stuck_pipe": [
                "Minimize static time - keep pipe moving in open hole",
                "Spot free pipe agent if pipe is stationary >5 minutes",
            ],
            "kick": [
                "Verify kill mud weight and volume is available",
                "Test BOP before entering target zone",
                "Review well control procedures with driller",
            ],
            "wellbore_instability": [
                "Monitor cavings at shakers - quantify volume and type",
                "Be prepared to increase mud weight or add inhibitors",
            ],
            "h2s_exposure": [
                "Verify all H2S monitors are calibrated and functioning",
                "Confirm wind direction and muster point locations",
                "Verify SCBA units are charged and accessible",
            ],
        }

        actions.extend(category_actions.get(category, []))
        return actions

    @staticmethod
    def _get_monitoring_plan(category: str) -> dict[str, Any]:
        """Get monitoring plan for a risk category."""
        plans: dict[str, dict[str, Any]] = {
            "lost_circulation": {
                "frequency": "Continuous",
                "parameters": ["Flow out vs flow in", "Pit volume trends", "Standpipe pressure"],
                "tools": ["Flow meter", "Pit volume totalizer", "Trip tank"],
            },
            "stuck_pipe": {
                "frequency": "Every connection / every 30 minutes",
                "parameters": ["Torque trends", "Drag trends", "Overpull values"],
                "tools": ["Surface torque/weight sensors", "Downhole WOB sensor"],
            },
            "kick": {
                "frequency": "Continuous",
                "parameters": ["Pit volume", "Flow rate", "Mud weight in/out", "Gas in mud"],
                "tools": ["PVT", "Flow paddle", "Mud balance", "Gas chromatograph"],
            },
            "wellbore_instability": {
                "frequency": "Every circulation cycle",
                "parameters": ["Caving volume/type", "Torque/drag trends", "Caliper log data"],
                "tools": ["Shale shaker monitoring", "ECD measurements", "Caliper log"],
            },
            "equipment_failure": {
                "frequency": "Per maintenance schedule",
                "parameters": ["Equipment runtime hours", "Vibration data", "Function test results"],
                "tools": ["Condition monitoring system", "BOP test records"],
            },
            "h2s_exposure": {
                "frequency": "Continuous when in H2S zone",
                "parameters": ["H2S ppm at detectors", "Sulfide in mud", "Wind direction"],
                "tools": ["Fixed H2S monitors", "Garrett Gas Train", "Wind sock"],
            },
            "shallow_water_flow": {
                "frequency": "During surface hole drilling",
                "parameters": ["Seafloor observations", "Annular pressure", "Cement returns"],
                "tools": ["ROV", "Pressure sensors", "Seismic data"],
            },
            "environmental": {
                "frequency": "Daily inspections",
                "parameters": ["Containment integrity", "Fluid inventory", "Emissions"],
                "tools": ["Visual inspection", "Inventory tracking", "Monitoring wells"],
            },
        }
        return plans.get(category, {"frequency": "As needed", "parameters": [], "tools": []})
