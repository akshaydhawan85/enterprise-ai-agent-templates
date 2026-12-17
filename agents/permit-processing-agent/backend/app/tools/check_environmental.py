"""Tool: check_environmental - Assess environmental review requirements (NEPA/CEQA/wetlands)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


# ── NEPA Categorical Exclusions ───────────────────────────────────────
# Project types that typically qualify for categorical exclusion (CatEx)

CATEGORICAL_EXCLUSION_TYPES = [
    "interior_renovation",
    "minor_repair",
    "maintenance",
    "small_addition",
    "fence",
    "sign",
    "utility_connection",
    "sidewalk_repair",
    "reroof",
    "window_replacement",
    "solar_installation",
    "ev_charger",
]

# ── Environmental Sensitivity Triggers ────────────────────────────────

WETLAND_BUFFER_FT = 100  # buffer distance from wetlands
FLOOD_ZONES_REQUIRING_REVIEW = ["A", "AE", "AH", "AO", "V", "VE"]
DISTURBANCE_THRESHOLD_ACRES = 1.0  # triggers SWPPP requirement


@dataclass
class EnvironmentalResult:
    """Result of environmental review assessment."""
    category: str  # categorical_exclusion, environmental_assessment, environmental_impact_statement, exempt
    is_compliant: bool
    wetlands_present: bool = False
    endangered_species: bool = False
    historical_site: bool = False
    stormwater_required: bool = False
    flood_zone: Optional[str] = None
    findings: dict = field(default_factory=dict)
    mitigation_measures: list[str] = field(default_factory=list)
    required_permits: list[str] = field(default_factory=list)


class EnvironmentalChecker:
    """Assesses environmental review requirements."""

    def determine_nepa_category(
        self,
        project_type: str,
        disturbance_acres: float = 0.0,
        is_federal_funding: bool = False,
        is_federal_land: bool = False,
        wetlands_present: bool = False,
        endangered_species: bool = False,
        historical_site: bool = False,
    ) -> str:
        """Determine the NEPA review category."""
        # Not a federal action -> exempt
        if not is_federal_funding and not is_federal_land:
            return "exempt"

        # Check for EIS triggers
        if (
            disturbance_acres > 10.0
            or (endangered_species and disturbance_acres > 1.0)
            or (wetlands_present and disturbance_acres > 5.0)
        ):
            return "environmental_impact_statement"

        # Check for EA triggers
        if (
            wetlands_present
            or endangered_species
            or historical_site
            or disturbance_acres > DISTURBANCE_THRESHOLD_ACRES
        ):
            return "environmental_assessment"

        # Check for CatEx
        project_lower = project_type.lower().replace(" ", "_")
        if project_lower in CATEGORICAL_EXCLUSION_TYPES:
            return "categorical_exclusion"

        # Default to EA for federal projects not matching CatEx
        return "environmental_assessment"

    def check_wetlands(
        self,
        wetlands_present: bool,
        distance_to_wetland_ft: Optional[float] = None,
        disturbance_acres: float = 0.0,
    ) -> tuple[bool, list[str], list[str]]:
        """Check Section 404 Clean Water Act requirements."""
        permits = []
        measures = []
        requires_review = False

        if wetlands_present:
            requires_review = True
            permits.append("Section 404 Clean Water Act Permit (Army Corps of Engineers)")
            measures.append("Wetland delineation study required")
            measures.append("Avoid and minimize impacts to wetlands")

            if disturbance_acres > 0.5:
                measures.append("Wetland mitigation plan required (1:1 minimum ratio)")

        if distance_to_wetland_ft is not None and distance_to_wetland_ft < WETLAND_BUFFER_FT:
            requires_review = True
            measures.append(f"Project within {WETLAND_BUFFER_FT}ft wetland buffer zone")
            measures.append("Buffer zone impact assessment required")

        return requires_review, permits, measures

    def check_endangered_species(
        self,
        endangered_species: bool,
        species_list: Optional[list[str]] = None,
    ) -> tuple[bool, list[str], list[str]]:
        """Check Section 7 ESA requirements."""
        permits = []
        measures = []

        if endangered_species:
            permits.append("Section 7 ESA Consultation (US Fish & Wildlife Service)")
            measures.append("Biological assessment required")
            if species_list:
                for species in species_list:
                    measures.append(f"Impact assessment for {species}")
            measures.append("Implement avoidance and minimization measures")

        return endangered_species, permits, measures

    def check_historical(
        self,
        historical_site: bool,
        building_age_years: Optional[int] = None,
    ) -> tuple[bool, list[str], list[str]]:
        """Check Section 106 NHPA requirements."""
        permits = []
        measures = []
        requires_review = historical_site

        if building_age_years and building_age_years >= 50:
            requires_review = True
            measures.append("Building is 50+ years old; historical review may be required")

        if requires_review:
            permits.append("Section 106 NHPA Review (State Historic Preservation Office)")
            measures.append("Cultural resources survey may be required")
            measures.append("Consult with State Historic Preservation Officer (SHPO)")

        return requires_review, permits, measures

    def check_stormwater(
        self,
        disturbance_acres: float = 0.0,
        impervious_area_increase_sqft: float = 0.0,
    ) -> tuple[bool, list[str], list[str]]:
        """Check NPDES and SWPPP requirements."""
        permits = []
        measures = []
        required = False

        if disturbance_acres >= DISTURBANCE_THRESHOLD_ACRES:
            required = True
            permits.append("NPDES Construction General Permit")
            measures.append("Storm Water Pollution Prevention Plan (SWPPP) required")
            measures.append("Implement erosion and sediment controls during construction")

        if impervious_area_increase_sqft > 5000:
            required = True
            measures.append("Post-construction stormwater management plan required")
            measures.append("Implement low-impact development (LID) measures")

        return required, permits, measures

    def check_flood_zone(
        self,
        flood_zone: Optional[str] = None,
    ) -> tuple[bool, list[str], list[str]]:
        """Check flood zone requirements."""
        permits = []
        measures = []
        requires_review = False

        if flood_zone and flood_zone.upper() in FLOOD_ZONES_REQUIRING_REVIEW:
            requires_review = True
            permits.append("Floodplain Development Permit")
            measures.append(f"Property is in FEMA flood zone {flood_zone}")
            measures.append("Flood-resistant construction required per ASCE 24")
            measures.append("Lowest floor must be at or above Base Flood Elevation")
            if flood_zone.upper().startswith("V"):
                measures.append("Coastal high-hazard area: additional requirements apply")

        return requires_review, permits, measures

    def review(
        self,
        project_type: str = "building",
        disturbance_acres: float = 0.0,
        is_federal_funding: bool = False,
        is_federal_land: bool = False,
        wetlands_present: bool = False,
        distance_to_wetland_ft: Optional[float] = None,
        endangered_species: bool = False,
        species_list: Optional[list[str]] = None,
        historical_site: bool = False,
        building_age_years: Optional[int] = None,
        flood_zone: Optional[str] = None,
        impervious_area_increase_sqft: float = 0.0,
    ) -> EnvironmentalResult:
        """Run comprehensive environmental review."""
        category = self.determine_nepa_category(
            project_type, disturbance_acres, is_federal_funding, is_federal_land,
            wetlands_present, endangered_species, historical_site,
        )

        all_permits: list[str] = []
        all_measures: list[str] = []
        findings: dict[str, Any] = {"nepa_category": category}

        # Wetlands
        wet_req, wet_permits, wet_measures = self.check_wetlands(
            wetlands_present, distance_to_wetland_ft, disturbance_acres
        )
        all_permits.extend(wet_permits)
        all_measures.extend(wet_measures)
        findings["wetlands"] = {"requires_review": wet_req}

        # Endangered species
        esa_req, esa_permits, esa_measures = self.check_endangered_species(
            endangered_species, species_list
        )
        all_permits.extend(esa_permits)
        all_measures.extend(esa_measures)
        findings["endangered_species"] = {"requires_review": esa_req}

        # Historical
        hist_req, hist_permits, hist_measures = self.check_historical(
            historical_site, building_age_years
        )
        all_permits.extend(hist_permits)
        all_measures.extend(hist_measures)
        findings["historical"] = {"requires_review": hist_req}

        # Stormwater
        storm_req, storm_permits, storm_measures = self.check_stormwater(
            disturbance_acres, impervious_area_increase_sqft
        )
        all_permits.extend(storm_permits)
        all_measures.extend(storm_measures)
        findings["stormwater"] = {"requires_review": storm_req}

        # Flood zone
        flood_req, flood_permits, flood_measures = self.check_flood_zone(flood_zone)
        all_permits.extend(flood_permits)
        all_measures.extend(flood_measures)
        findings["flood_zone"] = {"requires_review": flood_req, "zone": flood_zone}

        # Compliance: compliant if no special triggers or if properly categorized
        is_compliant = not (wet_req or esa_req or hist_req or storm_req or flood_req) or category == "categorical_exclusion"

        return EnvironmentalResult(
            category=category,
            is_compliant=is_compliant,
            wetlands_present=wetlands_present,
            endangered_species=endangered_species,
            historical_site=historical_site,
            stormwater_required=storm_req,
            flood_zone=flood_zone,
            findings=findings,
            mitigation_measures=all_measures,
            required_permits=all_permits,
        )


SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "project_type": {"type": "string", "description": "Type of project"},
        "disturbance_acres": {"type": "number", "description": "Land disturbance in acres"},
        "is_federal_funding": {"type": "boolean"},
        "is_federal_land": {"type": "boolean"},
        "wetlands_present": {"type": "boolean"},
        "distance_to_wetland_ft": {"type": "number"},
        "endangered_species": {"type": "boolean"},
        "species_list": {"type": "array", "items": {"type": "string"}},
        "historical_site": {"type": "boolean"},
        "building_age_years": {"type": "integer"},
        "flood_zone": {"type": "string"},
        "impervious_area_increase_sqft": {"type": "number"},
    },
    "required": [],
}


async def check_environmental(
    project_type: str = "building",
    disturbance_acres: float = 0.0,
    is_federal_funding: bool = False,
    is_federal_land: bool = False,
    wetlands_present: bool = False,
    distance_to_wetland_ft: Optional[float] = None,
    endangered_species: bool = False,
    species_list: Optional[list[str]] = None,
    historical_site: bool = False,
    building_age_years: Optional[int] = None,
    flood_zone: Optional[str] = None,
    impervious_area_increase_sqft: float = 0.0,
) -> dict[str, Any]:
    """Check environmental review requirements."""
    checker = EnvironmentalChecker()
    result = checker.review(
        project_type=project_type,
        disturbance_acres=disturbance_acres,
        is_federal_funding=is_federal_funding,
        is_federal_land=is_federal_land,
        wetlands_present=wetlands_present,
        distance_to_wetland_ft=distance_to_wetland_ft,
        endangered_species=endangered_species,
        species_list=species_list,
        historical_site=historical_site,
        building_age_years=building_age_years,
        flood_zone=flood_zone,
        impervious_area_increase_sqft=impervious_area_increase_sqft,
    )

    return {
        "category": result.category,
        "is_compliant": result.is_compliant,
        "wetlands_present": result.wetlands_present,
        "endangered_species": result.endangered_species,
        "historical_site": result.historical_site,
        "stormwater_required": result.stormwater_required,
        "flood_zone": result.flood_zone,
        "findings": result.findings,
        "mitigation_measures": result.mitigation_measures,
        "required_permits": result.required_permits,
    }
