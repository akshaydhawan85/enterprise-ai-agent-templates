"""Application intake processing: completeness check, categorization, and routing."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..models import (
    BuildingSubtype,
    PermitType,
    ReviewDiscipline,
    ZoningDistrict,
)


# ── Required documents per permit type ─────────────────────────────────

REQUIRED_DOCUMENTS: dict[PermitType, list[str]] = {
    PermitType.BUILDING: [
        "site_plan",
        "floor_plans",
        "structural_calculations",
        "energy_calculations",
        "soils_report",
        "title_24_compliance",
    ],
    PermitType.ELECTRICAL: [
        "load_calculations",
        "panel_schedule",
        "one_line_diagram",
    ],
    PermitType.PLUMBING: [
        "riser_diagram",
        "fixture_schedule",
    ],
    PermitType.MECHANICAL: [
        "equipment_schedule",
        "duct_layout",
        "load_calculations",
    ],
    PermitType.GRADING: [
        "grading_plan",
        "drainage_plan",
        "soils_report",
        "erosion_control_plan",
    ],
    PermitType.SIGN: [
        "sign_details",
        "site_plan",
        "elevation_drawing",
    ],
    PermitType.FENCE: [
        "site_plan",
        "fence_details",
    ],
    PermitType.POOL: [
        "site_plan",
        "pool_plans",
        "barrier_plan",
        "structural_calculations",
    ],
}

BUILDING_SUBTYPE_EXTRA_DOCS: dict[BuildingSubtype, list[str]] = {
    BuildingSubtype.NEW_CONSTRUCTION: [
        "foundation_plan",
        "roof_plan",
        "elevations",
        "sections",
        "accessibility_plan",
    ],
    BuildingSubtype.ADDITION: [
        "existing_floor_plan",
        "proposed_floor_plan",
        "elevations",
    ],
    BuildingSubtype.REMODEL: [
        "existing_floor_plan",
        "proposed_floor_plan",
    ],
    BuildingSubtype.DEMOLITION: [
        "demolition_plan",
        "asbestos_survey",
    ],
    BuildingSubtype.TENANT_IMPROVEMENT: [
        "existing_floor_plan",
        "proposed_floor_plan",
        "occupancy_letter",
    ],
    BuildingSubtype.ACCESSORY_DWELLING_UNIT: [
        "site_plan",
        "floor_plans",
        "elevations",
    ],
}

# ── OTC (Over-the-Counter) criteria ───────────────────────────────────

OTC_DESCRIPTIONS = [
    "water heater",
    "re-roof",
    "reroof",
    "window replacement",
    "door replacement",
    "siding replacement",
    "furnace replacement",
    "hvac replacement",
    "electrical panel upgrade",
    "electrical panel replacement",
    "minor repair",
    "like for like",
    "same location",
    "solar",
    "photovoltaic",
    "ev charger",
    "electric vehicle charger",
]

OTC_MAX_VALUATION = 5000.0

# Permit types that are always plan-check
ALWAYS_PLAN_CHECK_TYPES = {PermitType.GRADING}

# Building subtypes that are always plan-check
ALWAYS_PLAN_CHECK_SUBTYPES = {
    BuildingSubtype.NEW_CONSTRUCTION,
    BuildingSubtype.ADDITION,
}


# ── Review discipline routing ─────────────────────────────────────────

DISCIPLINE_ROUTING: dict[PermitType, list[ReviewDiscipline]] = {
    PermitType.BUILDING: [
        ReviewDiscipline.STRUCTURAL,
        ReviewDiscipline.FIRE,
        ReviewDiscipline.ZONING,
        ReviewDiscipline.ACCESSIBILITY,
        ReviewDiscipline.ENERGY,
    ],
    PermitType.ELECTRICAL: [ReviewDiscipline.ELECTRICAL],
    PermitType.PLUMBING: [ReviewDiscipline.PLUMBING],
    PermitType.MECHANICAL: [ReviewDiscipline.MECHANICAL],
    PermitType.GRADING: [ReviewDiscipline.ENVIRONMENTAL],
    PermitType.SIGN: [ReviewDiscipline.ZONING],
    PermitType.FENCE: [ReviewDiscipline.ZONING],
    PermitType.POOL: [ReviewDiscipline.STRUCTURAL, ReviewDiscipline.ZONING],
}


@dataclass
class CompletenessResult:
    """Result of a completeness check on a permit application."""
    is_complete: bool
    submitted_documents: list[str]
    required_documents: list[str]
    missing_documents: list[str]
    completeness_score: float
    notes: list[str] = field(default_factory=list)


@dataclass
class CategorizationResult:
    """Whether the application qualifies for OTC or needs plan check."""
    is_otc: bool
    reason: str
    permit_type: PermitType
    building_subtype: Optional[BuildingSubtype] = None


@dataclass
class RoutingResult:
    """Which discipline reviewers the application should be routed to."""
    disciplines: list[ReviewDiscipline]
    notes: list[str] = field(default_factory=list)


@dataclass
class IntakeResult:
    """Combined result of the full intake process."""
    completeness: CompletenessResult
    categorization: CategorizationResult
    routing: RoutingResult
    application_number: Optional[str] = None


class IntakeProcessor:
    """Processes new permit applications through intake steps."""

    def check_completeness(
        self,
        permit_type: PermitType,
        building_subtype: Optional[BuildingSubtype],
        submitted_documents: dict[str, bool] | list[str] | None,
    ) -> CompletenessResult:
        """Check whether all required documents have been submitted."""
        # Normalize submitted docs to a list of present document names
        if submitted_documents is None:
            submitted_list = []
        elif isinstance(submitted_documents, dict):
            submitted_list = [k for k, v in submitted_documents.items() if v]
        else:
            submitted_list = list(submitted_documents)

        required = list(REQUIRED_DOCUMENTS.get(permit_type, []))

        # Add subtype-specific documents for building permits
        if permit_type == PermitType.BUILDING and building_subtype:
            extra = BUILDING_SUBTYPE_EXTRA_DOCS.get(building_subtype, [])
            for doc in extra:
                if doc not in required:
                    required.append(doc)

        missing = [doc for doc in required if doc not in submitted_list]
        score = ((len(required) - len(missing)) / len(required) * 100.0) if required else 100.0

        notes = []
        if missing:
            notes.append(f"Missing {len(missing)} required document(s): {', '.join(missing)}")
        else:
            notes.append("All required documents submitted")

        return CompletenessResult(
            is_complete=len(missing) == 0,
            submitted_documents=submitted_list,
            required_documents=required,
            missing_documents=missing,
            completeness_score=round(score, 1),
            notes=notes,
        )

    def categorize(
        self,
        permit_type: PermitType,
        building_subtype: Optional[BuildingSubtype],
        project_description: str,
        project_valuation: float,
    ) -> CategorizationResult:
        """Determine if the application is OTC or requires plan check."""
        # Grading always needs plan check
        if permit_type in ALWAYS_PLAN_CHECK_TYPES:
            return CategorizationResult(
                is_otc=False,
                reason=f"{permit_type.value} permits always require plan check",
                permit_type=permit_type,
                building_subtype=building_subtype,
            )

        # New construction and additions always need plan check
        if building_subtype in ALWAYS_PLAN_CHECK_SUBTYPES:
            return CategorizationResult(
                is_otc=False,
                reason=f"{building_subtype.value} always requires plan check",
                permit_type=permit_type,
                building_subtype=building_subtype,
            )

        # Check if description matches OTC keywords
        desc_lower = project_description.lower()
        is_otc_desc = any(keyword in desc_lower for keyword in OTC_DESCRIPTIONS)

        # Check valuation threshold
        is_low_value = project_valuation <= OTC_MAX_VALUATION

        if is_otc_desc and is_low_value:
            return CategorizationResult(
                is_otc=True,
                reason="Minor work with low valuation qualifies for over-the-counter issuance",
                permit_type=permit_type,
                building_subtype=building_subtype,
            )
        elif is_otc_desc and not is_low_value:
            return CategorizationResult(
                is_otc=False,
                reason=f"Work matches OTC criteria but valuation ${project_valuation:,.2f} exceeds ${OTC_MAX_VALUATION:,.2f} threshold",
                permit_type=permit_type,
                building_subtype=building_subtype,
            )
        else:
            return CategorizationResult(
                is_otc=False,
                reason="Work does not match over-the-counter criteria; plan check required",
                permit_type=permit_type,
                building_subtype=building_subtype,
            )

    def route_review(
        self,
        permit_type: PermitType,
        building_subtype: Optional[BuildingSubtype],
        is_otc: bool,
        project_valuation: float = 0.0,
        number_of_stories: Optional[int] = None,
        building_area_sqft: Optional[float] = None,
    ) -> RoutingResult:
        """Determine which discipline reviewers the application should be routed to."""
        if is_otc:
            return RoutingResult(
                disciplines=[],
                notes=["OTC permit: no plan review routing required"],
            )

        disciplines = list(DISCIPLINE_ROUTING.get(permit_type, [ReviewDiscipline.ZONING]))
        notes = []

        # Add fire review for large buildings
        if (
            permit_type == PermitType.BUILDING
            and ReviewDiscipline.FIRE not in disciplines
        ):
            if (number_of_stories and number_of_stories >= 3) or (
                building_area_sqft and building_area_sqft >= 5000
            ):
                disciplines.append(ReviewDiscipline.FIRE)
                notes.append("Fire review added: large building")

        # Add environmental review for high-value projects
        if project_valuation >= 500_000 and ReviewDiscipline.ENVIRONMENTAL not in disciplines:
            disciplines.append(ReviewDiscipline.ENVIRONMENTAL)
            notes.append("Environmental review added: high-value project")

        # ADUs get reduced review
        if building_subtype == BuildingSubtype.ACCESSORY_DWELLING_UNIT:
            disciplines = [d for d in disciplines if d in (
                ReviewDiscipline.STRUCTURAL,
                ReviewDiscipline.ZONING,
                ReviewDiscipline.ENERGY,
            )]
            notes.append("ADU: reduced review disciplines per state provisions")

        return RoutingResult(disciplines=disciplines, notes=notes)

    def process(
        self,
        permit_type: PermitType,
        building_subtype: Optional[BuildingSubtype],
        project_description: str,
        project_valuation: float,
        submitted_documents: dict[str, bool] | list[str] | None,
        number_of_stories: Optional[int] = None,
        building_area_sqft: Optional[float] = None,
    ) -> IntakeResult:
        """Run the full intake process."""
        completeness = self.check_completeness(permit_type, building_subtype, submitted_documents)
        categorization = self.categorize(permit_type, building_subtype, project_description, project_valuation)
        routing = self.route_review(
            permit_type,
            building_subtype,
            categorization.is_otc,
            project_valuation,
            number_of_stories,
            building_area_sqft,
        )
        return IntakeResult(
            completeness=completeness,
            categorization=categorization,
            routing=routing,
        )

    @staticmethod
    def generate_application_number(sequence: int) -> str:
        """Generate a permit application number."""
        from datetime import datetime
        year = datetime.now().year
        return f"BP-{year}-{sequence:05d}"
