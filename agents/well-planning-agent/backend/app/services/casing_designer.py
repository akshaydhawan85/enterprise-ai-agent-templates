"""Casing string design service.

Computes burst, collapse, and tension ratings with safety factors for
each casing string. Implements API 5CT grade properties, biaxial design
(von Mises), and cement volume calculations.
"""

from __future__ import annotations

import math
from typing import Any


# API 5CT casing grade mechanical properties
CASING_GRADES: dict[str, dict[str, float]] = {
    "H-40": {"yield_psi": 40000, "tensile_psi": 60000, "min_yield_psi": 40000, "max_yield_psi": 80000},
    "J-55": {"yield_psi": 55000, "tensile_psi": 75000, "min_yield_psi": 55000, "max_yield_psi": 80000},
    "K-55": {"yield_psi": 55000, "tensile_psi": 95000, "min_yield_psi": 55000, "max_yield_psi": 80000},
    "N-80": {"yield_psi": 80000, "tensile_psi": 100000, "min_yield_psi": 80000, "max_yield_psi": 110000},
    "L-80": {"yield_psi": 80000, "tensile_psi": 95000, "min_yield_psi": 80000, "max_yield_psi": 95000},
    "C-90": {"yield_psi": 90000, "tensile_psi": 105000, "min_yield_psi": 90000, "max_yield_psi": 105000},
    "C-95": {"yield_psi": 95000, "tensile_psi": 105000, "min_yield_psi": 95000, "max_yield_psi": 110000},
    "T-95": {"yield_psi": 95000, "tensile_psi": 105000, "min_yield_psi": 95000, "max_yield_psi": 110000},
    "P-110": {"yield_psi": 110000, "tensile_psi": 125000, "min_yield_psi": 110000, "max_yield_psi": 140000},
    "Q-125": {"yield_psi": 125000, "tensile_psi": 135000, "min_yield_psi": 125000, "max_yield_psi": 150000},
    "V-150": {"yield_psi": 150000, "tensile_psi": 160000, "min_yield_psi": 150000, "max_yield_psi": 180000},
}


