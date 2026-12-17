"""Formation analysis service.

Implements pore pressure prediction (Eaton's method), fracture gradient
estimation, overburden gradient calculation, geomechanical analysis,
and mud weight window plotting data generation.
"""

from __future__ import annotations

import math
from typing import Any


class FormationAnalyzer:
    """Analyzes formation properties for well planning."""

    def analyze_pore_pressure(
        self,
        depth_intervals: list[dict[str, Any]],
        method: str = "eaton_sonic",
        normal_pore_pressure_ppg: float = 8.6,
        eaton_exponent: float = 3.0,
    ) -> list[dict[str, Any]]:
        """Predict pore pressure using Eaton's method.

        Eaton's equation (sonic):
            Pp = OBG - (OBG - Pp_normal) * (dt_normal / dt_observed)^n

        Eaton's equation (resistivity):
            Pp = OBG - (OBG - Pp_normal) * (R_observed / R_normal)^n

        Args:
            depth_intervals: List of dicts with depth_ft, sonic_us_ft or resistivity_ohm_m,
                             and bulk_density_gcc.
            method: 'eaton_sonic' or 'eaton_resistivity'.
            normal_pore_pressure_ppg: Normal hydrostatic gradient (ppg).
            eaton_exponent: Eaton's exponent (typically 3.0 for sonic, 1.2 for resistivity).

        Returns:
            List of dicts with depth, pore pressure, overburden gradient, and analysis.
        """
        results = []
        cumulative_obg_psi = 0.0
        prev_depth = 0.0

        for interval in depth_intervals:
            depth = interval["depth_ft"]
            bulk_density = interval.get("bulk_density_gcc", 2.3)

            # Compute overburden gradient (integration of bulk density)
            delta_depth = depth - prev_depth
            if delta_depth > 0:
                # Convert bulk density (g/cc) to pressure gradient (psi/ft)
                pressure_gradient = bulk_density * 0.4335  # g/cc to psi/ft conversion
                cumulative_obg_psi += pressure_gradient * delta_depth

            obg_ppg = cumulative_obg_psi / (0.052 * depth) if depth > 0 else bulk_density * 8.33

            # Eaton's pore pressure prediction
            if method == "eaton_sonic":
                dt_normal = interval.get("sonic_normal_us_ft", 85.0)
                dt_observed = interval.get("sonic_us_ft", dt_normal)
                if dt_observed > 0:
                    ratio = (dt_normal / dt_observed) ** eaton_exponent
                    pp_ppg = obg_ppg - (obg_ppg - normal_pore_pressure_ppg) * ratio
                else:
                    pp_ppg = normal_pore_pressure_ppg
            elif method == "eaton_resistivity":
                r_normal = interval.get("resistivity_normal_ohm_m", 2.0)
                r_observed = interval.get("resistivity_ohm_m", r_normal)
                eaton_exp = 1.2  # Typical for resistivity
                if r_normal > 0:
                    ratio = (r_observed / r_normal) ** eaton_exp
                    pp_ppg = obg_ppg - (obg_ppg - normal_pore_pressure_ppg) * ratio
                else:
                    pp_ppg = normal_pore_pressure_ppg
            else:
                pp_ppg = normal_pore_pressure_ppg

            # Ensure pore pressure is at least hydrostatic and less than overburden
            pp_ppg = max(pp_ppg, normal_pore_pressure_ppg * 0.8)
            pp_ppg = min(pp_ppg, obg_ppg)

            results.append({
                "depth_ft": depth,
                "pore_pressure_ppg": round(pp_ppg, 2),
                "pore_pressure_psi": round(pp_ppg * 0.052 * depth, 0),
                "overburden_gradient_ppg": round(obg_ppg, 2),
                "overburden_pressure_psi": round(cumulative_obg_psi, 0),
                "bulk_density_gcc": bulk_density,
                "is_abnormal": pp_ppg > normal_pore_pressure_ppg + 0.5,
            })

            prev_depth = depth

        return results

    def estimate_fracture_gradient(
        self,
        pore_pressure_data: list[dict[str, Any]],
        method: str = "eaton",
        poisson_ratio: float | None = None,
        tectonic_stress_ppg: float = 0.0,
    ) -> list[dict[str, Any]]:
        """Estimate fracture gradient using Eaton's method.

        Eaton's fracture gradient:
            Fg = (v / (1 - v)) * (OBG - Pp) + Pp

        Where v = Poisson's ratio (depth-dependent if not specified).

        Args:
            pore_pressure_data: Output from analyze_pore_pressure.
            method: 'eaton' or 'daines' (modified Eaton).
            poisson_ratio: Override Poisson's ratio (None for depth-dependent).
            tectonic_stress_ppg: Additional tectonic stress in ppg equivalent.

        Returns:
            List of dicts with depth, fracture gradient, and related data.
        """
        results = []

        for data in pore_pressure_data:
            depth = data["depth_ft"]
            pp = data["pore_pressure_ppg"]
            obg = data["overburden_gradient_ppg"]

            # Depth-dependent Poisson's ratio if not specified
            if poisson_ratio is not None:
                v = poisson_ratio
            else:
                v = self._depth_dependent_poisson(depth)

            if method == "eaton":
                # Eaton's method: Fg = (v/(1-v)) * (OBG - Pp) + Pp
                if v < 1.0:
                    fg = (v / (1.0 - v)) * (obg - pp) + pp + tectonic_stress_ppg
                else:
                    fg = obg
            elif method == "daines":
                # Daines method: modified Eaton with superimposed tectonic stress
                if v < 1.0:
                    fg = (v / (1.0 - v)) * (obg - pp) + pp + tectonic_stress_ppg
                else:
                    fg = obg
            else:
                fg = pp + (obg - pp) * 0.6  # Simple approximation

            # Fracture gradient should be between pore pressure and overburden
            fg = max(fg, pp + 0.3)
            fg = min(fg, obg)

            results.append({
                "depth_ft": depth,
                "fracture_gradient_ppg": round(fg, 2),
                "fracture_pressure_psi": round(fg * 0.052 * depth, 0),
                "pore_pressure_ppg": pp,
                "overburden_gradient_ppg": obg,
                "poisson_ratio": round(v, 3),
                "mud_weight_window_ppg": round(fg - pp, 2),
            })

        return results

    def generate_mud_weight_window(
        self,
        formation_data: list[dict[str, Any]],
        planned_mud_weight: float | None = None,
    ) -> dict[str, Any]:
        """Generate mud weight window plot data.

        Creates the classic depth vs gradient plot showing pore pressure,
        fracture gradient, overburden, and planned mud weight.

        Args:
            formation_data: Combined pore pressure and fracture gradient data.
            planned_mud_weight: Planned mud weight in ppg (optional).

        Returns:
            Dict with plot data series and analysis summary.
        """
        depths = []
        pp_series = []
        fg_series = []
        obg_series = []
        mw_series = []

        narrowest_window = float("inf")
        narrowest_depth = 0.0
        deepest_abnormal = None

        for data in formation_data:
            depth = data["depth_ft"]
            pp = data.get("pore_pressure_ppg", 8.6)
            fg = data.get("fracture_gradient_ppg", 14.5)
            obg = data.get("overburden_gradient_ppg", 16.0)

            depths.append(depth)
            pp_series.append(pp)
            fg_series.append(fg)
            obg_series.append(obg)

            if planned_mud_weight:
                mw_series.append(planned_mud_weight)

            window = fg - pp
            if window < narrowest_window:
                narrowest_window = window
                narrowest_depth = depth

            if data.get("is_abnormal", False):
                deepest_abnormal = depth

        # Recommended mud weight: midpoint of window at narrowest point
        if formation_data:
            avg_pp = sum(pp_series) / len(pp_series)
            avg_fg = sum(fg_series) / len(fg_series)
            recommended_mw = (avg_pp + avg_fg) / 2.0
        else:
            recommended_mw = 10.0

        return {
            "plot_data": {
                "depths_ft": depths,
                "pore_pressure_ppg": pp_series,
                "fracture_gradient_ppg": fg_series,
                "overburden_gradient_ppg": obg_series,
                "planned_mud_weight_ppg": mw_series if mw_series else None,
            },
            "analysis": {
                "narrowest_window_ppg": round(narrowest_window, 2),
                "narrowest_window_depth_ft": round(narrowest_depth, 0),
                "recommended_mud_weight_ppg": round(recommended_mw, 2),
                "deepest_abnormal_pressure_ft": deepest_abnormal,
                "total_depth_analyzed_ft": depths[-1] if depths else 0,
            },
        }

    def compute_geomechanical_model(
        self,
        depth_ft: float,
        pore_pressure_ppg: float,
        overburden_ppg: float,
        poisson_ratio: float = 0.25,
        biot_coefficient: float = 1.0,
        ucs_psi: float = 5000.0,
        friction_angle_deg: float = 30.0,
        wellbore_azimuth_deg: float = 0.0,
        wellbore_inclination_deg: float = 0.0,
    ) -> dict[str, Any]:
        """Compute in-situ stress state and wellbore stability analysis.

        Calculates vertical stress (sv), maximum horizontal stress (sH),
        minimum horizontal stress (sh), and performs Mohr-Coulomb
        breakout/fracture prediction.

        Args:
            depth_ft: Depth in feet.
            pore_pressure_ppg: Pore pressure gradient.
            overburden_ppg: Overburden gradient.
            poisson_ratio: Formation Poisson's ratio.
            biot_coefficient: Biot's coefficient (0-1, typically ~1).
            ucs_psi: Unconfined compressive strength of rock.
            friction_angle_deg: Internal friction angle.
            wellbore_azimuth_deg: Wellbore azimuth.
            wellbore_inclination_deg: Wellbore inclination.

        Returns:
            Dict with stress magnitudes, stability analysis, and safe mud weight window.
        """
        # Convert to psi
        sv_psi = overburden_ppg * 0.052 * depth_ft
        pp_psi = pore_pressure_ppg * 0.052 * depth_ft

        # Minimum horizontal stress (Eaton model)
        v = poisson_ratio
        sh_psi = (v / (1 - v)) * (sv_psi - biot_coefficient * pp_psi) + biot_coefficient * pp_psi

        # Maximum horizontal stress (assume sH/sh ratio typical for region)
        sh_ratio = 1.2  # Typical strike-slip to normal faulting regime
        sH_psi = sh_psi * sh_ratio

        # Effective stresses
        sv_eff = sv_psi - pp_psi
        sh_eff = sh_psi - pp_psi
        sH_eff = sH_psi - pp_psi

        # Stress regime
        if sv_psi >= sH_psi >= sh_psi:
            regime = "Normal Faulting (sv > sH > sh)"
        elif sH_psi >= sv_psi >= sh_psi:
            regime = "Strike-Slip (sH > sv > sh)"
        else:
            regime = "Reverse Faulting (sH > sh > sv)"

        # Mohr-Coulomb failure analysis for vertical well
        phi = math.radians(friction_angle_deg)
        cohesion = ucs_psi / (2 * math.cos(phi) / (1 - math.sin(phi))) if phi < math.pi / 2 else ucs_psi / 2

        # Breakout pressure (minimum mud weight to prevent breakout)
        # For vertical well: Pw_bo = (3*sH - sh - UCS + Pp) / (1 + tan(phi)^2) ... simplified
        breakout_pressure = (3 * sh_psi - sH_psi - ucs_psi) / 2 + pp_psi
        breakout_ppg = breakout_pressure / (0.052 * depth_ft) if depth_ft > 0 else 0

        # Fracture initiation pressure
        # Pw_frac = 3*sh - sH - Pp + tensile_strength
        tensile_strength = ucs_psi / 10  # Rule of thumb: T0 ~ UCS/10
        frac_init_pressure = 3 * sh_psi - sH_psi - pp_psi + tensile_strength
        frac_init_ppg = frac_init_pressure / (0.052 * depth_ft) if depth_ft > 0 else 0

        # Safe mud weight window
        safe_min = max(breakout_ppg, pore_pressure_ppg)
        safe_max = min(frac_init_ppg, overburden_ppg)

        return {
            "depth_ft": depth_ft,
            "stresses_psi": {
                "vertical_sv": round(sv_psi, 0),
                "max_horizontal_sH": round(sH_psi, 0),
                "min_horizontal_sh": round(sh_psi, 0),
                "pore_pressure_pp": round(pp_psi, 0),
            },
            "effective_stresses_psi": {
                "vertical": round(sv_eff, 0),
                "max_horizontal": round(sH_eff, 0),
                "min_horizontal": round(sh_eff, 0),
            },
            "stress_gradients_ppg": {
                "vertical_sv": round(sv_psi / (0.052 * depth_ft), 2) if depth_ft > 0 else 0,
                "max_horizontal_sH": round(sH_psi / (0.052 * depth_ft), 2) if depth_ft > 0 else 0,
                "min_horizontal_sh": round(sh_psi / (0.052 * depth_ft), 2) if depth_ft > 0 else 0,
            },
            "stress_regime": regime,
            "rock_properties": {
                "ucs_psi": ucs_psi,
                "friction_angle_deg": friction_angle_deg,
                "cohesion_psi": round(cohesion, 0),
                "tensile_strength_psi": round(tensile_strength, 0),
                "poisson_ratio": poisson_ratio,
                "biot_coefficient": biot_coefficient,
            },
            "stability_analysis": {
                "breakout_pressure_psi": round(max(breakout_pressure, 0), 0),
                "breakout_gradient_ppg": round(max(breakout_ppg, 0), 2),
                "frac_initiation_pressure_psi": round(frac_init_pressure, 0),
                "frac_initiation_gradient_ppg": round(frac_init_ppg, 2),
                "safe_mud_weight_min_ppg": round(max(safe_min, 0), 2),
                "safe_mud_weight_max_ppg": round(safe_max, 2),
                "safe_window_ppg": round(max(safe_max - safe_min, 0), 2),
            },
            "wellbore_orientation": {
                "azimuth_deg": wellbore_azimuth_deg,
                "inclination_deg": wellbore_inclination_deg,
                "optimal_azimuth_note": "Drill parallel to sH for best stability in normal faulting regime",
            },
        }

    @staticmethod
    def _depth_dependent_poisson(depth_ft: float) -> float:
        """Estimate Poisson's ratio based on depth.

        Poisson's ratio generally increases with depth/compaction.
        """
        if depth_ft < 2000:
            return 0.20
        elif depth_ft < 5000:
            return 0.22
        elif depth_ft < 8000:
            return 0.25
        elif depth_ft < 12000:
            return 0.28
        elif depth_ft < 18000:
            return 0.30
        else:
            return 0.32

    @staticmethod
    def generate_default_formation_data(
        total_depth_ft: float,
        interval_ft: float = 500.0,
        has_overpressure: bool = False,
        overpressure_start_ft: float = 10000.0,
    ) -> list[dict[str, Any]]:
        """Generate default formation property data for demonstration.

        Creates realistic synthetic depth-dependent formation properties.
        """
        data = []
        depth = interval_ft

        while depth <= total_depth_ft:
            # Normal compaction trend for bulk density
            # Increases from ~2.0 g/cc at surface to ~2.6 g/cc at depth
            bulk_density = 2.0 + 0.6 * (1 - math.exp(-depth / 15000))

            # Normal sonic transit time trend (decreases with depth/compaction)
            # ~200 us/ft at surface to ~60 us/ft at depth
            sonic_normal = 200 * math.exp(-depth / 10000) + 60

            # Observed sonic (may diverge from normal in overpressured zones)
            if has_overpressure and depth >= overpressure_start_ft:
                # Overpressure: sonic increases (formation undercompacted)
                overpressure_severity = min((depth - overpressure_start_ft) / 5000, 0.4)
                sonic_observed = sonic_normal * (1 + overpressure_severity)
            else:
                sonic_observed = sonic_normal

            data.append({
                "depth_ft": depth,
                "bulk_density_gcc": round(bulk_density, 3),
                "sonic_us_ft": round(sonic_observed, 1),
                "sonic_normal_us_ft": round(sonic_normal, 1),
            })
            depth += interval_ft

        return data
