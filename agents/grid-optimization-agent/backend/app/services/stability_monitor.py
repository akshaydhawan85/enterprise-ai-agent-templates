"""Grid stability monitoring service.

Monitors frequency, voltage, reserve margins, and runs contingency analysis.
Issues alerts based on severity thresholds: Normal, Watch, Warning, Emergency, Restorative.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class AlertLevel(str, Enum):
    NORMAL = "normal"
    WATCH = "watch"
    WARNING = "warning"
    EMERGENCY = "emergency"
    RESTORATIVE = "restorative"


@dataclass
class FrequencyStatus:
    """System frequency monitoring result."""
    frequency_hz: float
    deviation_hz: float
    alert_level: AlertLevel
    requires_agc: bool
    requires_ufls: bool
    requires_ofgt: bool
    message: str


@dataclass
class VoltageStatus:
    """Voltage monitoring result for a bus/zone."""
    zone_name: str
    voltage_pu: float  # Per-unit (1.0 = nominal)
    voltage_pct_deviation: float
    alert_level: AlertLevel
    reactive_power_mvar: float
    message: str


@dataclass
class ReserveStatus:
    """Operating reserve adequacy check."""
    spinning_reserve_mw: float
    non_spinning_reserve_mw: float
    total_reserve_mw: float
    reserve_requirement_mw: float
    reserve_margin_pct: float
    planning_reserve_margin_pct: float
    alert_level: AlertLevel
    largest_contingency_mw: float
    message: str


@dataclass
class ContingencyResult:
    """Result of N-1 or N-1-1 contingency analysis."""
    contingency_type: str  # "N-1" or "N-1-1"
    element_lost: str
    second_element_lost: Optional[str]
    post_contingency_load_mw: float
    post_contingency_gen_mw: float
    reserve_adequate: bool
    overloaded_lines: list[str]
    voltage_violations: list[str]
    frequency_nadir_hz: float
    alert_level: AlertLevel
    message: str


@dataclass
class StabilityAssessment:
    """Complete stability assessment combining all checks."""
    timestamp: datetime
    overall_level: AlertLevel
    frequency: FrequencyStatus
    voltages: list[VoltageStatus]
    reserves: ReserveStatus
    contingencies: list[ContingencyResult]
    alerts: list[str]
    recommendations: list[str]


class StabilityMonitor:
    """Service for real-time grid stability monitoring."""

    def __init__(
        self,
        nominal_frequency_hz: float = 60.0,
        frequency_normal_band_hz: float = 0.05,
        ufls_threshold_hz: float = 59.5,
        ofgt_threshold_hz: float = 60.5,
        voltage_tolerance_pct: float = 5.0,
        planning_reserve_margin_pct: float = 15.0,
        spinning_reserve_pct: float = 10.0,
    ):
        self.nominal_freq = nominal_frequency_hz
        self.freq_band = frequency_normal_band_hz
        self.ufls_threshold = ufls_threshold_hz
        self.ofgt_threshold = ofgt_threshold_hz
        self.voltage_tolerance = voltage_tolerance_pct
        self.planning_reserve_pct = planning_reserve_margin_pct
        self.spinning_reserve_pct = spinning_reserve_pct

    # ------------------------------------------------------------------
    # Frequency monitoring
    # ------------------------------------------------------------------

    def check_frequency(self, frequency_hz: float) -> FrequencyStatus:
        """Evaluate system frequency and determine alert level.

        Normal: 59.95 - 60.05 Hz
        Watch: 59.90 - 59.95 or 60.05 - 60.10
        Warning: 59.75 - 59.90 or 60.10 - 60.25
        Emergency: below 59.75 or above 60.25
        UFLS triggered at 59.5 Hz
        OFGT triggered at 60.5 Hz
        """
        deviation = frequency_hz - self.nominal_freq
        abs_dev = abs(deviation)

        requires_ufls = frequency_hz <= self.ufls_threshold
        requires_ofgt = frequency_hz >= self.ofgt_threshold
        requires_agc = abs_dev > self.freq_band * 0.5

        if requires_ufls:
            level = AlertLevel.EMERGENCY
            msg = f"CRITICAL: Under-frequency load shedding activated at {frequency_hz:.3f} Hz"
        elif requires_ofgt:
            level = AlertLevel.EMERGENCY
            msg = f"CRITICAL: Over-frequency generation tripping at {frequency_hz:.3f} Hz"
        elif abs_dev <= self.freq_band:
            level = AlertLevel.NORMAL
            msg = f"Frequency normal at {frequency_hz:.3f} Hz (deviation: {deviation:+.3f} Hz)"
        elif abs_dev <= self.freq_band * 2:
            level = AlertLevel.WATCH
            msg = f"Frequency deviation detected: {frequency_hz:.3f} Hz ({deviation:+.3f} Hz). AGC responding."
        elif abs_dev <= self.freq_band * 5:
            level = AlertLevel.WARNING
            msg = f"Significant frequency deviation: {frequency_hz:.3f} Hz ({deviation:+.3f} Hz). Manual intervention may be needed."
        else:
            level = AlertLevel.EMERGENCY
            msg = f"EMERGENCY: Severe frequency deviation at {frequency_hz:.3f} Hz ({deviation:+.3f} Hz)"

        return FrequencyStatus(
            frequency_hz=frequency_hz,
            deviation_hz=round(deviation, 4),
            alert_level=level,
            requires_agc=requires_agc,
            requires_ufls=requires_ufls,
            requires_ofgt=requires_ofgt,
            message=msg,
        )

    # ------------------------------------------------------------------
    # Voltage monitoring
    # ------------------------------------------------------------------

    def check_voltage(
        self,
        zone_name: str,
        voltage_pu: float,
        reactive_power_mvar: float = 0.0,
    ) -> VoltageStatus:
        """Evaluate voltage at a bus/zone.

        Normal: 0.95 - 1.05 pu
        Watch: 0.93 - 0.95 or 1.05 - 1.07 pu
        Warning: 0.90 - 0.93 or 1.07 - 1.10 pu
        Emergency: below 0.90 or above 1.10 pu
        """
        deviation_pct = (voltage_pu - 1.0) * 100.0
        abs_dev = abs(deviation_pct)
        tol = self.voltage_tolerance

        if abs_dev <= tol:
            level = AlertLevel.NORMAL
            msg = f"{zone_name}: Voltage normal at {voltage_pu:.4f} pu ({deviation_pct:+.2f}%)"
        elif abs_dev <= tol + 2:
            level = AlertLevel.WATCH
            msg = f"{zone_name}: Voltage approaching limit at {voltage_pu:.4f} pu ({deviation_pct:+.2f}%)"
        elif abs_dev <= tol + 5:
            level = AlertLevel.WARNING
            msg = f"{zone_name}: Voltage WARNING at {voltage_pu:.4f} pu ({deviation_pct:+.2f}%). Check reactive power."
        else:
            level = AlertLevel.EMERGENCY
            direction = "collapse" if voltage_pu < 1.0 else "swell"
            msg = f"{zone_name}: EMERGENCY voltage {direction} at {voltage_pu:.4f} pu ({deviation_pct:+.2f}%)"

        return VoltageStatus(
            zone_name=zone_name,
            voltage_pu=voltage_pu,
            voltage_pct_deviation=round(deviation_pct, 2),
            alert_level=level,
            reactive_power_mvar=reactive_power_mvar,
            message=msg,
        )

    # ------------------------------------------------------------------
    # Reserve monitoring
    # ------------------------------------------------------------------

    def check_reserves(
        self,
        total_load_mw: float,
        total_available_capacity_mw: float,
        spinning_reserve_mw: float,
        non_spinning_reserve_mw: float,
        largest_contingency_mw: float,
    ) -> ReserveStatus:
        """Evaluate operating and planning reserve adequacy.

        Operating: spinning >= 10% of load or largest single contingency
        Planning: (capacity - peak) / peak >= 15%
        """
        total_reserve = spinning_reserve_mw + non_spinning_reserve_mw
        reserve_req = max(
            total_load_mw * (self.spinning_reserve_pct / 100.0),
            largest_contingency_mw,
        )
        reserve_margin = (
            (total_available_capacity_mw - total_load_mw) / total_load_mw * 100.0
            if total_load_mw > 0 else 0.0
        )
        planning_margin = reserve_margin

        if spinning_reserve_mw >= reserve_req and planning_margin >= self.planning_reserve_pct:
            level = AlertLevel.NORMAL
            msg = f"Reserves adequate: {spinning_reserve_mw:.0f} MW spinning, {reserve_margin:.1f}% margin"
        elif spinning_reserve_mw >= reserve_req * 0.75:
            level = AlertLevel.WATCH
            msg = f"Reserves tightening: {spinning_reserve_mw:.0f} MW spinning ({spinning_reserve_mw/reserve_req*100:.0f}% of requirement)"
        elif spinning_reserve_mw >= reserve_req * 0.5:
            level = AlertLevel.WARNING
            msg = f"Reserve WARNING: {spinning_reserve_mw:.0f} MW spinning, need {reserve_req:.0f} MW"
        else:
            level = AlertLevel.EMERGENCY
            msg = f"EMERGENCY: Reserve deficit. {spinning_reserve_mw:.0f} MW spinning vs {reserve_req:.0f} MW required"

        return ReserveStatus(
            spinning_reserve_mw=spinning_reserve_mw,
            non_spinning_reserve_mw=non_spinning_reserve_mw,
            total_reserve_mw=total_reserve,
            reserve_requirement_mw=round(reserve_req, 2),
            reserve_margin_pct=round(reserve_margin, 2),
            planning_reserve_margin_pct=round(planning_margin, 2),
            alert_level=level,
            largest_contingency_mw=largest_contingency_mw,
            message=msg,
        )

    # ------------------------------------------------------------------
    # Contingency analysis
    # ------------------------------------------------------------------

    def analyze_contingency_n1(
        self,
        element_name: str,
        element_capacity_mw: float,
        total_load_mw: float,
        total_gen_mw: float,
        spinning_reserve_mw: float,
        affected_lines: list[dict] | None = None,
    ) -> ContingencyResult:
        """Analyze N-1 contingency (loss of single element).

        Checks if remaining generation + reserves can cover the loss,
        and identifies any overloaded transmission lines.
        """
        post_gen = total_gen_mw - element_capacity_mw
        gen_adequate = post_gen + spinning_reserve_mw >= total_load_mw

        overloaded = []
        if affected_lines:
            for line in affected_lines:
                new_flow = line.get("flow_mw", 0) * 1.3  # Assume 30% redistribution
                if new_flow > line.get("capacity_mw", float("inf")):
                    overloaded.append(line.get("name", "unknown"))

        # Estimate frequency nadir
        generation_loss_pct = element_capacity_mw / total_gen_mw if total_gen_mw > 0 else 0
        freq_drop = generation_loss_pct * 2.0  # Simplified: 2 Hz per 100% loss
        freq_nadir = self.nominal_freq - freq_drop

        if gen_adequate and not overloaded:
            level = AlertLevel.NORMAL
            msg = f"N-1 ({element_name}): System secure. Post-contingency gen: {post_gen:.0f} MW"
        elif gen_adequate and overloaded:
            level = AlertLevel.WARNING
            msg = f"N-1 ({element_name}): Generation adequate but {len(overloaded)} line(s) overloaded"
        else:
            level = AlertLevel.EMERGENCY
            deficit = total_load_mw - post_gen - spinning_reserve_mw
            msg = f"N-1 ({element_name}): INSECURE. {deficit:.0f} MW generation deficit"

        return ContingencyResult(
            contingency_type="N-1",
            element_lost=element_name,
            second_element_lost=None,
            post_contingency_load_mw=total_load_mw,
            post_contingency_gen_mw=round(post_gen, 2),
            reserve_adequate=gen_adequate,
            overloaded_lines=overloaded,
            voltage_violations=[],
            frequency_nadir_hz=round(freq_nadir, 3),
            alert_level=level,
            message=msg,
        )

    def analyze_contingency_n1_1(
        self,
        first_element: str,
        first_capacity_mw: float,
        second_element: str,
        second_capacity_mw: float,
        total_load_mw: float,
        total_gen_mw: float,
        spinning_reserve_mw: float,
    ) -> ContingencyResult:
        """Analyze N-1-1 contingency (two sequential element outages)."""
        post_gen = total_gen_mw - first_capacity_mw - second_capacity_mw
        gen_adequate = post_gen + spinning_reserve_mw >= total_load_mw

        total_loss = first_capacity_mw + second_capacity_mw
        generation_loss_pct = total_loss / total_gen_mw if total_gen_mw > 0 else 0
        freq_drop = generation_loss_pct * 2.5
        freq_nadir = self.nominal_freq - freq_drop

        if gen_adequate:
            level = AlertLevel.WARNING
            msg = (
                f"N-1-1 ({first_element} + {second_element}): System stressed but secure. "
                f"Post-contingency gen: {post_gen:.0f} MW"
            )
        else:
            level = AlertLevel.EMERGENCY
            deficit = total_load_mw - post_gen - spinning_reserve_mw
            msg = (
                f"N-1-1 ({first_element} + {second_element}): INSECURE. "
                f"{deficit:.0f} MW deficit. Load shedding required."
            )

        return ContingencyResult(
            contingency_type="N-1-1",
            element_lost=first_element,
            second_element_lost=second_element,
            post_contingency_load_mw=total_load_mw,
            post_contingency_gen_mw=round(post_gen, 2),
            reserve_adequate=gen_adequate,
            overloaded_lines=[],
            voltage_violations=[],
            frequency_nadir_hz=round(freq_nadir, 3),
            alert_level=level,
            message=msg,
        )

    # ------------------------------------------------------------------
    # Complete assessment
    # ------------------------------------------------------------------

    def assess_stability(
        self,
        frequency_hz: float,
        voltages: list[dict],
        total_load_mw: float,
        total_available_capacity_mw: float,
        spinning_reserve_mw: float,
        non_spinning_reserve_mw: float,
        largest_contingency_mw: float,
        contingency_elements: list[dict] | None = None,
    ) -> StabilityAssessment:
        """Run complete stability assessment.

        Args:
            frequency_hz: Current system frequency
            voltages: List of {zone_name, voltage_pu, reactive_power_mvar}
            total_load_mw: Current total load
            total_available_capacity_mw: Total available generation capacity
            spinning_reserve_mw: Available spinning reserve
            non_spinning_reserve_mw: Available non-spinning reserve
            largest_contingency_mw: Capacity of largest single contingency
            contingency_elements: List of {name, capacity_mw} for N-1 analysis
        """
        now = datetime.utcnow()

        # Frequency check
        freq_status = self.check_frequency(frequency_hz)

        # Voltage checks
        voltage_statuses = []
        for v in voltages:
            vs = self.check_voltage(
                v["zone_name"], v["voltage_pu"], v.get("reactive_power_mvar", 0)
            )
            voltage_statuses.append(vs)

        # Reserve check
        reserve_status = self.check_reserves(
            total_load_mw, total_available_capacity_mw,
            spinning_reserve_mw, non_spinning_reserve_mw,
            largest_contingency_mw,
        )

        # Contingency analysis
        contingencies = []
        if contingency_elements:
            for elem in contingency_elements:
                c = self.analyze_contingency_n1(
                    elem["name"], elem["capacity_mw"],
                    total_load_mw, total_available_capacity_mw,
                    spinning_reserve_mw,
                )
                contingencies.append(c)

        # Determine overall level (worst of all)
        all_levels = [freq_status.alert_level, reserve_status.alert_level]
        all_levels.extend(vs.alert_level for vs in voltage_statuses)
        all_levels.extend(c.alert_level for c in contingencies)

        level_order = {
            AlertLevel.NORMAL: 0,
            AlertLevel.WATCH: 1,
            AlertLevel.WARNING: 2,
            AlertLevel.EMERGENCY: 3,
            AlertLevel.RESTORATIVE: 4,
        }
        overall = max(all_levels, key=lambda l: level_order[l])

        # Collect alerts and recommendations
        alerts = []
        recommendations = []

        if freq_status.alert_level != AlertLevel.NORMAL:
            alerts.append(freq_status.message)
            if freq_status.requires_agc:
                recommendations.append("Increase AGC response. Deploy frequency regulation reserves.")
            if freq_status.requires_ufls:
                recommendations.append("UFLS activated. Begin emergency load shedding protocols.")

        for vs in voltage_statuses:
            if vs.alert_level != AlertLevel.NORMAL:
                alerts.append(vs.message)
                if vs.voltage_pu < 0.95:
                    recommendations.append(f"Increase reactive power support in {vs.zone_name}")
                elif vs.voltage_pu > 1.05:
                    recommendations.append(f"Reduce reactive power or switch capacitor banks off in {vs.zone_name}")

        if reserve_status.alert_level != AlertLevel.NORMAL:
            alerts.append(reserve_status.message)
            if reserve_status.alert_level in (AlertLevel.WARNING, AlertLevel.EMERGENCY):
                recommendations.append("Start additional generation units or activate demand response")

        for c in contingencies:
            if c.alert_level != AlertLevel.NORMAL:
                alerts.append(c.message)

        return StabilityAssessment(
            timestamp=now,
            overall_level=overall,
            frequency=freq_status,
            voltages=voltage_statuses,
            reserves=reserve_status,
            contingencies=contingencies,
            alerts=alerts,
            recommendations=recommendations,
        )
