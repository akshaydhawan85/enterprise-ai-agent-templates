"""Tool: review_building_code - Check building plans against IBC 2021."""

from __future__ import annotations

from typing import Any, Optional

from ..services.code_reviewer import CodeReviewer

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "occupancy_group": {
            "type": "string",
            "description": "IBC occupancy group",
            "enum": ["A", "B", "E", "F", "H", "I", "M", "R", "S", "U"],
        },
        "construction_type": {
            "type": "string",
            "description": "IBC construction type",
            "enum": ["I-A", "I-B", "II-A", "II-B", "III-A", "III-B", "IV", "V-A", "V-B"],
        },
        "proposed_area_sqft": {"type": "number", "description": "Proposed building area in square feet"},
        "proposed_stories": {"type": "integer", "description": "Number of proposed stories"},
        "has_sprinklers": {"type": "boolean", "description": "Whether building has automatic sprinklers"},
        "use_type": {"type": "string", "description": "Use type for occupant load calculation"},
        "floor_area_sqft": {"type": "number", "description": "Floor area for occupant load"},
        "number_of_exits": {"type": "integer", "description": "Number of exits provided"},
        "travel_distance_ft": {"type": "number", "description": "Maximum travel distance to exit"},
        "total_parking_spaces": {"type": "integer", "description": "Total parking spaces for ADA calc"},
        "has_elevator": {"type": "boolean", "description": "Whether building has an elevator"},
        "climate_zone": {"type": "integer", "description": "IECC climate zone (1-8)"},
        "adjacent_occupancy": {"type": "string", "description": "Adjacent occupancy group for fire separation"},
    },
    "required": [],
}


async def review_building_code(
    occupancy_group: Optional[str] = None,
    construction_type: Optional[str] = None,
    proposed_area_sqft: Optional[float] = None,
    proposed_stories: Optional[int] = None,
    has_sprinklers: bool = False,
    use_type: str = "business",
    floor_area_sqft: Optional[float] = None,
    number_of_exits: int = 2,
    travel_distance_ft: Optional[float] = None,
    total_parking_spaces: int = 0,
    has_elevator: bool = False,
    climate_zone: int = 4,
    adjacent_occupancy: Optional[str] = None,
    door_widths_inches: Optional[list[float]] = None,
    proposed_r_values: Optional[dict[str, float]] = None,
) -> dict[str, Any]:
    """Review building code compliance."""
    from ..models import OccupancyGroup, ConstructionType

    reviewer = CodeReviewer()
    occ = OccupancyGroup(occupancy_group) if occupancy_group else None
    ct = ConstructionType(construction_type) if construction_type else None

    result = reviewer.review(
        occupancy_group=occ,
        construction_type=ct,
        proposed_area_sqft=proposed_area_sqft,
        proposed_stories=proposed_stories,
        has_sprinklers=has_sprinklers,
        use_type=use_type,
        floor_area_sqft=floor_area_sqft,
        number_of_exits=number_of_exits,
        travel_distance_ft=travel_distance_ft,
        total_parking_spaces=total_parking_spaces,
        door_widths_inches=door_widths_inches,
        has_elevator=has_elevator,
        climate_zone=climate_zone,
        proposed_r_values=proposed_r_values,
        adjacent_occupancy=adjacent_occupancy,
    )

    output: dict[str, Any] = {
        "is_compliant": result.is_compliant,
        "issues": result.issues,
        "code_references": result.code_references,
    }

    if result.area_height:
        output["area_height"] = {
            "area_compliant": result.area_height.area_compliant,
            "height_compliant": result.area_height.height_compliant,
            "allowable_area": result.area_height.allowable_area,
            "allowable_stories": result.area_height.allowable_stories,
            "proposed_area": result.area_height.proposed_area,
            "proposed_stories": result.area_height.proposed_stories,
        }

    if result.egress:
        output["egress"] = {
            "occupant_load": result.egress.occupant_load,
            "exits_required": result.egress.exits_required,
            "exit_width_inches": result.egress.exit_width_inches,
            "max_travel_distance_ft": result.egress.max_travel_distance_ft,
            "is_compliant": result.egress.is_compliant,
        }

    if result.fire_separation:
        output["fire_separation"] = {
            "required_rating_hours": result.fire_separation.required_rating_hours,
            "occupancy_pair": list(result.fire_separation.occupancy_pair),
        }

    if result.accessibility:
        output["accessibility"] = {
            "accessible_parking_required": result.accessibility.accessible_parking_required,
            "is_compliant": result.accessibility.is_compliant,
            "issues": result.accessibility.issues,
        }

    if result.energy_code:
        output["energy_code"] = {
            "climate_zone": result.energy_code.climate_zone,
            "required_r_values": result.energy_code.required_r_values,
            "is_compliant": result.energy_code.is_compliant,
            "issues": result.energy_code.issues,
        }

    return output
