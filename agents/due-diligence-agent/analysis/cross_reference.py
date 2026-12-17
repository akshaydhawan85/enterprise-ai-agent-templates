"""
Cross-document finding correlation.

Detects inconsistencies and gaps across different document types:
- Contract obligations vs. financial accruals
- Disclosed litigation vs. financial reserves
- IP schedules vs. assignment agreements
- Insurance coverage vs. identified risks
- Employment obligations vs. budget provisions
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

import boto3
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.deal_isolation import DealIsolationContext
from config import settings
from models.schemas import (
    Document,
    Finding,
    FindingSeverity,
    FindingStatus,
    RedFlagCategory,
)
from pipeline.embeddings import EmbeddingService
from model_gateway import create_client

logger = structlog.get_logger()


@dataclass
class CrossReference:
    """A cross-reference finding linking multiple documents."""
    title: str
    description: str
    relationship: str  # contradicts, unsupported, gap, inconsistent, confirms
    severity: FindingSeverity
    source_findings: list[str]  # finding IDs that are cross-referenced
    evidence_pairs: list[dict]
    # [{"document_a": {"id", "filename", "page", "quote"},
    #   "document_b": {"id", "filename", "page", "quote"},
    #   "inconsistency": "description of the discrepancy"}]
    financial_impact_low: float | None = None
    financial_impact_high: float | None = None
    recommended_action: str = ""


# Cross-reference check definitions
CROSS_REFERENCE_CHECKS = [
    {
        "name": "contract_vs_financial",
        "description": "Contract obligations not reflected in financial statements",
        "doc_type_a": "contract",
        "doc_type_b": "financial_statement",
        "search_queries_a": [
            "payment obligation",
            "annual fee",
            "royalty payment",
            "milestone payment",
            "earn-out",
            "indemnification cap",
            "liability reserve",
        ],
        "search_queries_b": [
            "accrued liabilities",
            "contingent liabilities",
            "accounts payable",
            "notes to financial statements",
            "commitments and contingencies",
        ],
        "prompt": """Compare the contractual obligations found in Document Set A (contracts)
with the financial provisions in Document Set B (financial statements).

Identify:
1. Contract obligations with no corresponding financial accrual or reserve
2. Financial reserves that don't match contract terms (over or under-reserved)
3. Payment schedules in contracts not reflected in cash flow projections
4. Earn-out or milestone obligations not disclosed in contingent liabilities""",
    },
    {
        "name": "litigation_vs_reserves",
        "description": "Disclosed litigation vs. financial reserves for legal matters",
        "doc_type_a": "litigation",
        "doc_type_b": "financial_statement",
        "search_queries_a": [
            "pending litigation",
            "claims filed",
            "settlement demand",
            "damages sought",
            "arbitration pending",
        ],
        "search_queries_b": [
            "legal reserve",
            "litigation reserve",
            "contingent liability",
            "legal accrual",
            "probable loss",
        ],
        "prompt": """Compare disclosed litigation matters (Document Set A) with financial
reserves for legal matters (Document Set B).

Identify:
1. Litigation matters with no corresponding reserve
2. Reserves that appear insufficient based on claim amounts
3. Settlements reached but not reflected in financials
4. Material litigation disclosed in one place but not another""",
    },
    {
        "name": "ip_schedule_vs_assignments",
        "description": "IP schedules vs. actual assignment documentation",
        "doc_type_a": None,  # search across all docs
        "doc_type_b": None,
        "search_queries_a": [
            "intellectual property schedule",
            "patent list",
            "trademark list",
            "IP owned",
            "technology assets",
        ],
        "search_queries_b": [
            "invention assignment",
            "IP assignment agreement",
            "work for hire",
            "copyright assignment",
            "patent assignment",
        ],
        "prompt": """Compare IP schedules (Document Set A) with actual assignment
documentation (Document Set B).

