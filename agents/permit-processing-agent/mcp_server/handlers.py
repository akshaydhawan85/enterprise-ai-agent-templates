"""MCP tool handlers that delegate to backend services."""

from __future__ import annotations

import sys
import os
from typing import Any

# Add backend to path so we can import services
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.intake_processor import IntakeProcessor
from app.services.zoning_checker import ZoningChecker
from app.services.code_reviewer import CodeReviewer
from app.services.fee_calculator import FeeCalculator
from app.services.inspection_scheduler import InspectionScheduler
from app.services.timeline_estimator import TimelineEstimator
from app.tools.check_environmental import EnvironmentalChecker
from app.models import (
    BuildingSubtype,
    ConstructionType,
    OccupancyGroup,
    PermitType,
    ReviewDiscipline,
    ZoningDistrict,
)


class PermitToolHandlers:
    """Dispatches MCP tool calls to service layer implementations."""

    def __init__(self):
        self.intake = IntakeProcessor()
        self.zoning = ZoningChecker()
        self.code = CodeReviewer()
        self.fees = FeeCalculator()
        self.inspections = InspectionScheduler()
        self.timeline = TimelineEstimator()
        self.environmental = EnvironmentalChecker()

    async def dispatch(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Dispatch a tool call to the appropriate handler."""
        handler_map = {
            "check_completeness": self._check_completeness,
            "check_zoning": self._check_zoning,
            "review_building_code": self._review_building_code,
            "calculate_fees": self._calculate_fees,
            "route_review": self._route_review,
            "schedule_inspection": self._schedule_inspection,
            "estimate_timeline": self._estimate_timeline,
            "check_environmental": self._check_environmental,
        }

        handler = handler_map.get(tool_name)
        if not handler:
            raise ValueError(f"Unknown tool: {tool_name}")

        return await handler(arguments)

    async def _check_completeness(self, args: dict[str, Any]) -> dict[str, Any]:
        pt = PermitType(args["permit_type"])
        bs = BuildingSubtype(args["building_subtype"]) if args.get("building_subtype") else None
        result = self.intake.check_completeness(pt, bs, args.get("submitted_documents"))
        return {
            "is_complete": result.is_complete,
            "completeness_score": result.completeness_score,
            "missing_documents": result.missing_documents,
            "required_documents": result.required_documents,
            "notes": result.notes,
        }

    async def _check_zoning(self, args: dict[str, Any]) -> dict[str, Any]:
        zd = ZoningDistrict(args["zoning_district"])
        result = self.zoning.check_compliance(
            zoning_district=zd,
            proposed_use=args["proposed_use"],
            front_setback_ft=args.get("front_setback_ft"),
            side_setback_ft=args.get("side_setback_ft"),
            rear_setback_ft=args.get("rear_setback_ft"),
            building_height_ft=args.get("building_height_ft"),
            far=args.get("far"),
            lot_coverage_pct=args.get("lot_coverage_pct"),
            parking_spaces=args.get("parking_spaces"),
            number_of_units=args.get("number_of_units"),
            building_area_sqft=args.get("building_area_sqft"),
        )
        return {
            "is_compliant": result.is_compliant,
            "use_permitted": result.use_permitted,
            "use_type": result.use_type,
            "setback_compliant": result.setback_compliant,
            "height_compliant": result.height_compliant,
            "far_compliant": result.far_compliant,
            "lot_coverage_compliant": result.lot_coverage_compliant,
            "parking_compliant": result.parking_compliant,
            "variance_required": result.variance_required,
            "variance_items": result.variance_items,
        }

    async def _review_building_code(self, args: dict[str, Any]) -> dict[str, Any]:
        occ = OccupancyGroup(args["occupancy_group"]) if args.get("occupancy_group") else None
        ct = ConstructionType(args["construction_type"]) if args.get("construction_type") else None
        result = self.code.review(
            occupancy_group=occ,
            construction_type=ct,
            proposed_area_sqft=args.get("proposed_area_sqft"),
            proposed_stories=args.get("proposed_stories"),
            has_sprinklers=args.get("has_sprinklers", False),
            use_type=args.get("use_type", "business"),
            floor_area_sqft=args.get("floor_area_sqft"),
            number_of_exits=args.get("number_of_exits", 2),
            climate_zone=args.get("climate_zone", 4),
        )
        return {
            "is_compliant": result.is_compliant,
            "issues": result.issues,
            "code_references": result.code_references,
        }

    async def _calculate_fees(self, args: dict[str, Any]) -> dict[str, Any]:
        pt = PermitType(args["permit_type"])
        result = self.fees.calculate(
            permit_type=pt,
            project_valuation=args.get("project_valuation", 0),
            is_government=args.get("is_government", False),
            is_affordable_housing=args.get("is_affordable_housing", False),
            is_solar=args.get("is_solar", False),
        )
        return {
            "total_fees": result.total_fees,
            "building_permit_fee": result.building_permit_fee,
            "plan_check_fee": result.plan_check_fee,
            "technology_surcharge": result.technology_surcharge,
            "is_waived": result.is_waived,
            "waiver_reason": result.waiver_reason,
        }

    async def _route_review(self, args: dict[str, Any]) -> dict[str, Any]:
        pt = PermitType(args["permit_type"])
        bs = BuildingSubtype(args["building_subtype"]) if args.get("building_subtype") else None
        result = self.intake.route_review(
            pt, bs, args.get("is_otc", False), args.get("project_valuation", 0)
        )
        return {
            "disciplines": [d.value for d in result.disciplines],
            "notes": result.notes,
        }

    async def _schedule_inspection(self, args: dict[str, Any]) -> dict[str, Any]:
        from datetime import date
        pt = PermitType(args["permit_type"])
        insp_id = args.get("inspector_id", "default")
        sd = date.fromisoformat(args["start_date"]) if args.get("start_date") else None
        result = self.inspections.schedule_all_inspections(pt, insp_id, sd)
        return {
            "scheduled": [
                {"type": s.inspection_type.value, "date": s.scheduled_date.isoformat(), "slot": s.time_slot}
                for s in result.scheduled
            ],
            "unable_to_schedule": [u.value for u in result.unable_to_schedule],
        }

    async def _estimate_timeline(self, args: dict[str, Any]) -> dict[str, Any]:
        pt = PermitType(args["permit_type"])
        bs = BuildingSubtype(args["building_subtype"]) if args.get("building_subtype") else None
        disc = [ReviewDiscipline(d) for d in args.get("disciplines", [])]
        result = self.timeline.estimate(
            permit_type=pt, building_subtype=bs,
            project_valuation=args.get("project_valuation", 0),
            building_area_sqft=args.get("building_area_sqft"),
            number_of_stories=args.get("number_of_stories"),
            disciplines=disc,
            current_workload_pct=args.get("current_workload_pct", 50),
        )
        return {
            "total_business_days": result.total_business_days,
            "complexity_score": result.complexity_score,
            "within_sla": result.within_sla,
            "breakdown": {
                "intake": result.intake_days,
                "plan_review": result.plan_review_days,
                "corrections": result.correction_days,
                "approval": result.approval_days,
            },
        }

    async def _check_environmental(self, args: dict[str, Any]) -> dict[str, Any]:
        result = self.environmental.review(
            project_type=args.get("project_type", "building"),
            disturbance_acres=args.get("disturbance_acres", 0),
            is_federal_funding=args.get("is_federal_funding", False),
            is_federal_land=args.get("is_federal_land", False),
            wetlands_present=args.get("wetlands_present", False),
            endangered_species=args.get("endangered_species", False),
            historical_site=args.get("historical_site", False),
            flood_zone=args.get("flood_zone"),
        )
        return {
            "category": result.category,
            "is_compliant": result.is_compliant,
            "wetlands_present": result.wetlands_present,
            "endangered_species": result.endangered_species,
            "stormwater_required": result.stormwater_required,
            "mitigation_measures": result.mitigation_measures,
            "required_permits": result.required_permits,
        }
