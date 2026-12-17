"""Zoning compliance checker: use permissions, setbacks, FAR, lot coverage, parking."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..models import ZoningDistrict


# ── Zoning District Configurations ────────────────────────────────────

@dataclass(frozen=True)
class DimensionalStandards:
    """Dimensional standards for a zoning district."""
    front_setback_ft: float
    side_setback_ft: float
    rear_setback_ft: float
    max_height_ft: float
    max_far: float
    max_lot_coverage_pct: float
    min_lot_area_sqft: float


@dataclass(frozen=True)
class ParkingRequirement:
    """Parking ratio per use type within a zoning district."""
    use_type: str
    spaces_per_unit: Optional[float] = None          # for residential
    spaces_per_sqft: Optional[float] = None          # for commercial (1 per X sqft)
    min_spaces: int = 1


DIMENSIONAL_STANDARDS: dict[ZoningDistrict, DimensionalStandards] = {
    ZoningDistrict.R1: DimensionalStandards(
        front_setback_ft=25.0, side_setback_ft=5.0, rear_setback_ft=20.0,
        max_height_ft=35.0, max_far=0.4, max_lot_coverage_pct=40.0, min_lot_area_sqft=6000.0,
    ),
    ZoningDistrict.R2: DimensionalStandards(
        front_setback_ft=20.0, side_setback_ft=5.0, rear_setback_ft=20.0,
        max_height_ft=35.0, max_far=0.5, max_lot_coverage_pct=45.0, min_lot_area_sqft=5000.0,
    ),
    ZoningDistrict.R3: DimensionalStandards(
        front_setback_ft=15.0, side_setback_ft=5.0, rear_setback_ft=15.0,
        max_height_ft=45.0, max_far=0.75, max_lot_coverage_pct=50.0, min_lot_area_sqft=4000.0,
    ),
    ZoningDistrict.R4: DimensionalStandards(
        front_setback_ft=15.0, side_setback_ft=5.0, rear_setback_ft=15.0,
        max_height_ft=55.0, max_far=1.5, max_lot_coverage_pct=55.0, min_lot_area_sqft=3000.0,
    ),
    ZoningDistrict.C1: DimensionalStandards(
        front_setback_ft=10.0, side_setback_ft=0.0, rear_setback_ft=10.0,
        max_height_ft=45.0, max_far=1.0, max_lot_coverage_pct=60.0, min_lot_area_sqft=5000.0,
    ),
    ZoningDistrict.C2: DimensionalStandards(
        front_setback_ft=10.0, side_setback_ft=0.0, rear_setback_ft=10.0,
        max_height_ft=55.0, max_far=2.0, max_lot_coverage_pct=70.0, min_lot_area_sqft=5000.0,
    ),
    ZoningDistrict.C3: DimensionalStandards(
        front_setback_ft=5.0, side_setback_ft=0.0, rear_setback_ft=5.0,
        max_height_ft=65.0, max_far=3.0, max_lot_coverage_pct=80.0, min_lot_area_sqft=10000.0,
    ),
    ZoningDistrict.M1: DimensionalStandards(
        front_setback_ft=15.0, side_setback_ft=10.0, rear_setback_ft=10.0,
        max_height_ft=45.0, max_far=1.0, max_lot_coverage_pct=60.0, min_lot_area_sqft=10000.0,
    ),
    ZoningDistrict.M2: DimensionalStandards(
        front_setback_ft=20.0, side_setback_ft=15.0, rear_setback_ft=15.0,
        max_height_ft=55.0, max_far=1.0, max_lot_coverage_pct=50.0, min_lot_area_sqft=20000.0,
    ),
    ZoningDistrict.PD: DimensionalStandards(
        front_setback_ft=15.0, side_setback_ft=5.0, rear_setback_ft=15.0,
        max_height_ft=55.0, max_far=1.5, max_lot_coverage_pct=55.0, min_lot_area_sqft=5000.0,
    ),
    ZoningDistrict.OS: DimensionalStandards(
        front_setback_ft=50.0, side_setback_ft=25.0, rear_setback_ft=50.0,
        max_height_ft=25.0, max_far=0.1, max_lot_coverage_pct=10.0, min_lot_area_sqft=20000.0,
    ),
    ZoningDistrict.MU: DimensionalStandards(
        front_setback_ft=5.0, side_setback_ft=0.0, rear_setback_ft=10.0,
        max_height_ft=65.0, max_far=3.0, max_lot_coverage_pct=80.0, min_lot_area_sqft=5000.0,
    ),
}

# ── Permitted Uses ────────────────────────────────────────────────────

# Values: "permitted", "conditional", "accessory", "not_permitted"
LAND_USE_TABLE: dict[ZoningDistrict, dict[str, str]] = {
    ZoningDistrict.R1: {
        "single_family": "permitted",
        "duplex": "not_permitted",
        "multi_family": "not_permitted",
        "retail": "not_permitted",
        "office": "not_permitted",
        "industrial": "not_permitted",
        "home_occupation": "accessory",
        "adu": "permitted",
        "church": "conditional",
        "school": "conditional",
        "park": "permitted",
    },
    ZoningDistrict.R2: {
        "single_family": "permitted",
        "duplex": "permitted",
        "multi_family": "not_permitted",
        "retail": "not_permitted",
        "office": "not_permitted",
        "industrial": "not_permitted",
        "home_occupation": "accessory",
        "adu": "permitted",
        "church": "conditional",
        "school": "conditional",
        "park": "permitted",
    },
    ZoningDistrict.R3: {
        "single_family": "permitted",
        "duplex": "permitted",
        "multi_family": "permitted",
        "retail": "not_permitted",
        "office": "conditional",
        "industrial": "not_permitted",
        "home_occupation": "accessory",
        "adu": "permitted",
        "church": "conditional",
        "school": "conditional",
        "park": "permitted",
    },
    ZoningDistrict.R4: {
        "single_family": "permitted",
        "duplex": "permitted",
        "multi_family": "permitted",
        "retail": "conditional",
        "office": "conditional",
        "industrial": "not_permitted",
        "home_occupation": "accessory",
        "adu": "permitted",
        "church": "permitted",
        "school": "conditional",
        "park": "permitted",
    },
    ZoningDistrict.C1: {
        "single_family": "not_permitted",
        "duplex": "not_permitted",
        "multi_family": "conditional",
        "retail": "permitted",
        "office": "permitted",
        "restaurant": "permitted",
        "industrial": "not_permitted",
        "park": "permitted",
    },
    ZoningDistrict.C2: {
        "single_family": "not_permitted",
        "duplex": "not_permitted",
        "multi_family": "conditional",
        "retail": "permitted",
        "office": "permitted",
        "restaurant": "permitted",
        "hotel": "permitted",
        "entertainment": "conditional",
        "industrial": "not_permitted",
        "park": "permitted",
    },
    ZoningDistrict.C3: {
        "single_family": "not_permitted",
        "duplex": "not_permitted",
        "multi_family": "permitted",
        "retail": "permitted",
        "office": "permitted",
        "restaurant": "permitted",
        "hotel": "permitted",
        "entertainment": "permitted",
        "industrial": "conditional",
        "park": "permitted",
    },
    ZoningDistrict.M1: {
        "single_family": "not_permitted",
        "retail": "conditional",
        "office": "permitted",
        "light_industrial": "permitted",
        "warehouse": "permitted",
        "industrial": "not_permitted",
        "park": "permitted",
    },
    ZoningDistrict.M2: {
        "single_family": "not_permitted",
        "retail": "not_permitted",
        "office": "permitted",
        "light_industrial": "permitted",
        "warehouse": "permitted",
        "industrial": "permitted",
        "park": "permitted",
    },
    ZoningDistrict.PD: {
        "single_family": "conditional",
        "duplex": "conditional",
        "multi_family": "conditional",
        "retail": "conditional",
        "office": "conditional",
        "restaurant": "conditional",
        "park": "permitted",
    },
    ZoningDistrict.OS: {
        "park": "permitted",
        "recreation": "permitted",
        "agriculture": "permitted",
        "single_family": "conditional",
    },
    ZoningDistrict.MU: {
        "single_family": "permitted",
        "duplex": "permitted",
        "multi_family": "permitted",
        "retail": "permitted",
        "office": "permitted",
        "restaurant": "permitted",
        "hotel": "conditional",
        "entertainment": "conditional",
        "light_industrial": "conditional",
        "park": "permitted",
    },
}

# ── Parking Requirements ──────────────────────────────────────────────

PARKING_RATIOS: dict[str, ParkingRequirement] = {
    "single_family": ParkingRequirement(use_type="single_family", spaces_per_unit=2.0),
    "duplex": ParkingRequirement(use_type="duplex", spaces_per_unit=1.5),
    "multi_family": ParkingRequirement(use_type="multi_family", spaces_per_unit=1.5),
    "adu": ParkingRequirement(use_type="adu", spaces_per_unit=0.0, min_spaces=0),
    "retail": ParkingRequirement(use_type="retail", spaces_per_sqft=250.0),
    "office": ParkingRequirement(use_type="office", spaces_per_sqft=300.0),
    "restaurant": ParkingRequirement(use_type="restaurant", spaces_per_sqft=100.0),
    "hotel": ParkingRequirement(use_type="hotel", spaces_per_unit=1.0),
    "warehouse": ParkingRequirement(use_type="warehouse", spaces_per_sqft=1000.0),
    "light_industrial": ParkingRequirement(use_type="light_industrial", spaces_per_sqft=500.0),
    "industrial": ParkingRequirement(use_type="industrial", spaces_per_sqft=500.0),
    "church": ParkingRequirement(use_type="church", spaces_per_sqft=100.0),
    "school": ParkingRequirement(use_type="school", spaces_per_sqft=200.0),
}


@dataclass
class SetbackCheck:
    front_compliant: bool
    side_compliant: bool
    rear_compliant: bool
    is_compliant: bool
    details: dict = field(default_factory=dict)


@dataclass
class ZoningResult:
    """Full zoning compliance result."""
    zoning_district: ZoningDistrict
    is_compliant: bool
    use_permitted: bool
    use_type: str  # "permitted", "conditional", "accessory", "not_permitted"
    setback_compliant: bool
    height_compliant: bool
    far_compliant: bool
    lot_coverage_compliant: bool
    parking_compliant: bool
    variance_required: bool
    variance_items: list[str] = field(default_factory=list)
    details: dict = field(default_factory=dict)


class ZoningChecker:
    """Checks zoning compliance for a permit application."""

    def check_use_permission(
        self,
        zoning_district: ZoningDistrict,
        proposed_use: str,
    ) -> tuple[bool, str]:
        """Check if the proposed use is permitted in the given zoning district."""
        uses = LAND_USE_TABLE.get(zoning_district, {})
        use_lower = proposed_use.lower().strip()
        use_type = uses.get(use_lower, "not_permitted")
        is_permitted = use_type in ("permitted", "conditional", "accessory")
        return is_permitted, use_type

    def check_setbacks(
        self,
        zoning_district: ZoningDistrict,
        front_setback_ft: Optional[float],
        side_setback_ft: Optional[float],
        rear_setback_ft: Optional[float],
    ) -> SetbackCheck:
        """Check if proposed setbacks meet district requirements."""
        standards = DIMENSIONAL_STANDARDS.get(zoning_district)
        if not standards:
            return SetbackCheck(True, True, True, True, {"note": "Unknown district"})

        details = {}
        front_ok = True
        side_ok = True
        rear_ok = True

        if front_setback_ft is not None:
            front_ok = front_setback_ft >= standards.front_setback_ft
            details["front"] = {
                "proposed": front_setback_ft,
                "required": standards.front_setback_ft,
                "compliant": front_ok,
            }

        if side_setback_ft is not None:
            side_ok = side_setback_ft >= standards.side_setback_ft
            details["side"] = {
                "proposed": side_setback_ft,
                "required": standards.side_setback_ft,
                "compliant": side_ok,
            }

        if rear_setback_ft is not None:
            rear_ok = rear_setback_ft >= standards.rear_setback_ft
            details["rear"] = {
                "proposed": rear_setback_ft,
                "required": standards.rear_setback_ft,
                "compliant": rear_ok,
            }

        return SetbackCheck(
            front_compliant=front_ok,
            side_compliant=side_ok,
            rear_compliant=rear_ok,
            is_compliant=front_ok and side_ok and rear_ok,
            details=details,
        )

    def check_height(
        self,
        zoning_district: ZoningDistrict,
        building_height_ft: Optional[float],
    ) -> tuple[bool, dict]:
        """Check if proposed height meets district maximum."""
        standards = DIMENSIONAL_STANDARDS.get(zoning_district)
        if not standards or building_height_ft is None:
            return True, {}
        compliant = building_height_ft <= standards.max_height_ft
        return compliant, {
            "proposed": building_height_ft,
            "maximum": standards.max_height_ft,
            "compliant": compliant,
        }

    def check_far(
        self,
        zoning_district: ZoningDistrict,
        far: Optional[float],
    ) -> tuple[bool, dict]:
        """Check Floor Area Ratio compliance."""
        standards = DIMENSIONAL_STANDARDS.get(zoning_district)
        if not standards or far is None:
            return True, {}
        compliant = far <= standards.max_far
        return compliant, {
            "proposed": far,
            "maximum": standards.max_far,
            "compliant": compliant,
        }

    def check_lot_coverage(
        self,
        zoning_district: ZoningDistrict,
        lot_coverage_pct: Optional[float],
    ) -> tuple[bool, dict]:
        """Check lot coverage compliance."""
        standards = DIMENSIONAL_STANDARDS.get(zoning_district)
        if not standards or lot_coverage_pct is None:
            return True, {}
        compliant = lot_coverage_pct <= standards.max_lot_coverage_pct
        return compliant, {
            "proposed": lot_coverage_pct,
            "maximum": standards.max_lot_coverage_pct,
            "compliant": compliant,
        }

    def calculate_required_parking(
        self,
        proposed_use: str,
        number_of_units: Optional[int] = None,
        building_area_sqft: Optional[float] = None,
    ) -> int:
        """Calculate the required number of parking spaces."""
        use_lower = proposed_use.lower().strip()
        ratio = PARKING_RATIOS.get(use_lower)
        if not ratio:
            return 1  # minimum

        if ratio.spaces_per_unit is not None and number_of_units is not None:
            required = int(ratio.spaces_per_unit * number_of_units + 0.999)
        elif ratio.spaces_per_sqft is not None and building_area_sqft is not None:
            required = int(building_area_sqft / ratio.spaces_per_sqft + 0.999)
        else:
            required = ratio.min_spaces

        return max(required, ratio.min_spaces)

    def check_parking(
        self,
        proposed_use: str,
        parking_spaces: Optional[int],
        number_of_units: Optional[int] = None,
        building_area_sqft: Optional[float] = None,
    ) -> tuple[bool, dict]:
        """Check parking compliance."""
        if parking_spaces is None:
            return True, {}
        required = self.calculate_required_parking(proposed_use, number_of_units, building_area_sqft)
        compliant = parking_spaces >= required
        return compliant, {
            "proposed": parking_spaces,
            "required": required,
            "compliant": compliant,
        }

    def check_compliance(
        self,
        zoning_district: ZoningDistrict,
        proposed_use: str,
        front_setback_ft: Optional[float] = None,
        side_setback_ft: Optional[float] = None,
        rear_setback_ft: Optional[float] = None,
        building_height_ft: Optional[float] = None,
        far: Optional[float] = None,
        lot_coverage_pct: Optional[float] = None,
        parking_spaces: Optional[int] = None,
        number_of_units: Optional[int] = None,
        building_area_sqft: Optional[float] = None,
    ) -> ZoningResult:
        """Run all zoning compliance checks."""
        use_permitted, use_type = self.check_use_permission(zoning_district, proposed_use)
        setback = self.check_setbacks(zoning_district, front_setback_ft, side_setback_ft, rear_setback_ft)
        height_ok, height_detail = self.check_height(zoning_district, building_height_ft)
        far_ok, far_detail = self.check_far(zoning_district, far)
        coverage_ok, coverage_detail = self.check_lot_coverage(zoning_district, lot_coverage_pct)
        parking_ok, parking_detail = self.check_parking(
            proposed_use, parking_spaces, number_of_units, building_area_sqft
        )

        variance_items: list[str] = []
        if not use_permitted:
            variance_items.append(f"Use '{proposed_use}' is {use_type} in {zoning_district.value}")
        if not setback.is_compliant:
            if not setback.front_compliant:
                variance_items.append("Front setback non-compliant")
            if not setback.side_compliant:
                variance_items.append("Side setback non-compliant")
            if not setback.rear_compliant:
                variance_items.append("Rear setback non-compliant")
        if not height_ok:
            variance_items.append("Height exceeds maximum")
        if not far_ok:
            variance_items.append("FAR exceeds maximum")
        if not coverage_ok:
            variance_items.append("Lot coverage exceeds maximum")
        if not parking_ok:
            variance_items.append("Insufficient parking")

        is_compliant = (
            use_permitted
            and setback.is_compliant
            and height_ok
            and far_ok
            and coverage_ok
            and parking_ok
        )

        details = {
            "use": {"proposed": proposed_use, "type": use_type, "permitted": use_permitted},
            "setbacks": setback.details,
            "height": height_detail,
            "far": far_detail,
            "lot_coverage": coverage_detail,
            "parking": parking_detail,
        }

        return ZoningResult(
            zoning_district=zoning_district,
            is_compliant=is_compliant,
            use_permitted=use_permitted,
            use_type=use_type,
            setback_compliant=setback.is_compliant,
            height_compliant=height_ok,
            far_compliant=far_ok,
            lot_coverage_compliant=coverage_ok,
            parking_compliant=parking_ok,
            variance_required=len(variance_items) > 0,
            variance_items=variance_items,
            details=details,
        )
