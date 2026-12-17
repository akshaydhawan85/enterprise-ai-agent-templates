"""MCP tool call handlers for the ESG Reporting Agent.

Dispatches tool calls to the backend service implementations.
"""

from __future__ import annotations

import sys
import os
from typing import Any

# Add backend to path so we can import services
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.carbon_calculator import CarbonCalculator
from app.services.materiality_engine import MaterialityEngine
from app.services.framework_mapper import FrameworkMapper
from app.services.gap_analyzer import GapAnalyzer
from app.services.target_tracker import TargetTracker
from app.services.narrative_generator import NarrativeGenerator
from app.tools.benchmark_peers import benchmark_peers_handler
from app.tools.score_esg import score_esg_handler


class ESGToolHandlers:
    """Handles MCP tool calls by dispatching to ESG service implementations."""

    def __init__(self):
        self.calculator = CarbonCalculator()
        self.materiality_engine = MaterialityEngine()
        self.framework_mapper = FrameworkMapper()
        self.gap_analyzer = GapAnalyzer()
        self.target_tracker = TargetTracker()
        self.narrative_generator = NarrativeGenerator()

    async def handle_tool_call(self, tool_name: str, arguments: dict[str, Any]) -> Any:
        """Dispatch a tool call to the appropriate handler."""
        dispatch = {
            "calculate_emissions": self._handle_calculate_emissions,
            "assess_materiality": self._handle_assess_materiality,
            "map_frameworks": self._handle_map_frameworks,
            "identify_gaps": self._handle_identify_gaps,
            "track_targets": self._handle_track_targets,
            "generate_narrative": self._handle_generate_narrative,
            "benchmark_peers": self._handle_benchmark_peers,
            "score_esg": self._handle_score_esg,
        }

        handler = dispatch.get(tool_name)
        if handler is None:
            raise ValueError(f"Unknown tool: {tool_name}")
        return await handler(arguments)

    async def _handle_calculate_emissions(self, args: dict[str, Any]) -> dict[str, Any]:
        scope = args["scope"]
        activities = args["activities"]

        if scope == "scope_1":
            result = self.calculator.calculate_scope_1(activities)
        elif scope == "scope_2":
            result = self.calculator.calculate_scope_2(activities)
        elif scope == "scope_3":
            result = self.calculator.calculate_scope_3(activities)
        else:
            raise ValueError(f"Invalid scope: {scope}")

        return {
            "scope": result.scope,
            "total_co2e_tonnes": result.total_co2e_tonnes,
            "breakdown": [
                {"source": b.source, "co2e_tonnes": b.co2e_tonnes, "details": b.details}
                for b in result.breakdown
            ],
            "methodology": result.methodology,
        }

    async def _handle_assess_materiality(self, args: dict[str, Any]) -> dict[str, Any]:
        engine = MaterialityEngine(threshold=args.get("threshold", 5.0))
        result = engine.run_assessment(args["topics"])
        return {
            "total_topics": result.total_topics,
            "material_count": len(result.material_topics),
            "material_topics": [
                {"topic": t.topic_name, "impact": t.impact_score, "financial": t.financial_score, "combined": t.combined_score}
                for t in result.material_topics
            ],
            "non_material_topics": [
                {"topic": t.topic_name, "impact": t.impact_score, "financial": t.financial_score}
                for t in result.non_material_topics
            ],
        }

    async def _handle_map_frameworks(self, args: dict[str, Any]) -> dict[str, Any]:
        metrics = args["metrics"]
        framework = args["framework"]
        industry = args.get("industry")

        if framework == "all":
            results = self.framework_mapper.map_all_frameworks(metrics, industry)
            return {fw: {"coverage_pct": c.coverage_pct, "covered": c.covered, "missing": c.missing} for fw, c in results.items()}
        else:
            cov = self.framework_mapper.map_metrics_to_framework(metrics, framework, industry)
            return {"framework": cov.framework, "coverage_pct": cov.coverage_pct, "covered": cov.covered, "missing": cov.missing}

    async def _handle_identify_gaps(self, args: dict[str, Any]) -> dict[str, Any]:
        result = self.gap_analyzer.analyze_framework_gaps(
            args["framework"], args["available_metrics"], industry=args.get("industry"),
        )
        return {
            "coverage_pct": result.coverage_pct,
            "readiness": result.overall_readiness,
            "critical_gaps": [{"id": g.disclosure_id, "name": g.disclosure_name} for g in result.critical_gaps],
            "total_gaps": result.missing_count,
        }

    async def _handle_track_targets(self, args: dict[str, Any]) -> dict[str, Any]:
        portfolio = self.target_tracker.analyze_portfolio(args["targets"])
        return {
            "total": portfolio.total_targets,
            "on_track": portfolio.on_track_count,
            "at_risk": portfolio.at_risk_count,
            "off_track": portfolio.off_track_count,
            "overall_progress_pct": portfolio.overall_progress_pct,
        }

    async def _handle_generate_narrative(self, args: dict[str, Any]) -> dict[str, Any]:
        result = await self.narrative_generator.generate_narrative(
            framework=args["framework"],
            disclosure_id=args["disclosure_id"],
            disclosure_name=args["disclosure_name"],
            data=args["data"],
            organization_context=args.get("organization_context"),
        )
        return result

    async def _handle_benchmark_peers(self, args: dict[str, Any]) -> dict[str, Any]:
        return await benchmark_peers_handler(args)

    async def _handle_score_esg(self, args: dict[str, Any]) -> dict[str, Any]:
        return await score_esg_handler(args)
