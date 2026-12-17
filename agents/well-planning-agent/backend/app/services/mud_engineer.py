"""Drilling fluid (mud) design service.

Handles WBM/OBM/SBM selection, property calculations, ECD management,
and additive recommendations for each hole section.
"""

from __future__ import annotations

import math
from typing import Any


# Standard mud system formulations
MUD_SYSTEMS: dict[str, dict[str, Any]] = {
    "wbm": {
        "name": "Water-Based Mud",
        "base_fluid": "Fresh water / seawater",
        "advantages": [
            "Environmentally friendly",
            "Lower cost",
            "Easier disposal",
            "No hydrocarbon contamination of cuttings",
        ],
        "disadvantages": [
            "Poor shale inhibition",
            "Higher torque and drag",
            "Temperature limitations (~300F)",
            "Bit balling in reactive clays",
        ],
        "typical_additives": {
            "viscosifier": "Bentonite (15-25 lb/bbl)",
            "filtration_control": "PAC / CMC (0.5-2 lb/bbl)",
            "weighting_agent": "Barite (as needed for density)",
            "ph_control": "Caustic soda (0.25-0.5 lb/bbl)",
            "deflocculant": "Lignosulfonate (2-4 lb/bbl)",
            "lubricant": "Glycol (2-5% by volume)",
            "shale_inhibitor": "KCl (3-7% by weight)",
        },
    },
    "obm": {
        "name": "Oil-Based Mud",
        "base_fluid": "Diesel / mineral oil",
        "advantages": [
            "Excellent shale inhibition",
            "High temperature stability (>400F)",
            "Superior lubricity (lower torque/drag)",
            "Good wellbore stability",
            "Corrosion protection",
        ],
        "disadvantages": [
            "Environmental disposal concerns",
            "Higher cost ($50-150/bbl)",
            "Difficult kick detection (gas solubility)",
            "Lost circulation harder to cure",
            "Rubber degradation risk",
        ],
        "typical_additives": {
            "emulsifier": "Primary emulsifier (4-8 lb/bbl)",
            "wetting_agent": "Secondary emulsifier (2-4 lb/bbl)",
            "weighting_agent": "Barite (as needed for density)",
            "filtration_control": "Organophilic lignite (4-6 lb/bbl)",
            "viscosifier": "Organophilic clay (2-6 lb/bbl)",
            "lime": "Lime (2-5 lb/bbl)",
            "calcium_chloride": "CaCl2 brine (internal phase, 20-30% salinity)",
        },
    },
    "sbm": {
        "name": "Synthetic-Based Mud",
        "base_fluid": "Ester / olefin / isomerized olefin",
        "advantages": [
            "OBM-like performance",
            "Reduced environmental impact vs OBM",
            "Offshore discharge allowed in many jurisdictions",
            "Excellent shale inhibition",
            "Low toxicity",
        ],
        "disadvantages": [
            "Highest cost ($100-300/bbl)",
            "Similar kick detection issues as OBM",
            "Specialized handling required",
        ],
        "typical_additives": {
            "emulsifier": "Synthetic emulsifier (4-8 lb/bbl)",
            "wetting_agent": "Wetting agent (2-4 lb/bbl)",
            "weighting_agent": "Barite / Ilmenite (as needed)",
            "filtration_control": "Synthetic filtrate reducer (4-6 lb/bbl)",
            "viscosifier": "Organophilic clay (2-4 lb/bbl)",
            "lime": "Lime (2-5 lb/bbl)",
            "brine_phase": "CaCl2 brine (internal phase)",
        },
    },
}