class CasingDesigner:
    """Designs casing strings with burst, collapse, tension, and biaxial analysis."""

    def design_casing_string(
        self,
        casing_type: str,
        od_inches: float,
        weight_ppf: float,
        grade: str,
        setting_depth_tvd: float,
        mud_weight: float = 10.0,
        pore_pressure: float = 8.6,
        frac_gradient: float = 14.5,
        gas_gradient: float = 0.1,
        design_factor_burst: float = 1.10,
        design_factor_collapse: float = 1.00,
        design_factor_tension: float = 1.60,
    ) -> dict[str, Any]:
        """Design a casing string with full load analysis.

        Args:
            casing_type: conductor, surface, intermediate, production, liner.
            od_inches: Outer diameter in inches.
            weight_ppf: Casing weight in lb/ft.
            grade: API 5CT grade (e.g., N-80, P-110).
            setting_depth_tvd: Casing shoe TVD in feet.
            mud_weight: Mud weight in ppg.
            pore_pressure: Pore pressure gradient in ppg.
            frac_gradient: Fracture gradient in ppg.
            gas_gradient: Gas gradient in psi/ft (for gas kick burst design).
            design_factor_burst: Safety factor for burst (>=1.10).
            design_factor_collapse: Safety factor for collapse (>=1.00).
            design_factor_tension: Safety factor for tension (>=1.60).

        Returns:
            Dict with ratings, safety factors, design loads, and cement calculations.
        """
        if grade not in CASING_GRADES:
            raise ValueError(f"Unknown casing grade: {grade}. Valid: {list(CASING_GRADES.keys())}")

        props = CASING_GRADES[grade]
        yield_strength = props["yield_psi"]

        # Compute wall thickness from OD and weight (API approximation)
        # weight = 10.68 * (OD - t) * t + 0.0722 * OD^2  (simplified)
        # Approximate: t = weight / (10.68 * pi * OD) is too rough; use empirical
        # More accurate: ID = sqrt(OD^2 - weight/0.7854/0.2836) approximate
        wall_thickness = self._estimate_wall_thickness(od_inches, weight_ppf)
        id_inches = od_inches - 2 * wall_thickness
        dt_ratio = od_inches / wall_thickness  # D/t ratio

        # ---------- Burst Rating ----------
        # Barlow's formula: P_burst = 2 * Yp * t / OD * 0.875 (87.5% wall tolerance)
        burst_rating = 2.0 * yield_strength * wall_thickness / od_inches * 0.875

        # ---------- Collapse Rating ----------
        collapse_rating = self._compute_collapse_rating(yield_strength, dt_ratio)

        # ---------- Tensile Rating ----------
        # Body yield: Yp * cross-sectional area
        cross_section_area = math.pi / 4.0 * (od_inches**2 - id_inches**2)
        tensile_rating = yield_strength * cross_section_area

        # ---------- Design Loads ----------
        # Burst design load: gas kick at surface (worst case)
        # Internal pressure at surface = BHP - gas column
        bhp_psi = 0.052 * pore_pressure * setting_depth_tvd
        gas_column_psi = gas_gradient * setting_depth_tvd
        burst_load_surface = bhp_psi - gas_column_psi
        # External pressure at surface (empty annulus for worst case)
        external_surface = 0.0
        max_burst_load = burst_load_surface - external_surface

        # Collapse design load: lost returns (empty inside, mud outside)
        external_collapse = 0.052 * mud_weight * setting_depth_tvd
        internal_collapse = 0.0  # Full evacuation
        max_collapse_load = external_collapse - internal_collapse

        # Tension design load: casing weight in mud + overpull
        buoyancy_factor = 1.0 - mud_weight / 65.5
        casing_weight_in_mud = weight_ppf * setting_depth_tvd * buoyancy_factor
        overpull = 100000  # 100,000 lbs standard overpull
        max_tension_load = casing_weight_in_mud + overpull

        # ---------- Safety Factors ----------
        actual_burst_sf = burst_rating / max_burst_load if max_burst_load > 0 else 99.9
        actual_collapse_sf = collapse_rating / max_collapse_load if max_collapse_load > 0 else 99.9
        actual_tension_sf = tensile_rating / max_tension_load if max_tension_load > 0 else 99.9

        burst_pass = actual_burst_sf >= design_factor_burst
        collapse_pass = actual_collapse_sf >= design_factor_collapse
        tension_pass = actual_tension_sf >= design_factor_tension

        # ---------- Biaxial Check (von Mises) ----------
        biaxial_result = self._biaxial_check(
            burst_rating, collapse_rating, tensile_rating,
            max_burst_load, max_collapse_load, casing_weight_in_mud,
            yield_strength, cross_section_area,
        )

        # ---------- Cement Volume ----------
        cement_volume = self._compute_cement_volume(
            casing_type, od_inches, setting_depth_tvd
        )

        return {
            "casing_type": casing_type,
            "od_inches": od_inches,
            "id_inches": round(id_inches, 3),
            "wall_thickness_inches": round(wall_thickness, 3),
            "weight_ppf": weight_ppf,
            "grade": grade,
            "yield_strength_psi": yield_strength,
            "dt_ratio": round(dt_ratio, 2),
            "cross_section_area_sqin": round(cross_section_area, 3),
            "burst_rating_psi": round(burst_rating, 0),
            "collapse_rating_psi": round(collapse_rating, 0),
            "tensile_rating_lbs": round(tensile_rating, 0),
            "burst_load_psi": round(max_burst_load, 0),
            "collapse_load_psi": round(max_collapse_load, 0),
            "tension_load_lbs": round(max_tension_load, 0),
            "burst_safety_factor": round(actual_burst_sf, 2),
            "collapse_safety_factor": round(actual_collapse_sf, 2),
            "tension_safety_factor": round(actual_tension_sf, 2),
            "burst_pass": burst_pass,
            "collapse_pass": collapse_pass,
            "tension_pass": tension_pass,
            "biaxial_check": biaxial_result,
            "design_factors": {
                "burst": design_factor_burst,
                "collapse": design_factor_collapse,
                "tension": design_factor_tension,
            },
            "cement_volume_bbl": round(cement_volume, 1),
            "buoyancy_factor": round(buoyancy_factor, 4),
        }

    @staticmethod
    def _estimate_wall_thickness(od: float, weight_ppf: float) -> float:
        """Estimate wall thickness from OD and weight per foot.

        Uses API empirical formula: W = 10.68 * (OD - t) * t
        Solving quadratic: t = (OD - sqrt(OD^2 - W/10.68)) / 2
        """
        discriminant = od**2 - weight_ppf / 10.68
        if discriminant < 0:
            return od * 0.1  # fallback
        return (od - math.sqrt(discriminant)) / 2.0

    @staticmethod
    def _compute_collapse_rating(yield_strength: float, dt_ratio: float) -> float:
        """Compute collapse resistance based on API 5C3 four-region model.

        The four regions are: yield, plastic, transition, and elastic collapse.
        Selection depends on D/t ratio and yield strength.
        """
        yp = yield_strength / 1000.0  # ksi for formula convenience

        # Simplified API 5C3 approach
        # Yield collapse: P_yc = 2 * Yp * ((D/t - 1) / (D/t)^2)
        p_yield = 2.0 * yield_strength * ((dt_ratio - 1) / dt_ratio**2)

        # Elastic collapse (for thick-wall reference): P_ec = 46.95e6 / (D/t * (D/t - 1)^2)
        p_elastic = 46.95e6 / (dt_ratio * (dt_ratio - 1) ** 2) if dt_ratio > 1 else yield_strength

        # Plastic collapse (empirical): uses API coefficients
        # Simplified: use average of yield and elastic for transition
        if dt_ratio < 15:
            return p_yield
        elif dt_ratio > 25:
            return p_elastic
        else:
            # Plastic/transition region - linear interpolation
            fraction = (dt_ratio - 15) / 10.0
            return p_yield * (1 - fraction) + p_elastic * fraction

    @staticmethod
    def _biaxial_check(
        burst_rating: float,
        collapse_rating: float,
        tensile_rating: float,
        burst_load: float,
        collapse_load: float,
        axial_load: float,
        yield_strength: float,
        cross_section_area: float,
    ) -> dict[str, Any]:
        """Perform biaxial (combined loading) check using von Mises ellipse.

        When axial tension is present, collapse resistance is reduced.
        The reduced collapse = original collapse * sqrt(1 - (3/4)*(Sa/Yp)^2) - Sa/2
        where Sa = axial stress / yield stress ratio.
        """
        axial_stress = axial_load / cross_section_area if cross_section_area > 0 else 0
        sa_ratio = axial_stress / yield_strength if yield_strength > 0 else 0

        # Reduced collapse due to tension (API formula)
        if abs(sa_ratio) < 1.0:
            reduction_factor = math.sqrt(1 - 0.75 * sa_ratio**2) - 0.5 * sa_ratio
            reduced_collapse = collapse_rating * max(reduction_factor, 0.1)
        else:
            reduced_collapse = collapse_rating * 0.1

        biaxial_sf = reduced_collapse / collapse_load if collapse_load > 0 else 99.9

        return {
            "axial_stress_psi": round(axial_stress, 0),
            "sa_ratio": round(sa_ratio, 4),
            "reduced_collapse_psi": round(reduced_collapse, 0),
            "biaxial_collapse_sf": round(biaxial_sf, 2),
            "biaxial_pass": biaxial_sf >= 1.0,
        }

    @staticmethod
    def _compute_cement_volume(casing_type: str, od_inches: float, depth_ft: float) -> float:
        """Estimate cement volume in barrels.

        Assumes standard hole sizes per casing type and excess factor.
        Volume = (hole_area - casing_area) * cement_length / 5.6146 bbl/ft^3
        """
        # Typical hole sizes for each casing type
        hole_sizes: dict[str, float] = {
            "conductor": 36.0,
            "surface": 26.0,
            "intermediate": 17.5,
            "production": 12.25,
            "liner": 8.5,
        }
        hole_od = hole_sizes.get(casing_type, 12.25)

        # Cement interval: surface casing = full length, others = typical
        cement_intervals: dict[str, float] = {
            "conductor": 1.0,
            "surface": 1.0,
            "intermediate": 0.7,
            "production": 0.5,
            "liner": 1.0,
        }
        cement_fraction = cement_intervals.get(casing_type, 0.5)
        cement_length = depth_ft * cement_fraction

        # Annular volume (ft^3 per ft of length)
        hole_area = math.pi / 4.0 * (hole_od / 12.0) ** 2
        casing_area = math.pi / 4.0 * (od_inches / 12.0) ** 2
        annular_volume_per_ft = hole_area - casing_area

        # Total volume with 20% excess
        total_ft3 = annular_volume_per_ft * cement_length * 1.20
        total_bbl = total_ft3 / 5.6146

        return total_bbl


