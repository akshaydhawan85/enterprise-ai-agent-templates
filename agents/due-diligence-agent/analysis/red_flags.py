"""
Red flag detection across 12 risk categories.

Scans documents for potential deal risks using:
- Category-specific detection prompts
- Severity scoring (critical, high, medium, low)
- Source citation for every flag
- Configurable thresholds per deal type
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Optional

import boto3
import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from auth.deal_isolation import DealIsolationContext
from config import settings
from models.schemas import (
    Finding,
    FindingSeverity,
    FindingStatus,
    RedFlagCategory,
)
from pipeline.embeddings import EmbeddingService
from model_gateway import create_client

logger = structlog.get_logger()


@dataclass
class RedFlag:
    """A detected red flag with full citation chain."""
    category: RedFlagCategory
    title: str
    description: str
    severity: FindingSeverity
    evidence: list[dict]  # [{"document_id", "filename", "page", "exact_quote", "chunk_id"}]
    financial_impact_low: float | None = None
    financial_impact_high: float | None = None
    recommended_action: str = ""
    confidence: float = 0.0


# Category-specific detection configurations
RED_FLAG_CATEGORIES: dict[RedFlagCategory, dict] = {
    RedFlagCategory.CHANGE_OF_CONTROL: {
        "search_queries": [
            "change of control provision",
            "ownership transfer restriction",
            "assignment upon change of control",
            "consent required for acquisition",
            "anti-assignment clause",
        ],
        "detection_prompt": """Identify change-of-control provisions that could:
- Require third-party consent for the transaction
- Trigger termination rights upon change of ownership
- Impose penalties or acceleration upon change of control
- Restrict assignment of the contract post-acquisition
Rate severity: CRITICAL if the contract is material (>$1M annual value or key customer/supplier)
and consent may not be obtainable. HIGH if consent is required but likely obtainable.""",
    },
    RedFlagCategory.MAC_CLAUSE: {
        "search_queries": [
            "material adverse change",
            "material adverse effect",
            "MAE definition",
            "MAC clause exceptions",
            "material adverse event",
        ],
        "detection_prompt": """Identify Material Adverse Change/Effect clauses and assess:
- How broadly or narrowly the MAC is defined
- What carve-outs/exceptions exist (market conditions, industry changes, etc.)
- Whether the MAC definition favors buyer or seller
- Any unusual terms that deviate from market standards
Rate severity: HIGH if MAC definition is unusually broad (favoring one party) or
if standard carve-outs are missing.""",
    },
    RedFlagCategory.IP_ASSIGNMENT_GAP: {
        "search_queries": [
            "intellectual property assignment",
            "invention assignment agreement",
            "work for hire",
            "IP ownership",
            "patent assignment",
            "copyright assignment",
            "contractor IP",
            "open source license",
        ],
        "detection_prompt": """Identify intellectual property risks:
- Missing IP assignment agreements for key employees or contractors
- Gaps in chain of title for critical IP
- Open source license compliance issues (copyleft licenses in proprietary code)
- Joint ownership or shared IP arrangements
- IP licensed from third parties without assignment rights
Rate severity: CRITICAL if core product IP has ownership gaps. HIGH if
contractor assignments are incomplete for material contributions.""",
    },
    RedFlagCategory.CONSENT_REQUIREMENT: {
        "search_queries": [
            "consent required",
            "prior written consent",
            "approval required",
            "notice and consent",
            "governmental approval",
            "regulatory approval",
        ],
        "detection_prompt": """Identify all consent requirements that could delay or block the transaction:
- Third-party consents (landlords, customers, suppliers, JV partners)
- Governmental or regulatory approvals (antitrust, CFIUS, industry-specific)
- Lender consents under credit agreements
- Consents under material contracts
Rate severity: CRITICAL if consent is unlikely to be obtained or could block closing.
HIGH if consent creates deal timeline risk.""",
    },
    RedFlagCategory.LITIGATION_CONTINGENCY: {
        "search_queries": [
            "litigation pending",
            "legal proceedings",
            "claims against",
            "settlement agreement",
            "judgment against",
            "arbitration proceedings",
            "class action",
        ],
        "detection_prompt": """Identify litigation risks:
