"""Directional well trajectory planning service.

Implements minimum curvature method for survey point computation,
torque & drag analysis using side-force model, and anti-collision checks.
"""

from __future__ import annotations

import math
from typing import Any


class TrajectoryPlanner:
    """Designs directional well paths and performs trajectory analysis."""

    # ---------------------------------------------------------------------------
    # Survey computation using minimum curvature method
    # ---------------------------------------------------------------------------

    def compute_survey_points(
        self,
        total_depth_md: float,
        total_depth_tvd: float,
        kickoff_depth: float,
        build_rate: float,
        target_inclination: float,
        target_azimuth: float,
        drop_rate: float = 0.0,
        turn_rate: float = 0.0,
        well_type: str = "vertical",
        step_size: float = 100.0,
    ) -> list[dict[str, Any]]:
        """Compute survey stations using minimum curvature method.

        For each survey interval the position deltas are:
            RF = 2/DL * tan(DL/2)   (ratio factor; RF=1 when DL=0)
            dN = dMD/2 * (sin(I1)*cos(A1) + sin(I2)*cos(A2)) * RF
            dE = dMD/2 * (sin(I1)*sin(A1) + sin(I2)*sin(A2)) * RF
            dTVD = dMD/2 * (cos(I1) + cos(I2)) * RF

        Args:
            total_depth_md: Total measured depth (ft).
            total_depth_tvd: Total true vertical depth (ft).
            kickoff_depth: Measured depth where deviation starts (ft).
            build_rate: Build rate in degrees per 100 ft.
            target_inclination: Target inclination angle (degrees).
            target_azimuth: Target azimuth angle (degrees).
            drop_rate: Drop rate for S-curve wells (deg/100ft).
            turn_rate: Turn rate for 3D wells (deg/100ft).
            well_type: One of vertical, deviated_s, deviated_j, horizontal, extended_reach.
            step_size: Survey station interval (ft).

        Returns:
            List of survey point dicts with md, inclination, azimuth, tvd, northing, easting, vs, dls.
        """
        points: list[dict[str, Any]] = []

        if well_type == "vertical":
            return self._generate_vertical(total_depth_md, step_size)

        md = 0.0
        inc = 0.0
        azi = target_azimuth
        tvd = 0.0
        northing = 0.0
        easting = 0.0

        # Add surface point
        points.append(self._make_point(md, inc, azi, tvd, northing, easting, 0.0))

        # Phase 1: Vertical section (surface to KOP)
        while md + step_size <= kickoff_depth and md < total_depth_md:
            md += step_size
            tvd += step_size
            points.append(self._make_point(md, 0.0, azi, tvd, northing, easting, 0.0))

        # Phase 2: Build section
        build_end_inc = target_inclination
        if well_type == "horizontal":
            build_end_inc = 90.0
        elif well_type == "extended_reach":
            build_end_inc = min(target_inclination, 88.0)

        prev_inc = 0.0
        prev_azi = azi

        while inc < build_end_inc and md < total_depth_md:
            delta_md = min(step_size, total_depth_md - md)
            inc_increment = build_rate * delta_md / 100.0
            new_inc = min(inc + inc_increment, build_end_inc)

            azi_increment = turn_rate * delta_md / 100.0
            new_azi = azi + azi_increment

            dn, de, dtvd, dls = self._minimum_curvature(
                delta_md, inc, new_inc, azi, new_azi
            )
            md += delta_md
            tvd += dtvd
            northing += dn
            easting += de
            inc = new_inc
            azi = new_azi

            points.append(self._make_point(md, inc, azi, tvd, northing, easting, dls))

        # Phase 3: Tangent / Hold section
        if well_type in ("deviated_j", "horizontal", "extended_reach"):
            hold_inc = inc
            while md + step_size <= total_depth_md:
                delta_md = min(step_size, total_depth_md - md)
                azi_increment = turn_rate * delta_md / 100.0
                new_azi = azi + azi_increment

                dn, de, dtvd, dls = self._minimum_curvature(
                    delta_md, hold_inc, hold_inc, azi, new_azi
                )
                md += delta_md
                tvd += dtvd
                northing += dn
                easting += de
                azi = new_azi

                points.append(self._make_point(md, hold_inc, azi, tvd, northing, easting, dls))

        # Phase 3 (S-curve): Drop section
        elif well_type == "deviated_s" and drop_rate > 0:
            while inc > 0 and md < total_depth_md:
                delta_md = min(step_size, total_depth_md - md)
                inc_decrement = drop_rate * delta_md / 100.0
                new_inc = max(inc - inc_decrement, 0.0)

                dn, de, dtvd, dls = self._minimum_curvature(
                    delta_md, inc, new_inc, azi, azi
                )
                md += delta_md
                tvd += dtvd
                northing += dn
                easting += de
                inc = new_inc

                points.append(self._make_point(md, inc, azi, tvd, northing, easting, dls))

            # Vertical section to TD after drop
            while md + step_size <= total_depth_md:
                delta_md = min(step_size, total_depth_md - md)
                md += delta_md
                tvd += delta_md
                points.append(self._make_point(md, 0.0, azi, tvd, northing, easting, 0.0))

        # Ensure final point is at TD
        if points and points[-1]["md_ft"] < total_depth_md:
            remaining = total_depth_md - points[-1]["md_ft"]
            last_inc = points[-1]["inclination_deg"]
            last_azi = points[-1]["azimuth_deg"]
            dn, de, dtvd, dls = self._minimum_curvature(remaining, last_inc, last_inc, last_azi, last_azi)
            md = total_depth_md
            tvd += dtvd
            northing += dn
            easting += de
            points.append(self._make_point(md, last_inc, last_azi, tvd, northing, easting, dls))

        return points

    def _generate_vertical(self, total_depth: float, step_size: float) -> list[dict[str, Any]]:
        """Generate survey points for a vertical well."""
        points = []
        md = 0.0
        while md <= total_depth:
            points.append(self._make_point(md, 0.0, 0.0, md, 0.0, 0.0, 0.0))
            if md == total_depth:
                break
            md = min(md + step_size, total_depth)
        return points

    def _minimum_curvature(
        self,
        delta_md: float,
        inc1_deg: float,
        inc2_deg: float,
        azi1_deg: float,
        azi2_deg: float,
    ) -> tuple[float, float, float, float]:
        """Apply minimum curvature method for one survey interval.

        Returns:
            (delta_northing, delta_easting, delta_tvd, dogleg_severity_per_100ft)
        """
        i1 = math.radians(inc1_deg)
        i2 = math.radians(inc2_deg)
        a1 = math.radians(azi1_deg)
        a2 = math.radians(azi2_deg)

        # Dogleg angle
        cos_dl = math.cos(i2 - i1) - math.sin(i1) * math.sin(i2) * (1 - math.cos(a2 - a1))
        cos_dl = max(-1.0, min(1.0, cos_dl))
        dl = math.acos(cos_dl)

        # Ratio factor
        if abs(dl) < 1e-7:
            rf = 1.0
        else:
            rf = 2.0 / dl * math.tan(dl / 2.0)

        # Position deltas
        dn = (delta_md / 2.0) * (math.sin(i1) * math.cos(a1) + math.sin(i2) * math.cos(a2)) * rf
        de = (delta_md / 2.0) * (math.sin(i1) * math.sin(a1) + math.sin(i2) * math.sin(a2)) * rf
        dtvd = (delta_md / 2.0) * (math.cos(i1) + math.cos(i2)) * rf

        # DLS in degrees per 100 ft
        dls = math.degrees(dl) / delta_md * 100.0 if delta_md > 0 else 0.0

        return dn, de, dtvd, dls

    @staticmethod
    def _make_point(
        md: float,
        inc: float,
        azi: float,
        tvd: float,
        northing: float,
        easting: float,
        dls: float,
    ) -> dict[str, Any]:
        """Build a survey point dictionary."""
        vs = math.sqrt(northing**2 + easting**2)
        return {
            "md_ft": round(md, 2),
            "inclination_deg": round(inc, 4),
            "azimuth_deg": round(azi % 360, 4),
            "tvd_ft": round(tvd, 2),
            "northing_ft": round(northing, 2),
            "easting_ft": round(easting, 2),
            "vertical_section_ft": round(vs, 2),
            "dogleg_severity": round(dls, 4),
        }

    # ---------------------------------------------------------------------------
    # Torque & Drag analysis (side-force model)
    # ---------------------------------------------------------------------------

    def compute_torque_drag(
        self,
        survey_points: list[dict[str, Any]],
        casing_od: float = 9.625,
        drill_pipe_weight: float = 19.5,
        mud_weight: float = 10.0,
        friction_cased: float = 0.25,
        friction_open: float = 0.35,
        cased_depth: float = 0.0,
    ) -> dict[str, Any]:
        """Compute torque and drag along the wellbore using side-force model.

        Calculates hookload for tripping in, tripping out, and rotating conditions.
        Also computes surface torque for rotating.

        Args:
            survey_points: List of survey dicts from compute_survey_points.
            casing_od: Casing OD in inches (for torque calculation).
            drill_pipe_weight: Drill pipe weight in lb/ft.
            mud_weight: Mud weight in ppg.
            friction_cased: Friction factor in cased hole (0.2-0.35).
            friction_open: Friction factor in open hole (0.25-0.45).
            cased_depth: Depth to which casing is set.

        Returns:
            Dict with hookload_trip_in, hookload_trip_out, surface_torque, and per-station details.
        """
        if len(survey_points) < 2:
            return {
                "hookload_trip_in_lbs": 0.0,
                "hookload_trip_out_lbs": 0.0,
                "hookload_rotating_lbs": 0.0,
                "surface_torque_ft_lbs": 0.0,
                "stations": [],
            }

        # Buoyancy factor: BF = 1 - MW/65.5 (steel density)
        buoyancy_factor = 1.0 - mud_weight / 65.5

        stations = []
        cumulative_trip_out = 0.0
        cumulative_trip_in = 0.0
        cumulative_torque = 0.0

        for i in range(len(survey_points) - 1, 0, -1):
            pt_upper = survey_points[i - 1]
            pt_lower = survey_points[i]
            delta_md = pt_lower["md_ft"] - pt_upper["md_ft"]
            if delta_md <= 0:
                continue

            avg_inc = math.radians((pt_upper["inclination_deg"] + pt_lower["inclination_deg"]) / 2.0)
            delta_inc = math.radians(pt_lower["inclination_deg"] - pt_upper["inclination_deg"])
            delta_azi = math.radians(pt_lower["azimuth_deg"] - pt_upper["azimuth_deg"])

            # Weight of pipe segment in mud
            segment_weight = drill_pipe_weight * delta_md * buoyancy_factor

            # Axial component of weight
            weight_axial = segment_weight * math.cos(avg_inc)

            # Normal force (side force)
            weight_lateral = segment_weight * math.sin(avg_inc)
            normal_force = math.sqrt(
                (cumulative_trip_out * delta_inc + weight_lateral) ** 2
                + (cumulative_trip_out * math.sin(avg_inc) * delta_azi) ** 2
            )

            # Select friction factor
            mid_depth = (pt_upper["md_ft"] + pt_lower["md_ft"]) / 2.0
            ff = friction_cased if mid_depth <= cased_depth else friction_open

            # Drag force
            drag = ff * abs(normal_force)

            # Trip out (pulling): add drag
            cumulative_trip_out += weight_axial + drag
            # Trip in (lowering): subtract drag
            cumulative_trip_in += weight_axial - drag
            # Torque
            cumulative_torque += ff * abs(normal_force) * (casing_od / 2.0 / 12.0)

            stations.append({
                "md_ft": round(pt_upper["md_ft"], 2),
                "hookload_trip_out_lbs": round(cumulative_trip_out, 0),
                "hookload_trip_in_lbs": round(cumulative_trip_in, 0),
                "torque_ft_lbs": round(cumulative_torque, 0),
                "normal_force_lbs": round(normal_force, 0),
            })

        stations.reverse()

        return {
            "hookload_trip_out_lbs": round(cumulative_trip_out, 0),
            "hookload_trip_in_lbs": round(max(cumulative_trip_in, 0), 0),
            "hookload_rotating_lbs": round((cumulative_trip_out + max(cumulative_trip_in, 0)) / 2.0, 0),
            "surface_torque_ft_lbs": round(cumulative_torque, 0),
            "buoyancy_factor": round(buoyancy_factor, 4),
            "stations": stations,
        }

    # ---------------------------------------------------------------------------
    # Anti-collision
    # ---------------------------------------------------------------------------

    def check_anti_collision(
        self,
        survey_points: list[dict[str, Any]],
        offset_wells: list[list[dict[str, Any]]],
        min_separation_ft: float = 100.0,
    ) -> dict[str, Any]:
        """Check minimum distance between planned well and offset wells.

        Uses 3D Euclidean distance between survey stations.

        Args:
            survey_points: Planned well survey points.
            offset_wells: List of offset well survey point lists.
            min_separation_ft: Minimum acceptable separation in feet.

        Returns:
            Dict with pass/fail status, closest approach data per offset well.
        """
        if not offset_wells:
            return {
                "status": "pass",
                "message": "No offset wells to check against",
                "closest_approaches": [],
                "min_separation_ft": min_separation_ft,
            }

        closest_approaches = []
        overall_pass = True

        for well_idx, offset in enumerate(offset_wells):
            min_dist = float("inf")
            min_planned_md = 0.0
            min_offset_md = 0.0

            for planned_pt in survey_points:
                p_n = planned_pt["northing_ft"]
                p_e = planned_pt["easting_ft"]
                p_tvd = planned_pt["tvd_ft"]

                for offset_pt in offset:
                    o_n = offset_pt.get("northing_ft", 0.0)
                    o_e = offset_pt.get("easting_ft", 0.0)
                    o_tvd = offset_pt.get("tvd_ft", 0.0)

                    dist = math.sqrt((p_n - o_n) ** 2 + (p_e - o_e) ** 2 + (p_tvd - o_tvd) ** 2)
                    if dist < min_dist:
                        min_dist = dist
                        min_planned_md = planned_pt["md_ft"]
                        min_offset_md = offset_pt.get("md_ft", 0.0)

            is_pass = min_dist >= min_separation_ft
            if not is_pass:
                overall_pass = False

            closest_approaches.append({
                "offset_well_index": well_idx,
                "closest_distance_ft": round(min_dist, 2),
                "planned_md_ft": round(min_planned_md, 2),
                "offset_md_ft": round(min_offset_md, 2),
                "status": "pass" if is_pass else "fail",
            })

        return {
            "status": "pass" if overall_pass else "fail",
            "message": "All offset wells clear" if overall_pass else "Separation violation detected",
            "closest_approaches": closest_approaches,
            "min_separation_ft": min_separation_ft,
        }
