"""MCP tool handlers - delegates to backend service layer."""

from __future__ import annotations

import logging
import sys
import os
from typing import Any, Dict

# Add backend to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.claim_analyzer import ClaimAnalyzer
from app.services.patentability_engine import PatentabilityEngine
from app.services.fto_analyzer import FTOAnalyzer, ProductFeature
from app.services.landscape_mapper import LandscapeMapper, PatentEntry
from app.services.similarity_scorer import SimilarityScorer, PatentDocument
from app.services.prior_art_searcher import PriorArtSearcher, SearchQuery

logger = logging.getLogger(__name__)

RESOURCE_GUIDES = {
    "patent://guide/101": """35 USC 101 - Subject Matter Eligibility (Alice/Mayo Framework)

Step 1: Is the claim directed to a judicial exception?
- Abstract ideas (mathematical concepts, mental processes, organizing human activity)
- Laws of nature
- Natural phenomena

Step 2A (Prong 2): Does the claim integrate the exception into a practical application?
- Improvement to computer/technology functionality
- Application using a particular machine
- Transformation of a particular article
- Specific treatment or prophylaxis

Step 2B: Does the claim amount to significantly more than the exception?
- Non-conventional elements beyond well-understood, routine activity
- Ordered combination that transforms the nature of the claim
""",
    "patent://guide/102": """35 USC 102 - Novelty (Anticipation)

Requirements for anticipation (all must be met):
1. Single prior art reference
2. Every element of the claim must be found in that reference
3. Disclosure can be explicit or inherent
4. Arrangement must be same as claimed (unless inherent)

Key dates:
- Effective filing date of the claimed invention
- Prior art must be before this date
- Exceptions: 102(b) grace period for own disclosures
""",
    "patent://guide/103": """35 USC 103 - Non-Obviousness (Graham v. John Deere)

Four Graham factors:
1. Scope and content of the prior art
2. Differences between prior art and the claims at issue
3. Level of ordinary skill in the pertinent art
4. Secondary considerations (objective indicia)

KSR Rationales for combining references:
- Combining prior art elements according to known methods
- Simple substitution of known elements
- Use of known technique with predictable results
- Applying known technique to known device
- Obvious to try (finite identified solutions)
- Design incentives or market forces
- Teaching/suggestion/motivation (TSM)

Secondary considerations supporting non-obviousness:
- Commercial success
- Long-felt but unsolved need
- Failure of others
- Teaching away
- Unexpected results
- Copying
- Licensing
""",
    "patent://guide/fto": """Freedom-to-Operate (FTO) Analysis Guide

1. Claim Chart Construction:
   - Map each product feature to patent claim elements
   - Identify literal matches and potential DOE matches

2. Literal Infringement Analysis:
   - Product must meet EVERY limitation of at least one claim
   - Under "comprising" claims, additional features don't avoid infringement

3. Doctrine of Equivalents (DOE):
   - Function-Way-Result test for each unmatched element
   - Same function, substantially same way, substantially same result
   - Limited by prosecution history estoppel

4. Risk Classification:
   - HIGH: Literal infringement likely
   - MEDIUM: Possible under DOE
   - LOW: Design-around possible
   - CLEAR: No meaningful overlap
""",
}