- Pending or threatened lawsuits
- Material settlements within the last 3 years
- Regulatory investigations or enforcement actions
- Product liability claims patterns
- Class action exposure
- Unresolved judgments
Rate severity: CRITICAL if potential exposure exceeds 10% of deal value.
HIGH if aggregate litigation exposure is material.""",
    },
    RedFlagCategory.ENVIRONMENTAL_LIABILITY: {
        "search_queries": [
            "environmental liability",
            "contamination",
            "remediation obligation",
            "environmental compliance",
            "hazardous materials",
            "Superfund",
            "CERCLA",
            "environmental assessment",
        ],
        "detection_prompt": """Identify environmental risks:
- Known contamination at owned or operated sites
- Remediation obligations (ongoing or potential)
- Non-compliance with environmental permits
- Hazardous waste disposal history
- Superfund or CERCLA site association
- Missing Phase I/II environmental assessments for real property
Rate severity: CRITICAL if remediation costs could exceed $5M or if there is
Superfund exposure. HIGH if environmental compliance gaps exist.""",
    },
    RedFlagCategory.TAX_EXPOSURE: {
        "search_queries": [
            "tax liability",
            "tax assessment",
            "IRS audit",
            "tax indemnification",
            "transfer pricing",
            "tax return filing",
            "deferred tax",
            "tax reserve",
        ],
        "detection_prompt": """Identify tax risks:
- Open tax audits or assessments
- Aggressive tax positions with inadequate reserves
- Transfer pricing exposure in international operations
- Sales tax nexus issues
- Unresolved tax disputes
- Missing tax filings
- Change-of-control tax implications
Rate severity: CRITICAL if unreserved tax exposure exceeds $2M. HIGH if
open audits cover material tax years.""",
    },
    RedFlagCategory.EMPLOYMENT_OBLIGATION: {
        "search_queries": [
            "employment agreement",
            "severance obligation",
            "change of control bonus",
            "retention agreement",
            "non-compete agreement",
            "pension obligation",
            "WARN Act",
            "collective bargaining",
        ],
        "detection_prompt": """Identify employment-related risks:
- Severance obligations triggered by the transaction
- Change-of-control bonus payments
- Key person retention risks
- Non-compete enforceability issues
- Pension or OPEB underfunding
- Union/collective bargaining complications
- WARN Act notification requirements
Rate severity: CRITICAL if aggregate triggered payments exceed 5% of deal value.
HIGH if key person retention is at serious risk.""",
    },
    RedFlagCategory.DATA_PRIVACY: {
        "search_queries": [
            "data privacy",
            "personal data",
            "GDPR",
            "CCPA",
            "data breach",
            "data processing agreement",
            "privacy policy",
            "data protection officer",
        ],
        "detection_prompt": """Identify data privacy and security risks:
- GDPR compliance gaps (missing DPAs, inadequate legal basis)
- CCPA/state privacy law compliance issues
- History of data breaches
- Inadequate data security practices
- Cross-border data transfer issues
- Missing or non-compliant privacy policies
- Consent management deficiencies
Rate severity: CRITICAL if there are ongoing data breaches or regulatory investigations.
HIGH if material compliance gaps exist in applicable privacy regimes.""",
    },
    RedFlagCategory.ANTI_CORRUPTION: {
        "search_queries": [
            "FCPA",
            "anti-bribery",
            "anti-corruption",
            "foreign corrupt practices",
            "UK Bribery Act",
            "government official",
            "agent payment",
            "facilitation payment",
        ],
        "detection_prompt": """Identify anti-corruption risks:
- FCPA or UK Bribery Act compliance program adequacy
- Payments to government officials or intermediaries
- Operations in high-risk jurisdictions
- Use of third-party agents without adequate due diligence
- Missing or inadequate anti-corruption policies
- Prior FCPA investigations or settlements
Rate severity: CRITICAL if there is evidence of corrupt payments or active investigations.
HIGH if compliance programs are materially inadequate for the risk profile.""",
    },
    RedFlagCategory.INSURANCE_GAP: {
        "search_queries": [
            "insurance coverage",
            "insurance policy",
            "uninsured risk",
            "insurance expiration",
            "coverage limit",
            "self-insured retention",
            "D&O insurance",
            "product liability insurance",
        ],
        "detection_prompt": """Identify insurance coverage gaps:
- Missing or inadequate insurance for material risks
- Policies expiring around or before closing
- Claims history suggesting future exposure
- High self-insured retentions
- D&O insurance tail coverage needs
- Product liability coverage adequacy
- Cyber insurance coverage gaps
Rate severity: HIGH if material risks are uninsured or significantly underinsured.
MEDIUM if coverage exists but limits may be insufficient.""",
    },
    RedFlagCategory.GUARANTEE_INDEMNITY: {
        "search_queries": [
            "guarantee",
            "indemnification obligation",
            "indemnity",
            "hold harmless",
            "surety bond",
            "letter of credit",
            "parent guarantee",
            "personal guarantee",
        ],
        "detection_prompt": """Identify guarantee and indemnity risks:
- Outstanding guarantees that survive the transaction
- Uncapped indemnification obligations
- Cross-default provisions triggered by guarantees
- Personal guarantees by principals
- Letters of credit or surety bonds that need replacement
- Indemnification obligations without adequate insurance backing
Rate severity: CRITICAL if outstanding guarantees exceed 20% of deal value or
are uncapped. HIGH if material guarantees require replacement post-closing.""",
    },
}


class RedFlagDetector:
    """Detects red flags across all 12 risk categories."""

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

    async def scan_all_categories(
        self,
        deal_context: DealIsolationContext,
        categories: list[RedFlagCategory] | None = None,
        document_ids: list[str] | None = None,
    ) -> list[RedFlag]:
        """Scan for red flags across all (or specified) categories."""
        target_categories = categories or list(RedFlagCategory)
        all_flags: list[RedFlag] = []

        for category in target_categories:
            logger.info(
                "scanning_red_flag_category",
                category=category.value,
                deal_room_id=deal_context.deal_room_id,
            )

            flags = await self._scan_category(
                category, deal_context, document_ids
            )
            all_flags.extend(flags)

            logger.info(
                "red_flag_category_complete",
                category=category.value,
                flags_found=len(flags),
            )

        # Sort by severity (critical first)
        severity_order = {
            FindingSeverity.CRITICAL: 0,
            FindingSeverity.HIGH: 1,
            FindingSeverity.MEDIUM: 2,
            FindingSeverity.LOW: 3,
            FindingSeverity.INFORMATIONAL: 4,
        }
        all_flags.sort(key=lambda f: severity_order.get(f.severity, 99))

        logger.info(
            "red_flag_scan_complete",
            deal_room_id=deal_context.deal_room_id,
            total_flags=len(all_flags),
            critical=sum(1 for f in all_flags if f.severity == FindingSeverity.CRITICAL),
            high=sum(1 for f in all_flags if f.severity == FindingSeverity.HIGH),
        )

        return all_flags

    async def _scan_category(
        self,
        category: RedFlagCategory,
        deal_context: DealIsolationContext,
        document_ids: list[str] | None,
    ) -> list[RedFlag]:
        """Scan a single red flag category."""
        config = RED_FLAG_CATEGORIES[category]

        # Search for relevant content using all category queries
        all_results = []
        seen_chunk_ids = set()

        for query in config["search_queries"]:
            results = await self.embedding_service.search_hybrid(
                query=query,
                deal_context=deal_context,
                document_ids=document_ids,
                top_k=settings.red_flag_search_top_k,
            )
            for r in results:
                if r.chunk_id not in seen_chunk_ids:
                    seen_chunk_ids.add(r.chunk_id)
                    all_results.append(r)

        if not all_results:
            return []

        # Sort by relevance and take top results
        all_results.sort(key=lambda r: r.score, reverse=True)
        top_results = all_results[:20]

        # Build context for LLM analysis
        context_text = "\n\n---\n\n".join(
            f"[Source: {r.filename} | Page {r.page_start}-{r.page_end} | "
            f"Section: {r.section_title or 'N/A'} | Chunk: {r.chunk_id}]\n{r.content}"
            for r in top_results
        )

        # Detect red flags using LLM
        flags = await self._analyze_for_red_flags(
            category, config["detection_prompt"], context_text, top_results
        )

        return flags

    async def _analyze_for_red_flags(
        self,
        category: RedFlagCategory,
        detection_prompt: str,
        context_text: str,
        search_results: list,
    ) -> list[RedFlag]:
        """Use Bedrock Claude to analyze content for red flags in a specific category."""
        user_message = f"""Analyze the following document excerpts for {category.value.replace('_', ' ')} red flags.

Detection criteria:
{detection_prompt}

Document Excerpts:
---
{context_text}
---