Identify:
1. IP listed in schedules without corresponding assignment documentation
2. Key inventions or patents without clear chain of title
3. Employee or contractor contributions without assignment agreements
4. Licensed IP listed as owned or vice versa""",
    },
    {
        "name": "insurance_vs_risks",
        "description": "Insurance coverage vs. identified risk exposures",
        "doc_type_a": "insurance_policy",
        "doc_type_b": None,
        "search_queries_a": [
            "coverage limit",
            "policy coverage",
            "insurance declaration",
            "coverage type",
            "deductible",
        ],
        "search_queries_b": [
            "risk factor",
            "material risk",
            "exposure",
            "product liability",
            "professional liability",
            "cyber risk",
        ],
        "prompt": """Compare insurance coverage (Document Set A) with identified risk
exposures across all documents (Document Set B).

Identify:
1. Material risks with no insurance coverage
2. Coverage limits that appear insufficient for the exposure
3. Policies expiring before or around closing with no renewal confirmation
4. Gaps between the types of claims made and coverage available""",
    },
    {
        "name": "employment_vs_disclosures",
        "description": "Employment agreements vs. disclosed obligations",
        "doc_type_a": "employment_agreement",
        "doc_type_b": "financial_statement",
        "search_queries_a": [
            "severance payment",
            "change of control bonus",
            "retention bonus",
            "golden parachute",
            "acceleration of vesting",
        ],
        "search_queries_b": [
            "compensation expense",
            "severance accrual",
            "stock compensation",
            "bonus accrual",
            "employment related liability",
        ],
        "prompt": """Compare employment agreement obligations (Document Set A) with
financial disclosures (Document Set B).

Identify:
1. Change-of-control payments not disclosed or reserved in financials
2. Aggregate severance exposure not reflected in deal model
3. Stock option acceleration costs not quantified
4. Retention agreements not budgeted""",
    },
]


class CrossReferenceEngine:
    """Cross-references findings and documents to detect inconsistencies."""

    def __init__(
        self,
        db: AsyncSession,
        embedding_service: EmbeddingService,
        bedrock_client=None,
        model_id: str | None = None,
    ):
        self.db = db
        self.embedding_service = embedding_service
        self.bedrock = bedrock_client or create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", region_name=settings.aws_region))
        self.model_id = model_id or settings.bedrock_model_id

    async def run_all_checks(
        self,
        deal_context: DealIsolationContext,
    ) -> list[CrossReference]:
        """Run all cross-reference checks for a deal."""
        all_cross_refs: list[CrossReference] = []

        for check in CROSS_REFERENCE_CHECKS:
            logger.info(
                "running_cross_reference_check",
                check_name=check["name"],
                deal_room_id=deal_context.deal_room_id,
            )

            refs = await self._run_check(check, deal_context)
            all_cross_refs.extend(refs)

            logger.info(
                "cross_reference_check_complete",
                check_name=check["name"],
                findings=len(refs),
            )

        # Also cross-reference existing findings with each other
        finding_refs = await self._cross_reference_findings(deal_context)
        all_cross_refs.extend(finding_refs)

        return all_cross_refs

    async def _run_check(
        self,
        check: dict,
        deal_context: DealIsolationContext,
    ) -> list[CrossReference]:
        """Run a single cross-reference check."""
        # Gather evidence from document set A
        set_a_results = []
        for query in check["search_queries_a"]:
            results = await self.embedding_service.search_hybrid(
                query=query,
                deal_context=deal_context,
                doc_type=check.get("doc_type_a"),
                top_k=8,
            )
            set_a_results.extend(results)

        # Gather evidence from document set B
        set_b_results = []
        for query in check["search_queries_b"]:
            results = await self.embedding_service.search_hybrid(
                query=query,
                deal_context=deal_context,
                doc_type=check.get("doc_type_b"),
                top_k=8,
            )
            set_b_results.extend(results)

        if not set_a_results or not set_b_results:
            return []

        # Deduplicate
        set_a_results = self._deduplicate_results(set_a_results)
        set_b_results = self._deduplicate_results(set_b_results)

        # Analyze for cross-reference issues
        context_a = "\n\n---\n\n".join(
            f"[{r.filename} | Page {r.page_start} | Chunk: {r.chunk_id}]\n{r.content}"
            for r in set_a_results[:10]
        )
        context_b = "\n\n---\n\n".join(
            f"[{r.filename} | Page {r.page_start} | Chunk: {r.chunk_id}]\n{r.content}"
            for r in set_b_results[:10]
        )

        return await self._analyze_cross_reference(
            check["name"], check["prompt"], context_a, context_b,
            set_a_results, set_b_results
        )

    async def _analyze_cross_reference(
        self,
        check_name: str,
        analysis_prompt: str,
        context_a: str,
        context_b: str,
        results_a: list,
        results_b: list,
    ) -> list[CrossReference]:
        """Use LLM to analyze cross-reference between two document sets."""
        user_message = f"""Perform a cross-reference analysis between two document sets.