class MudEngineer:
    """Designs drilling fluid programs for each hole section."""

    def design_mud_program(
        self,
        mud_type: str,
        mud_weight_ppg: float,
        depth_from: float,
        depth_to: float,
        pore_pressure: float = 8.6,
        frac_gradient: float = 14.5,
        hole_size: float = 12.25,
        pipe_od: float = 5.0,
        flow_rate_gpm: float = 500.0,
        temperature_f: float = 200.0,
    ) -> dict[str, Any]:
        """Design a mud program for a hole section.

        Args:
            mud_type: wbm, obm, or sbm.
            mud_weight_ppg: Target mud weight in ppg.
            depth_from: Top of hole section (ft MD).
            depth_to: Bottom of hole section (ft MD).
            pore_pressure: Pore pressure gradient (ppg).
            frac_gradient: Fracture gradient (ppg).
            hole_size: Hole diameter in inches.
            pipe_od: Drill pipe OD in inches.
            flow_rate_gpm: Flow rate in gallons per minute.
            temperature_f: Bottomhole temperature in Fahrenheit.

        Returns:
            Dict with mud properties, ECD, additives, and window analysis.
        """
        system = MUD_SYSTEMS.get(mud_type, MUD_SYSTEMS["wbm"])
        section_length = depth_to - depth_from

        # Compute rheological properties based on mud type and weight
        rheology = self._compute_rheology(mud_type, mud_weight_ppg, temperature_f)

        # ECD calculation
        ecd = self._compute_ecd(
            mud_weight_ppg, rheology["plastic_viscosity"],
            rheology["yield_point"], flow_rate_gpm,
            hole_size, pipe_od, depth_to,
        )

        # Mud weight window check
        window = self._check_mud_weight_window(
            mud_weight_ppg, ecd, pore_pressure, frac_gradient
        )

        # Hydraulics
        hydraulics = self._compute_hydraulics(
            mud_weight_ppg, rheology["plastic_viscosity"],
            rheology["yield_point"], flow_rate_gpm,
            hole_size, pipe_od,
        )

        # Barite requirement for weighting up
        barite_required = self._compute_barite_requirement(
            current_weight=8.6 if mud_type == "wbm" else 7.0,
            target_weight=mud_weight_ppg,
            volume_bbl=self._estimate_system_volume(hole_size, pipe_od, section_length),
        )

        # Select additives based on conditions
        additives = self._recommend_additives(mud_type, mud_weight_ppg, temperature_f, depth_to)

        return {
            "mud_type": mud_type,
            "system_name": system["name"],
            "base_fluid": system["base_fluid"],
            "mud_weight_ppg": mud_weight_ppg,
            "plastic_viscosity": rheology["plastic_viscosity"],
            "yield_point": rheology["yield_point"],
            "gel_strength_10s": rheology["gel_10s"],
            "gel_strength_10m": rheology["gel_10m"],
            "filtrate_loss_ml": rheology["filtrate_loss"],
            "ph": rheology["ph"],
            "chlorides_ppm": rheology["chlorides"],
            "ecd_ppg": round(ecd, 2),
            "pore_pressure_ppg": pore_pressure,
            "frac_gradient_ppg": frac_gradient,
            "mud_weight_window": window,
            "hydraulics": hydraulics,
            "barite_required_sacks": round(barite_required, 0),
            "system_volume_bbl": round(
                self._estimate_system_volume(hole_size, pipe_od, section_length), 0
            ),
            "additives": additives,
            "properties": {
                "advantages": system["advantages"],
                "disadvantages": system["disadvantages"],
                "temperature_f": temperature_f,
                "section_length_ft": section_length,
                **rheology,
            },
        }

    def _compute_rheology(self, mud_type: str, mud_weight: float, temperature: float) -> dict[str, Any]:
        """Compute rheological properties based on mud type, weight, and temperature."""
        # Base properties scale with mud weight
        weight_factor = mud_weight / 10.0

        if mud_type == "wbm":
            pv = 12.0 * weight_factor + 3.0
            yp = 8.0 * weight_factor + 2.0
            gel_10s = 4.0 * weight_factor
            gel_10m = 10.0 * weight_factor
            filtrate = max(8.0 - weight_factor * 2, 2.0)
            ph = 9.5
            chlorides = 500.0
        elif mud_type == "obm":
            pv = 18.0 * weight_factor + 2.0
            yp = 6.0 * weight_factor + 4.0
            gel_10s = 5.0 * weight_factor
            gel_10m = 8.0 * weight_factor
            filtrate = max(4.0 - weight_factor, 0.5)
            ph = 0.0  # pH not applicable for OBM
            chlorides = 0.0
        else:  # sbm
            pv = 16.0 * weight_factor + 2.0
            yp = 7.0 * weight_factor + 3.0
            gel_10s = 5.0 * weight_factor
            gel_10m = 9.0 * weight_factor
            filtrate = max(3.5 - weight_factor, 0.5)
            ph = 0.0
            chlorides = 0.0

        # Temperature effects: viscosity decreases with temperature
        temp_factor = max(1.0 - (temperature - 150) * 0.002, 0.5) if temperature > 150 else 1.0
        pv *= temp_factor
        yp *= temp_factor

        return {
            "plastic_viscosity": round(pv, 1),
            "yield_point": round(yp, 1),
            "gel_10s": round(max(gel_10s, 2.0), 1),
            "gel_10m": round(max(gel_10m, 5.0), 1),
            "filtrate_loss": round(max(filtrate, 0.5), 1),
            "ph": ph,
            "chlorides": chlorides,
        }

    def _compute_ecd(
        self,
        mud_weight: float,
        pv: float,
        yp: float,
        flow_rate: float,
        hole_size: float,
        pipe_od: float,
        tvd: float,
    ) -> float:
        """Compute Equivalent Circulating Density.

        ECD = MW + (annular_pressure_loss / 0.052 / TVD)

        Uses Bingham plastic model for annular pressure loss:
        dP/dL = (PV * Va) / (1000 * (Dh-Dp)^2) + (YP) / (200 * (Dh-Dp))
        """
        if tvd <= 0:
            return mud_weight

        # Annular velocity (ft/min)
        annular_area = (hole_size**2 - pipe_od**2) / 1029.4
        va = flow_rate / annular_area if annular_area > 0 else 0

        # Annular pressure loss per 1000 ft (psi) - Bingham plastic
        dh_dp = hole_size - pipe_od
        if dh_dp <= 0:
            return mud_weight

        dp_per_1000ft = (pv * va) / (1000 * dh_dp**2) + yp / (200 * dh_dp)

        # Total annular pressure loss
        total_dp = dp_per_1000ft * tvd / 1000.0

        # ECD
        ecd = mud_weight + total_dp / (0.052 * tvd)
        return ecd

    @staticmethod
    def _check_mud_weight_window(
        mud_weight: float,
        ecd: float,
        pore_pressure: float,
        frac_gradient: float,
    ) -> dict[str, Any]:
        """Analyze mud weight window margins.

        The mud weight must be:
        - Above pore pressure (to prevent kicks)
        - Below fracture gradient (to prevent lost circulation)
        - ECD must also be below fracture gradient while circulating
        """
        static_margin_above_pp = mud_weight - pore_pressure
        static_margin_below_fg = frac_gradient - mud_weight
        ecd_margin_below_fg = frac_gradient - ecd

        return {
            "pore_pressure_ppg": pore_pressure,
            "mud_weight_ppg": mud_weight,
            "ecd_ppg": round(ecd, 2),
            "frac_gradient_ppg": frac_gradient,
            "static_overbalance_ppg": round(static_margin_above_pp, 2),
            "static_underbalance_frac_ppg": round(static_margin_below_fg, 2),
            "ecd_margin_to_frac_ppg": round(ecd_margin_below_fg, 2),
            "window_adequate": static_margin_above_pp >= 0.3 and ecd_margin_below_fg >= 0.2,
            "warnings": self._generate_window_warnings(
                static_margin_above_pp, static_margin_below_fg, ecd_margin_below_fg
            ),
        }

    @staticmethod
    def _generate_window_warnings(
        margin_pp: float, margin_fg: float, ecd_margin: float
    ) -> list[str]:
        """Generate warnings based on mud weight window analysis."""
        warnings = []
        if margin_pp < 0:
            warnings.append("CRITICAL: Mud weight below pore pressure - kick risk")
        elif margin_pp < 0.3:
            warnings.append("WARNING: Low overbalance (<0.3 ppg) - monitor for gas influx")
        elif margin_pp < 0.5:
            warnings.append("CAUTION: Overbalance less than 0.5 ppg margin")

        if margin_fg < 0:
            warnings.append("CRITICAL: Mud weight exceeds fracture gradient - losses expected")
        elif margin_fg < 0.5:
            warnings.append("WARNING: Low margin to fracture gradient - manage ECD carefully")

        if ecd_margin < 0:
            warnings.append("CRITICAL: ECD exceeds fracture gradient - induced fractures while circulating")
        elif ecd_margin < 0.3:
            warnings.append("WARNING: ECD within 0.3 ppg of frac gradient - reduce flow rate or manage annular losses")

        if not warnings:
            warnings.append("Mud weight window is adequate with acceptable margins")

        return warnings

    @staticmethod
    def _compute_hydraulics(
        mud_weight: float, pv: float, yp: float,
        flow_rate: float, hole_size: float, pipe_od: float,
    ) -> dict[str, Any]:
        """Compute basic drilling hydraulics."""
        # Annular velocity
        annular_area = (hole_size**2 - pipe_od**2) / 1029.4
        va = flow_rate / annular_area if annular_area > 0 else 0

        # Pipe velocity
        pipe_area = pipe_od**2 / 1029.4  # Using pipe ID approximation
        vp = flow_rate / (pipe_area * 0.7) if pipe_area > 0 else 0  # ~70% of OD for ID

        # Reynolds number (annular)
        re_annular = 928 * mud_weight * va * (hole_size - pipe_od) / pv if pv > 0 else 0

        # Bit hydraulic horsepower (estimated for 3 x 12/32" nozzles)
        nozzle_area = 3 * math.pi * (12.0 / 32.0 / 2.0) ** 2
        pressure_drop_bit = 8.311e-5 * mud_weight * flow_rate**2 / nozzle_area**2 if nozzle_area > 0 else 0
        hhp_bit = pressure_drop_bit * flow_rate / 1714

        return {
            "annular_velocity_ft_min": round(va, 1),
            "pipe_velocity_ft_min": round(vp, 1),
            "reynolds_number_annular": round(re_annular, 0),
            "flow_regime": "turbulent" if re_annular > 2100 else "laminar",
            "bit_pressure_drop_psi": round(pressure_drop_bit, 0),
            "bit_hydraulic_hp": round(hhp_bit, 1),
            "nozzle_velocity_ft_s": round(
                flow_rate / (3.117 * nozzle_area) if nozzle_area > 0 else 0, 1
            ),
        }

    @staticmethod
    def _compute_barite_requirement(
        current_weight: float, target_weight: float, volume_bbl: float
    ) -> float:
        """Compute barite needed to weight up mud system.

        Sacks = (volume_bbl * 350 * (target - current)) / (35 - 350 * target / 8.33)
        Barite SG = 4.2, density = 35 lb/gal
        """
        if target_weight <= current_weight:
            return 0.0
        numerator = volume_bbl * 42 * (target_weight - current_weight)  # 42 gal/bbl
        denominator = (35.0 / 8.33) - target_weight  # max weight achievable limited
        if denominator <= 0:
            return volume_bbl * 50  # approximate high value
        barite_gal = numerator / denominator
        barite_lbs = barite_gal * 35.0 / 8.33
        sacks = barite_lbs / 100.0  # 100 lb sacks
        return max(sacks, 0)

    @staticmethod
    def _estimate_system_volume(hole_size: float, pipe_od: float, length: float) -> float:
        """Estimate mud system volume in barrels."""
        # Annular volume
        annular_vol = (hole_size**2 - pipe_od**2) / 1029.4 * length
        # Pipe volume (approximate ID as 0.8 * OD)
        pipe_id = pipe_od * 0.8
        pipe_vol = pipe_id**2 / 1029.4 * length
        # Surface system (pits) - typically 2x hole volume
        surface_vol = annular_vol * 2
        return annular_vol + pipe_vol + surface_vol

    @staticmethod
    def _recommend_additives(
        mud_type: str, mud_weight: float, temperature: float, depth: float
    ) -> dict[str, Any]:
        """Recommend specific additives based on conditions."""
        system = MUD_SYSTEMS.get(mud_type, MUD_SYSTEMS["wbm"])
        additives = dict(system["typical_additives"])

        # Adjust for high temperature
        if temperature > 300 and mud_type == "wbm":
            additives["high_temp_stabilizer"] = "Sulfonated lignite (4-6 lb/bbl)"
            additives["viscosifier"] = "Sepiolite clay (replaces bentonite above 300F)"

        # Adjust for high mud weight
        if mud_weight > 14.0:
            additives["rheology_modifier"] = "Deflocculant (increase dosage to 4-6 lb/bbl)"
            additives["sag_prevention"] = "Viscosifier supplement for barite sag prevention"

        # Adjust for deep wells
        if depth > 15000:
            additives["corrosion_inhibitor"] = "Oxygen scavenger + filming amine"
            if mud_type == "wbm":
                additives["recommendation"] = "Consider switching to OBM/SBM for better stability at depth"

        return additives