Return a JSON object:
{{
  "red_flags": [
    {{
      "title": "Change of Control Consent Required for ABC License Agreement",
      "description": "Detailed description of the risk and its implications for the deal",
      "severity": "critical",
      "evidence": [
        {{
          "filename": "ABC_License_Agreement.pdf",
          "page": 12,
          "exact_quote": "The exact text from the document supporting this finding",
          "chunk_id": "the-chunk-id-from-the-source-annotation"
        }}
      ],
      "financial_impact_low": 500000,
      "financial_impact_high": 2000000,
      "recommended_action": "Obtain written consent from ABC Corp prior to signing. Include consent as condition precedent.",
      "confidence": 0.92
    }}
  ]
}}

Rules:
- Only flag issues actually evidenced in the text
- Every flag MUST have at least one evidence item with an exact_quote
- exact_quote must be copied VERBATIM from the source text
- Use the chunk_id from the [Source: ...] annotation above each excerpt
- Severity must be one of: critical, high, medium, low
- Financial impact is optional but include when estimable
- If no red flags are found for this category, return {{"red_flags": []}}"""

        system_prompt = """You are a senior M&A attorney performing red-flag review during due diligence.
You identify material risks with precision. You never fabricate findings -- every red flag must be
supported by specific evidence from the provided documents. When in doubt about severity, err on
the side of flagging (it is better to over-flag and have an attorney dismiss than to miss a risk).
Return valid JSON only."""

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
            logger.warning(
                "red_flag_json_parse_failed",
                category=category.value,
                response_preview=response_text[:300],
            )
            return []

        # Build a lookup from chunk_id to search result for document_id resolution
        result_lookup = {r.chunk_id: r for r in search_results}

        flags: list[RedFlag] = []
        severity_map = {
            "critical": FindingSeverity.CRITICAL,
            "high": FindingSeverity.HIGH,
            "medium": FindingSeverity.MEDIUM,
            "low": FindingSeverity.LOW,
        }

        for flag_data in data.get("red_flags", []):
            evidence_items = []
            for ev in flag_data.get("evidence", []):
                chunk_id = ev.get("chunk_id", "")
                matching_result = result_lookup.get(chunk_id)
                evidence_items.append({
                    "document_id": matching_result.document_id if matching_result else "",
                    "filename": ev.get("filename", matching_result.filename if matching_result else ""),
                    "page": ev.get("page", matching_result.page_start if matching_result else 0),
                    "exact_quote": ev.get("exact_quote", ""),
                    "chunk_id": chunk_id,
                })

            severity_str = flag_data.get("severity", "medium").lower()

            flags.append(
                RedFlag(
                    category=category,
                    title=flag_data.get("title", ""),
                    description=flag_data.get("description", ""),
                    severity=severity_map.get(severity_str, FindingSeverity.MEDIUM),
                    evidence=evidence_items,
                    financial_impact_low=flag_data.get("financial_impact_low"),
                    financial_impact_high=flag_data.get("financial_impact_high"),
                    recommended_action=flag_data.get("recommended_action", ""),
                    confidence=flag_data.get("confidence", 0.0),
                )
            )

        return flags

    async def create_findings_from_flags(
        self,
        red_flags: list[RedFlag],
        deal_context: DealIsolationContext,
    ) -> list[Finding]:
        """Convert red flags into draft findings in the database."""
        findings: list[Finding] = []

        for flag in red_flags:
            citations = [
                {
                    "document_id": ev["document_id"],
                    "filename": ev["filename"],
                    "page": ev["page"],
                    "exact_quote": ev["exact_quote"],
                    "chunk_id": ev["chunk_id"],
                }
                for ev in flag.evidence
            ]

            finding = Finding(
                deal_room_id=deal_context.deal_room_id,
                title=flag.title,
                description=flag.description,
                category=flag.category,
                severity=flag.severity,
                status=FindingStatus.DRAFT,
                current_version=1,
                citations=citations,
                financial_impact_low=flag.financial_impact_low,
                financial_impact_high=flag.financial_impact_high,
                recommended_action=flag.recommended_action,
                created_by="agent",
            )
            self.db.add(finding)
            findings.append(finding)

        await self.db.commit()

        # Refresh to get generated IDs
        for finding in findings:
            await self.db.refresh(finding)

        logger.info(
            "findings_created_from_flags",
            deal_room_id=deal_context.deal_room_id,
            finding_count=len(findings),
        )
        return findings
