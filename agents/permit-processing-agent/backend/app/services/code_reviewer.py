"""Building code compliance reviewer: IBC 2021 occupancy, construction type, egress, fire, ADA, energy."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..models import ConstructionType, OccupancyGroup


# ── IBC 2021 Allowable Area (sqft) by Occupancy x Construction Type ──
# Simplified from IBC Table 506.2 (base values, no modifications)

ALLOWABLE_AREA: dict[OccupancyGroup, dict[ConstructionType, int]] = {
    OccupancyGroup.A: {
        ConstructionType.IA: -1,  # unlimited
        ConstructionType.IB: -1,
        ConstructionType.IIA: 15500,
        ConstructionType.IIB: 8500,
        ConstructionType.IIIA: 14000,
        ConstructionType.IIIB: 8500,
        ConstructionType.IV: 15000,
        ConstructionType.VA: 11500,
        ConstructionType.VB: 5500,
    },
    OccupancyGroup.B: {
        ConstructionType.IA: -1,
        ConstructionType.IB: -1,
        ConstructionType.IIA: 37500,
        ConstructionType.IIB: 23000,
        ConstructionType.IIIA: 28500,
        ConstructionType.IIIB: 19000,
        ConstructionType.IV: 36000,
        ConstructionType.VA: 18000,
        ConstructionType.VB: 9000,
    },
    OccupancyGroup.E: {
        ConstructionType.IA: -1,
        ConstructionType.IB: -1,
        ConstructionType.IIA: 26500,
        ConstructionType.IIB: 14500,
        ConstructionType.IIIA: 23500,
        ConstructionType.IIIB: 14500,
        ConstructionType.IV: 25500,
        ConstructionType.VA: 18500,
        ConstructionType.VB: 9500,
    },
    OccupancyGroup.F: {
        ConstructionType.IA: -1,
        ConstructionType.IB: -1,
        ConstructionType.IIA: 25000,
        ConstructionType.IIB: 15500,
        ConstructionType.IIIA: 19000,
        ConstructionType.IIIB: 12000,
        ConstructionType.IV: 33500,
        ConstructionType.VA: 14000,
        ConstructionType.VB: 8500,
    },
    OccupancyGroup.M: {
        ConstructionType.IA: -1,
        ConstructionType.IB: -1,
        ConstructionType.IIA: 21500,
        ConstructionType.IIB: 12500,
        ConstructionType.IIIA: 18500,
        ConstructionType.IIIB: 12500,
        ConstructionType.IV: 20500,
        ConstructionType.VA: 14000,
        ConstructionType.VB: 9000,
    },
    OccupancyGroup.R: {
        ConstructionType.IA: -1,
        ConstructionType.IB: -1,
        ConstructionType.IIA: 24000,
        ConstructionType.IIB: 16000,
        ConstructionType.IIIA: 24000,
        ConstructionType.IIIB: 16000,
        ConstructionType.IV: 20500,
        ConstructionType.VA: 12000,
        ConstructionType.VB: 7000,
    },
    OccupancyGroup.S: {
        ConstructionType.IA: -1,
        ConstructionType.IB: -1,
        ConstructionType.IIA: 26000,
        ConstructionType.IIB: 17500,
        ConstructionType.IIIA: 26000,
        ConstructionType.IIIB: 17500,
        ConstructionType.IV: 25500,
        ConstructionType.VA: 14000,
        ConstructionType.VB: 9000,
    },
}

# ── Allowable Height (stories) ────────────────────────────────────────

ALLOWABLE_STORIES: dict[OccupancyGroup, dict[ConstructionType, int]] = {
    OccupancyGroup.A: {
        ConstructionType.IA: -1, ConstructionType.IB: 11, ConstructionType.IIA: 3,
        ConstructionType.IIB: 2, ConstructionType.IIIA: 3, ConstructionType.IIIB: 2,
        ConstructionType.IV: 3, ConstructionType.VA: 2, ConstructionType.VB: 1,
    },
    OccupancyGroup.B: {
        ConstructionType.IA: -1, ConstructionType.IB: 11, ConstructionType.IIA: 5,
        ConstructionType.IIB: 3, ConstructionType.IIIA: 5, ConstructionType.IIIB: 3,
        ConstructionType.IV: 5, ConstructionType.VA: 3, ConstructionType.VB: 2,
    },
    OccupancyGroup.R: {
        ConstructionType.IA: -1, ConstructionType.IB: 11, ConstructionType.IIA: 4,
        ConstructionType.IIB: 4, ConstructionType.IIIA: 4, ConstructionType.IIIB: 4,
        ConstructionType.IV: 4, ConstructionType.VA: 3, ConstructionType.VB: 2,
    },
    OccupancyGroup.M: {
        ConstructionType.IA: -1, ConstructionType.IB: 11, ConstructionType.IIA: 4,
        ConstructionType.IIB: 2, ConstructionType.IIIA: 4, ConstructionType.IIIB: 2,
        ConstructionType.IV: 4, ConstructionType.VA: 3, ConstructionType.VB: 1,
    },
}

# ── Fire Resistance Ratings (hours) between occupancies (IBC 508.4) ──

FIRE_SEPARATION_HOURS: dict[tuple[str, str], float] = {
    ("A", "B"): 2.0,
    ("A", "R"): 2.0,
    ("A", "M"): 2.0,
    ("A", "S"): 2.0,
    ("B", "R"): 1.0,
    ("B", "M"): 1.0,
    ("B", "S"): 1.0,
    ("B", "F"): 2.0,
    ("M", "R"): 2.0,
    ("M", "S"): 1.0,
    ("R", "S"): 2.0,
    ("R", "F"): 2.0,
    ("H", "A"): 3.0,
    ("H", "B"): 3.0,
    ("H", "R"): 4.0,
}

# ── Occupant Load Factors (sqft per occupant, IBC Table 1004.5) ──────

OCCUPANT_LOAD_FACTORS: dict[str, float] = {
    "assembly_standing": 5.0,
    "assembly_seated_fixed": 15.0,
    "assembly_seated_movable": 7.0,
    "business": 100.0,
    "educational": 20.0,
    "industrial": 100.0,
    "mercantile_basement_ground": 30.0,
    "mercantile_upper": 60.0,
    "residential": 200.0,
    "storage": 300.0,
    "office": 100.0,
    "retail": 30.0,
    "restaurant": 15.0,
    "warehouse": 300.0,
}

# ── Egress widths ─────────────────────────────────────────────────────

EGRESS_WIDTH_PER_OCCUPANT_STAIRS = 0.3  # inches per occupant for stairs
EGRESS_WIDTH_PER_OCCUPANT_LEVEL = 0.2   # inches per occupant for level components
MAX_TRAVEL_DISTANCE_SPRINKLERED = 300   # feet
MAX_TRAVEL_DISTANCE_UNSPRINKLERED = 200
OCCUPANT_THRESHOLD_TWO_EXITS = 50

# ── ADA / ICC A117.1 ─────────────────────────────────────────────────

ADA_PARKING_RATIOS = [
    (25, 1), (50, 2), (75, 3), (100, 4), (150, 5),
    (200, 6), (300, 7), (400, 8), (500, 9),
]
ADA_MIN_DOOR_WIDTH_INCHES = 32.0
ADA_MAX_THRESHOLD_HEIGHT_INCHES = 0.5

# ── Energy Code (IECC) R-values by climate zone ──────────────────────

INSULATION_R_VALUES: dict[int, dict[str, float]] = {
    1: {"ceiling": 30, "wall": 13, "floor": 0, "basement": 0},
    2: {"ceiling": 38, "wall": 13, "floor": 0, "basement": 0},
    3: {"ceiling": 38, "wall": 13, "floor": 0, "basement": 5},
    4: {"ceiling": 49, "wall": 13, "floor": 19, "basement": 10},
    5: {"ceiling": 49, "wall": 20, "floor": 30, "basement": 10},
    6: {"ceiling": 49, "wall": 20, "floor": 30, "basement": 15},
    7: {"ceiling": 49, "wall": 21, "floor": 38, "basement": 15},
    8: {"ceiling": 49, "wall": 21, "floor": 38, "basement": 15},
}


@dataclass
class AreaHeightCheck:
    area_compliant: bool
    height_compliant: bool
    allowable_area: int
    allowable_stories: int
    proposed_area: float
    proposed_stories: int
    sprinkler_increase_applicable: bool = False
    details: dict = field(default_factory=dict)


@dataclass
class EgressCheck:
    occupant_load: int
    exits_required: int
    exit_width_inches: float
    max_travel_distance_ft: int
    is_compliant: bool
    issues: list[str] = field(default_factory=list)


@dataclass
class FireSeparationCheck:
    required_rating_hours: float
    occupancy_pair: tuple[str, str]
    details: dict = field(default_factory=dict)


@dataclass
class AccessibilityCheck:
    accessible_parking_required: int
    accessible_route_required: bool
    min_door_width_inches: float
    is_compliant: bool
    issues: list[str] = field(default_factory=list)


@dataclass
class EnergyCodeCheck:
    climate_zone: int
    required_r_values: dict[str, float]
    is_compliant: bool
    issues: list[str] = field(default_factory=list)


@dataclass
class CodeReviewResult:
    is_compliant: bool
    area_height: Optional[AreaHeightCheck] = None
    egress: Optional[EgressCheck] = None
    fire_separation: Optional[FireSeparationCheck] = None
    accessibility: Optional[AccessibilityCheck] = None
    energy_code: Optional[EnergyCodeCheck] = None
    code_references: list[str] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)


class CodeReviewer:
    """Reviews building plans against IBC 2021, ADA, and IECC codes."""

    def check_allowable_area_height(
        self,
        occupancy_group: OccupancyGroup,
        construction_type: ConstructionType,
        proposed_area_sqft: float,
        proposed_stories: int,
        has_sprinklers: bool = False,
        frontage_increase_pct: float = 0.0,
    ) -> AreaHeightCheck:
        """Check if proposed area and height comply with IBC Table 506.2."""
        area_table = ALLOWABLE_AREA.get(occupancy_group, {})
        stories_table = ALLOWABLE_STORIES.get(occupancy_group, {})

        base_area = area_table.get(construction_type, 0)
        base_stories = stories_table.get(construction_type, 0)

        # Unlimited check (-1 means unlimited)
        if base_area == -1:
            allowable_area = -1
        else:
            allowable_area = base_area
            # Sprinkler increase: +200% area
            if has_sprinklers and base_area > 0:
                allowable_area = base_area * 3  # original + 200%
            # Frontage increase
            if frontage_increase_pct > 0 and allowable_area > 0:
                allowable_area = int(allowable_area * (1 + frontage_increase_pct / 100))

        if base_stories == -1:
            allowable_stories = -1
        else:
            allowable_stories = base_stories
            if has_sprinklers and base_stories > 0:
                allowable_stories = base_stories + 1

        area_ok = allowable_area == -1 or proposed_area_sqft <= allowable_area
        stories_ok = allowable_stories == -1 or proposed_stories <= allowable_stories

        return AreaHeightCheck(
            area_compliant=area_ok,
            height_compliant=stories_ok,
            allowable_area=allowable_area,
            allowable_stories=allowable_stories,
            proposed_area=proposed_area_sqft,
            proposed_stories=proposed_stories,
            sprinkler_increase_applicable=has_sprinklers,
            details={
                "occupancy": occupancy_group.value,
                "construction_type": construction_type.value,
                "base_area": base_area,
                "base_stories": base_stories,
                "has_sprinklers": has_sprinklers,
                "ibc_reference": "IBC 2021 Table 506.2",
            },
        )

    def calculate_occupant_load(
        self,
        use_type: str,
        floor_area_sqft: float,
    ) -> int:
        """Calculate occupant load per IBC Table 1004.5."""
        factor = OCCUPANT_LOAD_FACTORS.get(use_type.lower(), 100.0)
        return max(1, int(floor_area_sqft / factor + 0.999))

    def check_egress(
        self,
        occupant_load: int,
        number_of_exits: int = 2,
        has_sprinklers: bool = False,
        travel_distance_ft: Optional[float] = None,
    ) -> EgressCheck:
        """Check means of egress compliance per IBC Chapter 10."""
        issues = []

        # Number of exits
        exits_required = 1 if occupant_load <= OCCUPANT_THRESHOLD_TWO_EXITS else 2
        if occupant_load > 500:
            exits_required = 3
        if occupant_load > 1000:
            exits_required = 4

        if number_of_exits < exits_required:
            issues.append(
                f"Insufficient exits: {number_of_exits} provided, {exits_required} required "
                f"(occupant load {occupant_load})"
            )

        # Exit width
        exit_width = occupant_load * EGRESS_WIDTH_PER_OCCUPANT_STAIRS
        if exit_width < 36:
            exit_width = 36.0  # minimum door width

        # Travel distance
        max_distance = MAX_TRAVEL_DISTANCE_SPRINKLERED if has_sprinklers else MAX_TRAVEL_DISTANCE_UNSPRINKLERED
        if travel_distance_ft is not None and travel_distance_ft > max_distance:
            issues.append(
                f"Travel distance {travel_distance_ft}ft exceeds maximum {max_distance}ft"
            )

        return EgressCheck(
            occupant_load=occupant_load,
            exits_required=exits_required,
            exit_width_inches=exit_width,
            max_travel_distance_ft=max_distance,
            is_compliant=len(issues) == 0,
            issues=issues,
        )

    def get_fire_separation(
        self,
        occupancy_a: str,
        occupancy_b: str,
    ) -> FireSeparationCheck:
        """Determine required fire separation rating between two occupancies."""
        pair = (occupancy_a.upper(), occupancy_b.upper())
        reverse_pair = (occupancy_b.upper(), occupancy_a.upper())
        rating = FIRE_SEPARATION_HOURS.get(pair) or FIRE_SEPARATION_HOURS.get(reverse_pair, 0.0)
        return FireSeparationCheck(
            required_rating_hours=rating,
            occupancy_pair=pair,
            details={"ibc_reference": "IBC 2021 Table 508.4"},
        )

    def check_accessibility(
        self,
        total_parking_spaces: int,
        door_widths_inches: Optional[list[float]] = None,
        has_elevator: bool = False,
        number_of_stories: int = 1,
    ) -> AccessibilityCheck:
        """Check ADA/ICC A117.1 accessibility requirements."""
        issues = []

        # Accessible parking
        accessible_required = 0
        for threshold, count in ADA_PARKING_RATIOS:
            if total_parking_spaces <= threshold:
                accessible_required = count
                break
        if total_parking_spaces > 500:
            accessible_required = 9 + int((total_parking_spaces - 500) / 100 + 0.999)

        # Elevator requirement for multi-story
        if number_of_stories > 1 and not has_elevator:
            issues.append("Elevator required for multi-story accessible route")

        # Door widths
        if door_widths_inches:
            for i, width in enumerate(door_widths_inches):
                if width < ADA_MIN_DOOR_WIDTH_INCHES:
                    issues.append(
                        f"Door {i + 1} width {width}\" is less than minimum {ADA_MIN_DOOR_WIDTH_INCHES}\""
                    )

        return AccessibilityCheck(
            accessible_parking_required=accessible_required,
            accessible_route_required=True,
            min_door_width_inches=ADA_MIN_DOOR_WIDTH_INCHES,
            is_compliant=len(issues) == 0,
            issues=issues,
        )

    def check_energy_code(
        self,
        climate_zone: int,
        proposed_r_values: Optional[dict[str, float]] = None,
    ) -> EnergyCodeCheck:
        """Check IECC energy code compliance."""
        issues = []
        required = INSULATION_R_VALUES.get(climate_zone, INSULATION_R_VALUES[4])

        if proposed_r_values:
            for component, required_r in required.items():
                proposed_r = proposed_r_values.get(component, 0)
                if required_r > 0 and proposed_r < required_r:
                    issues.append(
                        f"{component.title()} insulation R-{proposed_r} is less than required R-{required_r} "
                        f"for climate zone {climate_zone}"
                    )

        return EnergyCodeCheck(
            climate_zone=climate_zone,
            required_r_values=required,
            is_compliant=len(issues) == 0,
            issues=issues,
        )

    def review(
        self,
        occupancy_group: Optional[OccupancyGroup] = None,
        construction_type: Optional[ConstructionType] = None,
        proposed_area_sqft: Optional[float] = None,
        proposed_stories: Optional[int] = None,
        has_sprinklers: bool = False,
        use_type: str = "business",
        floor_area_sqft: Optional[float] = None,
        number_of_exits: int = 2,
        travel_distance_ft: Optional[float] = None,
        total_parking_spaces: int = 0,
        door_widths_inches: Optional[list[float]] = None,
        has_elevator: bool = False,
        climate_zone: int = 4,
        proposed_r_values: Optional[dict[str, float]] = None,
        adjacent_occupancy: Optional[str] = None,
    ) -> CodeReviewResult:
        """Run comprehensive code review."""
        all_issues = []
        code_refs = []
        area_height = None
        egress = None
        fire_sep = None
        accessibility = None
        energy = None

        # Area and height
        if occupancy_group and construction_type and proposed_area_sqft and proposed_stories:
            area_height = self.check_allowable_area_height(
                occupancy_group, construction_type, proposed_area_sqft, proposed_stories, has_sprinklers
            )
            if not area_height.area_compliant:
                all_issues.append(
                    f"Proposed area {proposed_area_sqft} sqft exceeds allowable {area_height.allowable_area} sqft"
                )
            if not area_height.height_compliant:
                all_issues.append(
                    f"Proposed {proposed_stories} stories exceeds allowable {area_height.allowable_stories}"
                )
            code_refs.append("IBC 2021 Table 506.2 - Allowable Building Heights and Areas")

        # Egress
        if floor_area_sqft:
            occ_load = self.calculate_occupant_load(use_type, floor_area_sqft)
            egress = self.check_egress(occ_load, number_of_exits, has_sprinklers, travel_distance_ft)
            all_issues.extend(egress.issues)
            code_refs.append("IBC 2021 Chapter 10 - Means of Egress")

        # Fire separation
        if occupancy_group and adjacent_occupancy:
            fire_sep = self.get_fire_separation(occupancy_group.value, adjacent_occupancy)
            code_refs.append("IBC 2021 Table 508.4 - Required Separation of Occupancies")

        # Accessibility
        accessibility = self.check_accessibility(
            total_parking_spaces, door_widths_inches, has_elevator,
            proposed_stories or 1
        )
        all_issues.extend(accessibility.issues)
        code_refs.append("ICC A117.1 / ADA Standards for Accessible Design")

        # Energy code
        energy = self.check_energy_code(climate_zone, proposed_r_values)
        all_issues.extend(energy.issues)
        code_refs.append("IECC 2021 - International Energy Conservation Code")

        return CodeReviewResult(
            is_compliant=len(all_issues) == 0,
            area_height=area_height,
            egress=egress,
            fire_separation=fire_sep,
            accessibility=accessibility,
            energy_code=energy,
            code_references=code_refs,
            issues=all_issues,
        )
