"""Extract and classify contract clauses using Bedrock Claude.

Supports 50+ clause types organized across 8 categories:
- Commercial, IP, Liability, Term, Confidentiality, Data, Governance, Employment
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Clause, ClauseCategory, Contract

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Clause taxonomy – 50+ types organized by category
# ---------------------------------------------------------------------------

CLAUSE_TAXONOMY: dict[str, dict[str, Any]] = {
    # --- Commercial ---
    "payment_terms": {"category": ClauseCategory.COMMERCIAL, "keywords": ["payment", "invoice", "net-30", "net-60", "due date", "billing"]},
    "pricing": {"category": ClauseCategory.COMMERCIAL, "keywords": ["price", "pricing", "fee", "rate", "cost", "charges"]},
    "volume_commitment": {"category": ClauseCategory.COMMERCIAL, "keywords": ["volume", "minimum commitment", "purchase commitment", "guaranteed volume"]},
    "most_favored_nation": {"category": ClauseCategory.COMMERCIAL, "keywords": ["most favored", "mfn", "most-favored-nation", "best price"]},
    "price_escalation": {"category": ClauseCategory.COMMERCIAL, "keywords": ["price increase", "escalation", "cpi adjustment", "annual increase"]},
    "audit_rights": {"category": ClauseCategory.COMMERCIAL, "keywords": ["audit right", "inspect", "review books", "records inspection"]},
    "taxes": {"category": ClauseCategory.COMMERCIAL, "keywords": ["tax", "taxes", "withholding", "vat", "sales tax"]},

    # --- IP ---
    "ip_ownership": {"category": ClauseCategory.IP, "keywords": ["intellectual property", "ip ownership", "ownership of", "all rights"]},
    "license_grant": {"category": ClauseCategory.IP, "keywords": ["license grant", "grants a license", "non-exclusive", "exclusive license"]},
    "background_ip": {"category": ClauseCategory.IP, "keywords": ["background ip", "pre-existing", "background intellectual property"]},
    "work_for_hire": {"category": ClauseCategory.IP, "keywords": ["work for hire", "work-for-hire", "works made for hire"]},
    "ip_indemnification": {"category": ClauseCategory.IP, "keywords": ["ip indemnification", "infringement", "ip claim"]},
    "source_code_escrow": {"category": ClauseCategory.IP, "keywords": ["source code escrow", "escrow agent", "escrow agreement"]},

    # --- Liability ---
    "limitation_of_liability": {"category": ClauseCategory.LIABILITY, "keywords": ["limitation of liability", "aggregate liability", "total liability", "cap on liability"]},
    "liability_cap": {"category": ClauseCategory.LIABILITY, "keywords": ["liability cap", "not exceed", "maximum liability", "aggregate cap"]},
    "liability_carveouts": {"category": ClauseCategory.LIABILITY, "keywords": ["carve-out", "carveout", "exclusion from cap", "notwithstanding the foregoing"]},
    "indemnification_mutual": {"category": ClauseCategory.LIABILITY, "keywords": ["mutual indemnification", "each party shall indemnify", "mutually indemnify"]},
    "indemnification_one_way": {"category": ClauseCategory.LIABILITY, "keywords": ["shall indemnify", "defend and hold harmless", "indemnify and hold"]},
    "warranty": {"category": ClauseCategory.LIABILITY, "keywords": ["warranty", "warrants", "represents and warrants"]},
    "warranty_disclaimer": {"category": ClauseCategory.LIABILITY, "keywords": ["as is", "disclaimer", "no warranty", "without warranty"]},
    "consequential_damages": {"category": ClauseCategory.LIABILITY, "keywords": ["consequential damages", "indirect damages", "special damages", "incidental damages"]},
    "insurance": {"category": ClauseCategory.LIABILITY, "keywords": ["insurance", "coverage", "policy", "certificates of insurance"]},

    # --- Term ---
    "term_duration": {"category": ClauseCategory.TERM, "keywords": ["term", "initial term", "duration", "period of"]},
    "auto_renewal": {"category": ClauseCategory.TERM, "keywords": ["auto-renew", "automatically renew", "renewal term", "successive period"]},
    "termination_for_convenience": {"category": ClauseCategory.TERM, "keywords": ["termination for convenience", "terminate without cause", "terminate at any time"]},
    "termination_for_cause": {"category": ClauseCategory.TERM, "keywords": ["termination for cause", "material breach", "cure period", "right to terminate"]},
    "notice_period": {"category": ClauseCategory.TERM, "keywords": ["notice period", "days notice", "days written notice", "advance notice"]},
    "survival": {"category": ClauseCategory.TERM, "keywords": ["survival", "survive termination", "surviving provisions"]},
    "transition_assistance": {"category": ClauseCategory.TERM, "keywords": ["transition", "wind-down", "transition assistance", "migration"]},

    # --- Confidentiality ---
    "confidential_info_definition": {"category": ClauseCategory.CONFIDENTIALITY, "keywords": ["confidential information", "proprietary information", "means any information"]},
    "confidentiality_exclusions": {"category": ClauseCategory.CONFIDENTIALITY, "keywords": ["shall not include", "exclusions", "does not apply", "publicly known"]},
    "confidentiality_term": {"category": ClauseCategory.CONFIDENTIALITY, "keywords": ["confidentiality period", "years following", "perpetual", "obligation of confidentiality"]},
    "return_destruction": {"category": ClauseCategory.CONFIDENTIALITY, "keywords": ["return or destroy", "destruction", "return of materials", "certify destruction"]},
    "permitted_disclosures": {"category": ClauseCategory.CONFIDENTIALITY, "keywords": ["permitted disclosure", "need-to-know", "may disclose", "authorized recipients"]},

    # --- Data ---
    "data_protection": {"category": ClauseCategory.DATA, "keywords": ["data protection", "personal data", "data privacy", "data security"]},
    "gdpr_compliance": {"category": ClauseCategory.DATA, "keywords": ["gdpr", "general data protection", "data subject", "controller", "processor"]},
    "ccpa_compliance": {"category": ClauseCategory.DATA, "keywords": ["ccpa", "california consumer", "do not sell", "consumer rights"]},
    "data_processing": {"category": ClauseCategory.DATA, "keywords": ["data processing", "process data", "sub-processor", "data processing agreement"]},
    "breach_notification": {"category": ClauseCategory.DATA, "keywords": ["data breach", "breach notification", "security incident", "notify within"]},
    "data_location": {"category": ClauseCategory.DATA, "keywords": ["data location", "data residency", "data transfer", "cross-border"]},

    # --- Governance ---
    "governing_law": {"category": ClauseCategory.GOVERNANCE, "keywords": ["governing law", "governed by", "laws of", "applicable law"]},
    "jurisdiction": {"category": ClauseCategory.GOVERNANCE, "keywords": ["jurisdiction", "exclusive jurisdiction", "courts of", "venue"]},
    "dispute_resolution": {"category": ClauseCategory.GOVERNANCE, "keywords": ["dispute resolution", "arbitration", "mediation", "adr"]},
    "force_majeure": {"category": ClauseCategory.GOVERNANCE, "keywords": ["force majeure", "act of god", "beyond reasonable control", "pandemic"]},
    "assignment": {"category": ClauseCategory.GOVERNANCE, "keywords": ["assignment", "assign this agreement", "may not assign", "assignable"]},
    "entire_agreement": {"category": ClauseCategory.GOVERNANCE, "keywords": ["entire agreement", "complete agreement", "supersedes", "prior agreements"]},
    "amendment": {"category": ClauseCategory.GOVERNANCE, "keywords": ["amendment", "modification", "written consent", "mutually agreed"]},
    "severability": {"category": ClauseCategory.GOVERNANCE, "keywords": ["severability", "severable", "invalid provision", "unenforceable"]},
    "waiver": {"category": ClauseCategory.GOVERNANCE, "keywords": ["waiver", "waive", "failure to enforce", "no waiver"]},
    "notices": {"category": ClauseCategory.GOVERNANCE, "keywords": ["notices", "notice shall be", "written notice", "delivery of notice"]},

    # --- Employment ---
    "non_compete": {"category": ClauseCategory.EMPLOYMENT, "keywords": ["non-compete", "noncompete", "not compete", "competitive activity"]},
    "non_solicitation": {"category": ClauseCategory.EMPLOYMENT, "keywords": ["non-solicitation", "nonsolicitation", "not solicit", "hiring restriction"]},
    "change_of_control": {"category": ClauseCategory.EMPLOYMENT, "keywords": ["change of control", "acquisition", "merger", "change in ownership"]},
    "restrictive_covenants": {"category": ClauseCategory.EMPLOYMENT, "keywords": ["restrictive covenant", "post-employment", "garden leave"]},
    "compensation": {"category": ClauseCategory.EMPLOYMENT, "keywords": ["compensation", "salary", "base pay", "bonus", "equity"]},
    "severance": {"category": ClauseCategory.EMPLOYMENT, "keywords": ["severance", "separation", "termination payment", "severance pay"]},
}


class ClauseExtractor:
    """Extracts and classifies clauses from contract text using Bedrock Claude."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def extract_clauses(self, contract_id: uuid.UUID) -> list[Clause]:
        """Extract all clauses from a contract, classify them, and persist to DB."""
        result = await self.db.execute(select(Contract).where(Contract.id == contract_id))
        contract = result.scalar_one_or_none()
        if not contract:
            raise ValueError(f"Contract {contract_id} not found")

        text = contract.original_text
        sections = self._split_into_sections(text)
        clauses: list[Clause] = []

        for section in sections:
            classified = self._classify_section(section, contract.contract_type.value)
            for clause_data in classified:
                clause = Clause(
                    contract_id=contract_id,
                    clause_type=clause_data["clause_type"],
                    category=clause_data["category"],
                    title=clause_data["title"],
                    text=clause_data["text"],
                    section_number=clause_data.get("section_number"),
                    start_offset=clause_data["start_offset"],
                    end_offset=clause_data["end_offset"],
                    confidence=clause_data["confidence"],
                    metadata_json=clause_data.get("metadata"),
                )
                self.db.add(clause)
                clauses.append(clause)

        await self.db.flush()

        # Detect nested / parent-child relationships
        await self._link_nested_clauses(clauses)

        logger.info(f"Extracted {len(clauses)} clauses from contract {contract_id}")
        return clauses

    def _split_into_sections(self, text: str) -> list[dict[str, Any]]:
        """Split contract text into logical sections by headings and numbering."""
        section_pattern = re.compile(
            r'(?:^|\n)(\d+(?:\.\d+)*\.?\s+[A-Z][A-Za-z\s,/&-]+?)(?:\n|\.)',
            re.MULTILINE,
        )
        sections = []
        matches = list(section_pattern.finditer(text))

        if not matches:
            # Fallback: split by double newlines
            paragraphs = re.split(r'\n\s*\n', text)
            offset = 0
            for i, para in enumerate(paragraphs):
                if para.strip():
                    sections.append({
                        "section_number": str(i + 1),
                        "title": para.strip()[:80],
                        "text": para.strip(),
                        "start_offset": offset,
                        "end_offset": offset + len(para),
                    })
                offset += len(para) + 2
            return sections

        for i, match in enumerate(matches):
            start = match.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            section_text = text[start:end].strip()
            section_num_match = re.match(r'(\d+(?:\.\d+)*)', match.group(1))
            section_num = section_num_match.group(1) if section_num_match else str(i + 1)

            sections.append({
                "section_number": section_num,
                "title": match.group(1).strip(),
                "text": section_text,
                "start_offset": start,
                "end_offset": end,
            })

        return sections

    def _classify_section(self, section: dict[str, Any], contract_type: str) -> list[dict[str, Any]]:
        """Classify a section into one or more clause types using keyword matching and heuristics."""
        text_lower = section["text"].lower()
        title_lower = (section.get("title") or "").lower()
        matched_clauses = []
        seen_types = set()

        for clause_type, info in CLAUSE_TAXONOMY.items():
            keywords = info["keywords"]
            match_count = sum(1 for kw in keywords if kw.lower() in text_lower)
            title_match = any(kw.lower() in title_lower for kw in keywords)

            if match_count == 0 and not title_match:
                continue

            confidence = min(0.5 + (match_count * 0.15), 0.99)

            # Boost confidence for multi-keyword matches
            if match_count >= 3:
                confidence = min(confidence + 0.1, 0.99)

            # A section heading naming the clause is the strongest signal
            if title_match:
                confidence = min(confidence + 0.2, 0.99)

            if clause_type not in seen_types:
                matched_clauses.append({
                    "clause_type": clause_type,
                    "category": info["category"],
                    "title": section.get("title", clause_type.replace("_", " ").title()),
                    "text": section["text"],
                    "section_number": section.get("section_number"),
                    "start_offset": section["start_offset"],
                    "end_offset": section["end_offset"],
                    "confidence": round(confidence, 2),
                    "metadata": {"keyword_matches": match_count, "contract_type": contract_type},
                })
                seen_types.add(clause_type)

        if not matched_clauses:
            matched_clauses.append({
                "clause_type": "general",
                "category": ClauseCategory.GENERAL,
                "title": section.get("title", "General Provision"),
                "text": section["text"],
                "section_number": section.get("section_number"),
                "start_offset": section["start_offset"],
                "end_offset": section["end_offset"],
                "confidence": 0.5,
                "metadata": {"keyword_matches": 0, "contract_type": contract_type},
            })

        matched_clauses.sort(key=lambda c: c["confidence"], reverse=True)
        return matched_clauses

    async def _link_nested_clauses(self, clauses: list[Clause]) -> None:
        """Link sub-clauses to parent clauses based on section numbering."""
        section_map: dict[str, Clause] = {}
        for clause in clauses:
            if clause.section_number:
                section_map[clause.section_number] = clause

        for clause in clauses:
            if not clause.section_number or "." not in clause.section_number:
                continue
            parent_num = clause.section_number.rsplit(".", 1)[0]
            parent = section_map.get(parent_num)
            if parent and parent.id != clause.id:
                clause.parent_clause_id = parent.id

    async def extract_with_bedrock(self, contract_id: uuid.UUID) -> list[Clause]:
        """Use Bedrock Claude to extract and classify clauses with high accuracy.

        This method sends the contract text to the model for intelligent clause
        boundary detection and classification.
        """
        import boto3

        result = await self.db.execute(select(Contract).where(Contract.id == contract_id))
        contract = result.scalar_one_or_none()
        if not contract:
            raise ValueError(f"Contract {contract_id} not found")

        from app.config import get_settings
        settings = get_settings()

        from app.model_gateway import create_client

        client = create_client(
            bedrock_factory=lambda: boto3.client("bedrock-runtime", region_name=settings.aws_region)
        )

        system_prompt = (
            "You are a legal contract analyst. Extract all clauses from the following contract. "
            "For each clause, provide: clause_type (from the taxonomy), category, title, the exact text, "
            "section_number, and a confidence score 0-1. Return as JSON array."
        )

        clause_types_str = ", ".join(CLAUSE_TAXONOMY.keys())

        response = client.converse(
            modelId=settings.bedrock_model_id,
            messages=[{
                "role": "user",
                "content": [{
                    "text": (
                        f"Extract clauses from this contract. Known clause types: {clause_types_str}\n\n"
                        f"Contract text:\n{contract.original_text[:50000]}"
                    )
                }],
            }],
            system=[{"text": system_prompt}],
            inferenceConfig={"maxTokens": settings.bedrock_max_tokens, "temperature": settings.bedrock_temperature},
        )

        response_text = response["output"]["message"]["content"][0]["text"]

        try:
            json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
            if json_match:
                clause_data_list = json.loads(json_match.group())
            else:
                clause_data_list = json.loads(response_text)
        except json.JSONDecodeError:
            logger.warning("Failed to parse Bedrock response as JSON, falling back to keyword extraction")
            return await self.extract_clauses(contract_id)

        clauses: list[Clause] = []
        for cd in clause_data_list:
            category_str = cd.get("category", "general").lower()
            try:
                category = ClauseCategory(category_str)
            except ValueError:
                category = ClauseCategory.GENERAL

            clause = Clause(
                contract_id=contract_id,
                clause_type=cd.get("clause_type", "general"),
                category=category,
                title=cd.get("title", "Untitled Clause"),
                text=cd.get("text", ""),
                section_number=cd.get("section_number"),
                start_offset=cd.get("start_offset", 0),
                end_offset=cd.get("end_offset", 0),
                confidence=cd.get("confidence", 0.85),
            )
            self.db.add(clause)
            clauses.append(clause)

        await self.db.flush()
        return clauses

    def get_clause_types_for_contract_type(self, contract_type: str) -> list[str]:
        """Return the expected clause types for a given contract type."""
        type_map = {
            "nda": [
                "confidential_info_definition", "confidentiality_exclusions", "confidentiality_term",
                "return_destruction", "permitted_disclosures", "term_duration", "governing_law",
                "jurisdiction", "dispute_resolution", "non_solicitation", "notices", "entire_agreement",
                "severability", "amendment",
            ],
            "msa": [
                "payment_terms", "pricing", "limitation_of_liability", "liability_cap",
                "indemnification_mutual", "warranty", "term_duration", "termination_for_convenience",
                "termination_for_cause", "notice_period", "confidential_info_definition",
                "data_protection", "governing_law", "force_majeure", "assignment", "ip_ownership",
                "insurance", "audit_rights", "entire_agreement", "severability",
            ],
            "saas": [
                "license_grant", "payment_terms", "pricing", "price_escalation", "limitation_of_liability",
                "liability_cap", "warranty", "warranty_disclaimer", "term_duration", "auto_renewal",
                "termination_for_convenience", "data_protection", "gdpr_compliance", "breach_notification",
                "data_location", "confidential_info_definition", "governing_law", "force_majeure",
                "source_code_escrow", "transition_assistance",
            ],
            "employment": [
                "compensation", "severance", "non_compete", "non_solicitation", "restrictive_covenants",
                "ip_ownership", "work_for_hire", "confidential_info_definition", "term_duration",
                "termination_for_cause", "notice_period", "change_of_control", "governing_law",
                "dispute_resolution", "entire_agreement",
            ],
            "procurement": [
                "payment_terms", "pricing", "volume_commitment", "most_favored_nation",
                "limitation_of_liability", "liability_cap", "indemnification_one_way", "warranty",
                "term_duration", "termination_for_convenience", "termination_for_cause",
                "force_majeure", "governing_law", "assignment", "audit_rights", "insurance",
                "data_protection", "notices",
            ],
        }
        return type_map.get(contract_type, list(CLAUSE_TAXONOMY.keys())[:20])