{analysis_prompt}

DOCUMENT SET A:
---
{context_a}
---

DOCUMENT SET B:
---
{context_b}
---

Return JSON:
{{
  "cross_references": [
    {{
      "title": "Short title of the inconsistency or gap",
      "description": "Detailed explanation of the cross-reference finding",
      "relationship": "contradicts",
      "severity": "high",
      "evidence_pairs": [
        {{
          "document_a": {{
            "filename": "Contract_ABC.pdf",
            "page": 15,
            "quote": "Exact quote from document A"
          }},
          "document_b": {{
            "filename": "Financial_Statements_2024.pdf",
            "page": 42,
            "quote": "Exact quote from document B"
          }},
          "inconsistency": "Contract specifies $5M annual obligation but financials show no corresponding accrual"
        }}
      ],
      "financial_impact_low": 1000000,
      "financial_impact_high": 5000000,
      "recommended_action": "Request management explanation and updated financial schedules"
    }}
  ]
}}

Relationship types: contradicts, unsupported, gap, inconsistent, confirms.
Only report findings where there is a genuine discrepancy or gap supported by evidence from both sets.
If no cross-reference issues are found, return {{"cross_references": []}}."""

        system_prompt = """You are a senior M&A analyst performing cross-reference checks during due diligence.
Your job is to find inconsistencies, gaps, and contradictions across document sets. Be precise and cite
exact evidence from both document sets. Only flag genuine issues, not stylistic differences. Return valid JSON."""

        response = self.bedrock.converse(
            modelId=self.model_id,
            messages=[{"role": "user", "content": [{"text": user_message}]}],
            system=[{"text": system_prompt}],
            inferenceConfig={"maxTokens": 4096, "temperature": 0.2},
        )

        response_text = response["output"]["message"]["content"][0]["text"]

        try:
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0]
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0]
            data = json.loads(response_text)
        except json.JSONDecodeError:
            logger.warning("cross_reference_json_parse_failed", check=check_name)
            return []

        severity_map = {
            "critical": FindingSeverity.CRITICAL,
            "high": FindingSeverity.HIGH,
            "medium": FindingSeverity.MEDIUM,
            "low": FindingSeverity.LOW,
        }

        refs: list[CrossReference] = []
        for cr_data in data.get("cross_references", []):
            refs.append(
                CrossReference(
                    title=cr_data.get("title", ""),
                    description=cr_data.get("description", ""),
                    relationship=cr_data.get("relationship", "inconsistent"),
                    severity=severity_map.get(
                        cr_data.get("severity", "medium").lower(),
                        FindingSeverity.MEDIUM,
                    ),
                    source_findings=[],
                    evidence_pairs=cr_data.get("evidence_pairs", []),
                    financial_impact_low=cr_data.get("financial_impact_low"),
                    financial_impact_high=cr_data.get("financial_impact_high"),
                    recommended_action=cr_data.get("recommended_action", ""),
                )
            )

        return refs

    async def _cross_reference_findings(
        self,
        deal_context: DealIsolationContext,
    ) -> list[CrossReference]:
        """Cross-reference existing findings with each other to find related issues."""
        result = await self.db.execute(
            select(Finding).where(
                Finding.deal_room_id == deal_context.deal_room_id,
                Finding.status != FindingStatus.REJECTED,
            )
        )
        findings = list(result.scalars())

        if len(findings) < 2:
            return []

        # Build a summary of all findings for cross-reference
        findings_summary = "\n".join(
            f"- [{f.id[:8]}] ({f.category.value}) {f.severity.value}: {f.title}\n"
            f"  Description: {f.description[:200]}\n"
            f"  Citations: {json.dumps(f.citations[:2])}"
            for f in findings
        )

        user_message = f"""Review these due diligence findings and identify any cross-references,