class PatentSearchHandlers:
    """Handles MCP tool calls by delegating to service layer."""

    def __init__(self):
        self.claim_analyzer = ClaimAnalyzer()
        self.patentability_engine = PatentabilityEngine()
        self.fto_analyzer = FTOAnalyzer()
        self.landscape_mapper = LandscapeMapper()
        self.similarity_scorer = SimilarityScorer()

    async def handle_tool_call(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        handlers = {
            "search_prior_art": self._handle_search,
            "parse_patent_claims": self._handle_parse_claims,
            "analyze_patentability": self._handle_patentability,
            "analyze_fto": self._handle_fto,
            "build_landscape": self._handle_landscape,
            "find_design_around": self._handle_design_around,
            "compute_similarity": self._handle_similarity,
        }

        handler = handlers.get(tool_name)
        if not handler:
            return {"status": "error", "message": f"Unknown tool: {tool_name}"}

        try:
            return await handler(arguments)
        except Exception as exc:
            logger.error("Tool %s error: %s", tool_name, exc)
            return {"status": "error", "message": str(exc)}

    async def _handle_search(self, args: Dict[str, Any]) -> Dict[str, Any]:
        searcher = PriorArtSearcher()
        try:
            query = SearchQuery(
                invention_description=args.get("invention_description", ""),
                keywords=args.get("keywords", []),
                cpc_codes=args.get("cpc_codes", []),
                strategy=args.get("strategy", "combined"),
                max_results=args.get("max_results", 20),
            )
            results = await searcher.search(query)
            return {
                "status": "success",
                "count": len(results),
                "results": [
                    {
                        "patent_number": r.patent_number,
                        "title": r.title,
                        "relevance_score": round(r.relevance_score, 4),
                    }
                    for r in results[:20]
                ],
            }
        finally:
            await searcher.close()

    async def _handle_parse_claims(self, args: Dict[str, Any]) -> Dict[str, Any]:
        claims_text = args.get("claims_text", "")
        parsed = self.claim_analyzer.parse_claims_text(claims_text)
        return {
            "status": "success",
            "total_claims": len(parsed),
            "claims": [
                {
                    "number": c.claim_number,
                    "type": c.claim_type,
                    "limitations": c.limitation_count,
                    "scope": round(c.scope_breadth, 3),
                }
                for c in parsed
            ],
        }

    async def _handle_patentability(self, args: Dict[str, Any]) -> Dict[str, Any]:
        claims_text = args.get("claims_text", "")
        refs = args.get("prior_art_references", [])
        analysis_type = args.get("analysis_type", "full")

        parsed = self.claim_analyzer.parse_claims_text(claims_text)
        if not parsed:
            return {"status": "error", "message": "No claims could be parsed"}

        result = await self.patentability_engine.full_analysis(
            claims=parsed,
            prior_art_refs=refs,
            invention_context=claims_text[:1000],
        )
        return {"status": "success", **result}

    async def _handle_fto(self, args: Dict[str, Any]) -> Dict[str, Any]:
        claims_text = args.get("claims_text", "")
        features_raw = args.get("product_features", [])
        patent_number = args.get("patent_number", "")

        parsed = self.claim_analyzer.parse_claims_text(claims_text)
        features = [
            ProductFeature(
                id=str(i),
                name=f.get("name", ""),
                description=f.get("description", ""),
                technical_details=f.get("technical_details", ""),
            )
            for i, f in enumerate(features_raw)
        ]

        result = await self.fto_analyzer.analyze(features, parsed, patent_number)
        return {
            "status": "success",
            "overall_risk": result.overall_risk.value,
            "charts": len(result.claim_charts),
            "recommendations": result.recommendations,
        }

    async def _handle_landscape(self, args: Dict[str, Any]) -> Dict[str, Any]:
        tech_area = args.get("technology_area", "")
        patents_raw = args.get("patents", [])

        entries = [
            PatentEntry(
                patent_number=p.get("patent_number", ""),
                title=p.get("title", ""),
                assignee=p.get("assignee", ""),
                cpc_codes=p.get("cpc_codes", []),
                jurisdiction=p.get("jurisdiction", ""),
            )
            for p in patents_raw
        ]

        result = await self.landscape_mapper.analyze(entries, tech_area)
        return {
            "status": "success",
            "total_patents": result.total_patents,
            "top_assignees": len(result.top_assignees),
            "white_spaces": len(result.white_spaces),
        }

    async def _handle_design_around(self, args: Dict[str, Any]) -> Dict[str, Any]:
        claims_text = args.get("claims_text", "")
        parsed = self.claim_analyzer.parse_claims_text(claims_text)

        strategies = []
        for claim in parsed:
            if claim.is_independent:
                strategies.append({
                    "claim_number": claim.claim_number,
                    "limitations": claim.limitation_count,
                    "scope": round(claim.scope_breadth, 3),
                    "suggestion": "Analyze each limitation for design-around opportunities",
                })
        return {"status": "success", "strategies": strategies}

    async def _handle_similarity(self, args: Dict[str, Any]) -> Dict[str, Any]:
        source_text = args.get("source_text", "")
        target_texts = args.get("target_texts", [])

        source = PatentDocument(patent_number="source", abstract=source_text)
        targets = [
            PatentDocument(patent_number=f"target_{i}", abstract=t)
            for i, t in enumerate(target_texts)
        ]

        results = await self.similarity_scorer.score_batch(source, targets)
        return {
            "status": "success",
            "scores": [
                {
                    "target": r.target_patent,
                    "hybrid_score": round(r.hybrid_score, 4),
                    "semantic_score": round(r.semantic_score, 4),
                }
                for r in results
            ],
        }

    def get_resource_content(self, uri: str) -> str:
        return RESOURCE_GUIDES.get(uri, f"Resource not found: {uri}")