def get_recommended_casing(
    casing_type: str,
    setting_depth_tvd: float,
    pore_pressure: float = 8.6,
    frac_gradient: float = 14.5,
) -> dict[str, Any]:
    """Return recommended casing specs for a given well section.

    Provides OD, weight, and grade recommendations based on depth and pressures.
    """
    recommendations: dict[str, dict[str, Any]] = {
        "conductor": {"od": 30.0, "weight": 310.0, "grades": ["H-40", "J-55"], "depth_range": "0-500 ft"},
        "surface": {"od": 20.0, "weight": 133.0, "grades": ["J-55", "K-55", "N-80"], "depth_range": "500-3000 ft"},
        "intermediate": {"od": 13.375, "weight": 72.0, "grades": ["N-80", "P-110"], "depth_range": "3000-12000 ft"},
        "production": {"od": 9.625, "weight": 53.5, "grades": ["N-80", "P-110", "Q-125"], "depth_range": "8000-18000 ft"},
        "liner": {"od": 7.0, "weight": 32.0, "grades": ["N-80", "P-110", "Q-125"], "depth_range": "12000-25000 ft"},
    }

    rec = recommendations.get(casing_type, recommendations["production"])

    # Select grade based on depth and pressure
    if setting_depth_tvd > 15000 or pore_pressure > 14.0:
        selected_grade = rec["grades"][-1]
    elif setting_depth_tvd > 8000 or pore_pressure > 11.0:
        selected_grade = rec["grades"][-1] if len(rec["grades"]) > 1 else rec["grades"][0]
    else:
        selected_grade = rec["grades"][0]

    return {
        "casing_type": casing_type,
        "recommended_od_inches": rec["od"],
        "recommended_weight_ppf": rec["weight"],
        "recommended_grade": selected_grade,
        "typical_depth_range": rec["depth_range"],
        "available_grades": rec["grades"],
    }