connections, or compounding risks between them:

{findings_summary}

Return JSON:
{{
  "cross_references": [
    {{
      "title": "Related finding connection",
      "description": "How these findings are connected",
      "relationship": "contradicts",
      "severity": "high",
      "source_finding_ids": ["id1", "id2"],
      "recommended_action": "What to do about this connection"
    }}
  ]
}}

Focus on: findings that contradict each other, findings that compound risk when combined,
findings where one mitigates another, and patterns across categories."""

        response = self.bedrock.converse(
            modelId=self.model_id,
            messages=[{"role": "user", "content": [{"text": user_message}]}],
            system=[{"text": "You are an M&A analyst. Identify connections between findings. Return valid JSON."}],
            inferenceConfig={"maxTokens": 2048, "temperature": 0.2},
        )

        response_text = response["output"]["message"]["content"][0]["text"]

        try:
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0]
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0]
            data = json.loads(response_text)
        except json.JSONDecodeError:
            return []

        severity_map = {
            "critical": FindingSeverity.CRITICAL,
            "high": FindingSeverity.HIGH,
            "medium": FindingSeverity.MEDIUM,
            "low": FindingSeverity.LOW,
        }

        refs = []
        for cr_data in data.get("cross_references", []):
            refs.append(
                CrossReference(
                    title=cr_data.get("title", ""),
                    description=cr_data.get("description", ""),
                    relationship=cr_data.get("relationship", "related"),
                    severity=severity_map.get(
                        cr_data.get("severity", "medium").lower(),
                        FindingSeverity.MEDIUM,
                    ),
                    source_findings=cr_data.get("source_finding_ids", []),
                    evidence_pairs=[],
                    recommended_action=cr_data.get("recommended_action", ""),
                )
            )

        return refs

    def _deduplicate_results(self, results: list) -> list:
        """Deduplicate search results by chunk_id."""
        seen = set()
        deduped = []
        for r in results:
            if r.chunk_id not in seen:
                seen.add(r.chunk_id)
                deduped.append(r)
        return deduped

    async def create_findings_from_cross_refs(
        self,
        cross_refs: list[CrossReference],
        deal_context: DealIsolationContext,
    ) -> list[Finding]:
        """Convert cross-reference findings into draft findings."""
        findings: list[Finding] = []

        for ref in cross_refs:
            citations = []
            for pair in ref.evidence_pairs:
                for side in ["document_a", "document_b"]:
                    doc_info = pair.get(side, {})
                    if doc_info.get("quote"):
                        citations.append({
                            "document_id": doc_info.get("id", ""),
                            "filename": doc_info.get("filename", ""),
                            "page": doc_info.get("page", 0),
                            "exact_quote": doc_info.get("quote", ""),
                            "chunk_id": "",
                        })

            finding = Finding(
                deal_room_id=deal_context.deal_room_id,
                title=f"[Cross-Ref] {ref.title}",
                description=ref.description,
                category=RedFlagCategory.GUARANTEE_INDEMNITY,
                severity=ref.severity,
                status=FindingStatus.DRAFT,
                current_version=1,
                citations=citations,
                cross_references=[
                    {"related_finding_id": fid, "relationship": ref.relationship}
                    for fid in ref.source_findings
                ],
                financial_impact_low=ref.financial_impact_low,
                financial_impact_high=ref.financial_impact_high,
                recommended_action=ref.recommended_action,
                created_by="agent",
            )
            self.db.add(finding)
            findings.append(finding)

        await self.db.commit()
        for finding in findings:
            await self.db.refresh(finding)

        return findings
