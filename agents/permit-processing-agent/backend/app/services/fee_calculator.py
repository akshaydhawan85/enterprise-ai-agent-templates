"""Permit fee calculation based on ICC valuation table, permit type, and project details."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..models import BuildingSubtype, PermitType


# ── ICC Valuation-Based Fee Schedule ──────────────────────────────────
# (lower_bound, upper_bound, base_fee, rate_per_1000_over_lower)
FEE_SCHEDULE: list[tuple[float, float, float, float]] = [
    (0.01, 500.00, 23.50, 0.0),
    (500.01, 2000.00, 23.50, 3.05),
    (2000.01, 25000.00, 69.25, 14.00),
    (25000.01, 50000.00, 391.25, 10.10),
    (50000.01, 100000.00, 643.75, 7.00),
    (100000.01, 500000.00, 993.75, 5.60),
    (500000.01, 1000000.00, 3233.75, 4.75),
    (1000000.01, float("inf"), 5608.75, 3.65),
]

# ── Flat Fees by Permit Type ──────────────────────────────────────────

FLAT_FEES: dict[PermitType, float] = {
    PermitType.ELECTRICAL: 125.00,
    PermitType.PLUMBING: 125.00,
    PermitType.MECHANICAL: 125.00,
    PermitType.GRADING: 200.00,
    PermitType.SIGN: 150.00,
    PermitType.FENCE: 75.00,
    PermitType.POOL: 250.00,
}

# ── Electrical sub-fees by service size ───────────────────────────────

ELECTRICAL_SERVICE_FEES: dict[str, float] = {
    "100A": 75.00,
    "200A": 100.00,
    "400A": 150.00,
    "600A": 200.00,
}

# ── Grading fee tiers by cubic yards ──────────────────────────────────

GRADING_TIERS: list[tuple[float, float, float]] = [
    (0, 50, 50.00),
    (51, 100, 100.00),
    (101, 1000, 200.00),
    (1001, 10000, 350.00),
    (10001, float("inf"), 500.00),
]


@dataclass
class FeeBreakdown:
    """Itemized fee breakdown for a permit application."""
    building_permit_fee: float = 0.0
    plan_check_fee: float = 0.0
    electrical_fee: float = 0.0
    plumbing_fee: float = 0.0
    mechanical_fee: float = 0.0
    grading_fee: float = 0.0
    technology_surcharge: float = 0.0
    other_fees: float = 0.0
    total_fees: float = 0.0
    is_waived: bool = False
    waiver_reason: Optional[str] = None
    details: dict = field(default_factory=dict)


class FeeCalculator:
    """Calculates permit fees based on ICC valuation tables and local schedules."""

    def __init__(
        self,
        plan_check_ratio: float = 0.65,
        technology_surcharge_rate: float = 0.04,
    ):
        self.plan_check_ratio = plan_check_ratio
        self.tech_surcharge_rate = technology_surcharge_rate

    def calculate_valuation_fee(self, valuation: float) -> float:
        """Calculate the building permit fee from the ICC valuation table."""
        if valuation <= 0:
            return 0.0

        for lower, upper, base_fee, rate_per_1000 in FEE_SCHEDULE:
            if lower <= valuation <= upper:
                if rate_per_1000 == 0:
                    return base_fee
                excess = valuation - lower + 0.01
                incremental = (excess / 1000.0) * rate_per_1000
                return round(base_fee + incremental, 2)

        # Should not reach here, but fallback
        return FEE_SCHEDULE[-1][2]

    def calculate_plan_check_fee(self, building_permit_fee: float) -> float:
        """Plan check fee is typically 65% of building permit fee."""
        return round(building_permit_fee * self.plan_check_ratio, 2)

    def calculate_technology_surcharge(self, subtotal: float) -> float:
        """Technology surcharge on total fees."""
        return round(subtotal * self.tech_surcharge_rate, 2)

    def get_flat_fee(self, permit_type: PermitType) -> float:
        """Get the flat fee for non-building permit types."""
        return FLAT_FEES.get(permit_type, 0.0)

    def get_electrical_fee(self, service_size: Optional[str] = None) -> float:
        """Get electrical permit fee based on service size."""
        if service_size and service_size in ELECTRICAL_SERVICE_FEES:
            return ELECTRICAL_SERVICE_FEES[service_size]
        return FLAT_FEES.get(PermitType.ELECTRICAL, 125.00)

    def get_grading_fee(self, cubic_yards: float = 0) -> float:
        """Get grading fee based on volume of earth moved."""
        if cubic_yards <= 0:
            return FLAT_FEES.get(PermitType.GRADING, 200.00)
        for low, high, fee in GRADING_TIERS:
            if low <= cubic_yards <= high:
                return fee
        return GRADING_TIERS[-1][2]

    def check_waiver(
        self,
        is_government: bool = False,
        is_affordable_housing: bool = False,
        is_solar: bool = False,
    ) -> tuple[bool, Optional[str]]:
        """Check if the permit qualifies for a fee waiver."""
        if is_government:
            return True, "Government project exempt from permit fees"
        if is_affordable_housing:
            return True, "Affordable housing project exempt from permit fees"
        if is_solar:
            return True, "Solar installation exempt from permit fees per state mandate"
        return False, None

    def calculate_refund(
        self,
        total_fees: float,
        review_started: bool = False,
        approved: bool = False,
    ) -> float:
        """Calculate refund amount based on review progress."""
        if approved:
            return 0.0
        if review_started:
            return round(total_fees * 0.50, 2)
        return round(total_fees * 0.80, 2)

    def calculate(
        self,
        permit_type: PermitType,
        project_valuation: float = 0.0,
        building_subtype: Optional[BuildingSubtype] = None,
        building_area_sqft: Optional[float] = None,
        is_government: bool = False,
        is_affordable_housing: bool = False,
        is_solar: bool = False,
        service_size: Optional[str] = None,
        cubic_yards: float = 0,
        include_electrical: bool = False,
        include_plumbing: bool = False,
        include_mechanical: bool = False,
    ) -> FeeBreakdown:
        """Calculate complete fee breakdown for a permit application."""
        # Check waiver first
        is_waived, waiver_reason = self.check_waiver(is_government, is_affordable_housing, is_solar)
        if is_waived:
            return FeeBreakdown(
                is_waived=True,
                waiver_reason=waiver_reason,
                details={"waiver_applied": True},
            )

        building_fee = 0.0
        plan_check = 0.0
        electrical = 0.0
        plumbing = 0.0
        mechanical = 0.0
        grading = 0.0

        if permit_type == PermitType.BUILDING:
            building_fee = self.calculate_valuation_fee(project_valuation)
            plan_check = self.calculate_plan_check_fee(building_fee)
            if include_electrical:
                electrical = self.get_electrical_fee(service_size)
            if include_plumbing:
                plumbing = self.get_flat_fee(PermitType.PLUMBING)
            if include_mechanical:
                mechanical = self.get_flat_fee(PermitType.MECHANICAL)
        elif permit_type == PermitType.ELECTRICAL:
            electrical = self.get_electrical_fee(service_size)
        elif permit_type == PermitType.PLUMBING:
            plumbing = self.get_flat_fee(PermitType.PLUMBING)
        elif permit_type == PermitType.MECHANICAL:
            mechanical = self.get_flat_fee(PermitType.MECHANICAL)
        elif permit_type == PermitType.GRADING:
            grading = self.get_grading_fee(cubic_yards)
        else:
            building_fee = self.get_flat_fee(permit_type)

        subtotal = building_fee + plan_check + electrical + plumbing + mechanical + grading
        tech_surcharge = self.calculate_technology_surcharge(subtotal)
        total = round(subtotal + tech_surcharge, 2)

        return FeeBreakdown(
            building_permit_fee=building_fee,
            plan_check_fee=plan_check,
            electrical_fee=electrical,
            plumbing_fee=plumbing,
            mechanical_fee=mechanical,
            grading_fee=grading,
            technology_surcharge=tech_surcharge,
            total_fees=total,
            details={
                "permit_type": permit_type.value,
                "project_valuation": project_valuation,
                "plan_check_ratio": self.plan_check_ratio,
                "tech_surcharge_rate": self.tech_surcharge_rate,
            },
        )
