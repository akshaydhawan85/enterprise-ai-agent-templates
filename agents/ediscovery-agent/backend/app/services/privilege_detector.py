"""Attorney-client privilege and work product detection."""

from __future__ import annotations

import json
import logging
import re
import uuid
from dataclasses import dataclass, field
from typing import Any
from app.model_gateway import create_client

logger = logging.getLogger(__name__)


@dataclass
class PrivilegeResult:
    """Result of privilege analysis for a document."""

    document_id: uuid.UUID
    privilege_code: str  # not_privileged, attorney_client, work_product, joint_defense, common_interest, waived
    confidence: float
    indicators: list[dict[str, Any]] = field(default_factory=list)
    waiver_risks: list[dict[str, Any]] = field(default_factory=list)
    explanation: str = ""
    privilege_log_description: str = ""
    is_clawback_candidate: bool = False


@dataclass
class PrivilegeConfig:
    """Configuration for privilege detection."""

    attorney_domains: list[str] = field(default_factory=list)
    attorney_names: list[str] = field(default_factory=list)
    law_firm_names: list[str] = field(default_factory=list)
    client_domains: list[str] = field(default_factory=list)
    privilege_keywords: list[str] = field(default_factory=lambda: [
        "attorney-client", "privileged", "confidential communication",
        "legal advice", "attorney work product", "prepared in anticipation",
        "litigation hold", "legal counsel", "outside counsel",
        "privileged and confidential", "attorney client privilege",
        "work product doctrine", "seek legal advice", "retain counsel",
    ])
    waiver_indicators: list[str] = field(default_factory=lambda: [
        "forwarded to", "shared with", "distributed to",
        "cc: all", "public filing", "press release",
        "posted on", "published", "disclosed to",
    ])
    work_product_keywords: list[str] = field(default_factory=lambda: [
        "litigation strategy", "case assessment", "legal memorandum",
        "trial preparation", "deposition outline", "discovery plan",
        "settlement analysis", "legal research", "case theory",
        "witness preparation", "motion draft", "brief draft",
        "mental impressions", "legal conclusions", "legal opinions",
    ])


class PrivilegeDetector:
    """Detects attorney-client privilege and work product in documents."""

    def __init__(self, config: PrivilegeConfig | None = None) -> None:
        self.config = config or PrivilegeConfig()
        self._bedrock_client = None

    async def analyze_document(
        self,
        document_id: uuid.UUID,
        text: str,
        metadata: dict[str, Any] | None = None,
    ) -> PrivilegeResult:
        """Analyze a document for privilege indicators."""
        if not text or not text.strip():
            return PrivilegeResult(
                document_id=document_id,
                privilege_code="not_privileged",
                confidence=0.95,
                explanation="Empty document",
            )

        # Step 1: Check structural indicators (attorney involvement)
        attorney_indicators = self._check_attorney_involvement(text, metadata)

        # Step 2: Check for privilege keywords
        keyword_indicators = self._check_privilege_keywords(text)

        # Step 3: Check for work product indicators
        work_product_indicators = self._check_work_product(text)

        # Step 4: Check for waiver risks
        waiver_risks = self._check_waiver_risks(text, metadata)

        # Step 5: Determine privilege code
        all_indicators = attorney_indicators + keyword_indicators + work_product_indicators

        if not all_indicators:
            return PrivilegeResult(
                document_id=document_id,
                privilege_code="not_privileged",
                confidence=0.85,
                explanation="No privilege indicators found",
            )

        # Use Bedrock for nuanced analysis if indicators found
        try:
            result = await self._bedrock_analysis(text, metadata, all_indicators, waiver_risks)
            result.document_id = document_id
            return result
        except Exception as e:
            logger.error("Bedrock privilege analysis failed: %s", e)
            # Fallback to rule-based
            return self._rule_based_determination(
                document_id, attorney_indicators, keyword_indicators,
                work_product_indicators, waiver_risks,
            )

    async def analyze_batch(
        self, documents: list[dict[str, Any]]
    ) -> list[PrivilegeResult]:
        """Analyze a batch of documents for privilege."""
        results = []
        for doc in documents:
            result = await self.analyze_document(
                document_id=doc["id"],
                text=doc["text"],
                metadata=doc.get("metadata"),
            )
            results.append(result)
        return results

    def check_clawback_eligibility(
        self,
        privilege_result: PrivilegeResult,
        production_date: str | None = None,
        discovery_date: str | None = None,
    ) -> dict[str, Any]:
        """Assess clawback eligibility under FRE 502(b)."""
        # FRE 502(b) requires: (1) inadvertent disclosure, (2) holder took reasonable steps
        # to prevent, (3) holder took reasonable steps to rectify
        eligible = False
        factors = []

        if privilege_result.privilege_code in ("attorney_client", "work_product"):
            factors.append("Document is privileged")
            if privilege_result.confidence >= 0.7:
                factors.append("Privilege determination has sufficient confidence")
                eligible = True
            if privilege_result.waiver_risks:
                factors.append("Waiver risks identified - may affect clawback")
                if any(r.get("severity") == "high" for r in privilege_result.waiver_risks):
                    eligible = False
                    factors.append("High-severity waiver risk - clawback may be denied")

        return {
            "eligible": eligible,
            "factors": factors,
            "privilege_code": privilege_result.privilege_code,
            "fre_502b_analysis": {
                "inadvertent": True,
                "reasonable_steps_prevent": privilege_result.confidence >= 0.5,
                "reasonable_steps_rectify": discovery_date is not None,
            },
        }

    def generate_privilege_log_entry(
        self,
        document_id: uuid.UUID,
        text: str,
        metadata: dict[str, Any],
        privilege_result: PrivilegeResult,
    ) -> dict[str, Any]:
        """Generate a privilege log entry for a withheld document."""
        # Extract date from metadata
        doc_date = metadata.get("date") or metadata.get("date_str", "")
        doc_from = metadata.get("from", "")
        doc_to = ", ".join(metadata.get("to", [])) if isinstance(metadata.get("to"), list) else metadata.get("to", "")
        doc_cc = ", ".join(metadata.get("cc", [])) if isinstance(metadata.get("cc"), list) else metadata.get("cc", "")
        subject = metadata.get("subject", metadata.get("title", ""))

        # Build description
        basis = privilege_result.privilege_code.replace("_", " ").title()
        description = privilege_result.privilege_log_description or (
            f"Communication {'between attorney and client ' if privilege_result.privilege_code == 'attorney_client' else ''}"
            f"regarding {subject or 'legal matter'}. "
            f"Withheld on the basis of {basis}."
        )

        return {
            "document_id": str(document_id),
            "doc_date": doc_date,
            "doc_from": doc_from,
            "doc_to": doc_to,
            "doc_cc": doc_cc,
            "subject": subject,
            "doc_type": metadata.get("extension", ""),
            "privilege_basis": [privilege_result.privilege_code],
            "description": description,
        }

    # -----------------------------------------------------------------------
    # Private helpers
    # -----------------------------------------------------------------------

    def _check_attorney_involvement(
        self, text: str, metadata: dict[str, Any] | None
    ) -> list[dict[str, Any]]:
        """Check if attorneys are involved in the communication."""
        indicators = []
        metadata = metadata or {}  # no sender/recipients still leaves the text to check

        all_participants = []
        for field_name in ("from", "to", "cc", "bcc"):
            val = metadata.get(field_name)
            if isinstance(val, list):
                all_participants.extend(val)
            elif isinstance(val, str):
                all_participants.append(val)

        # Check attorney domains
        for participant in all_participants:
            participant_lower = participant.lower()
            for domain in self.config.attorney_domains:
                if domain.lower() in participant_lower:
                    indicators.append({
                        "type": "attorney_domain",
                        "value": participant,
                        "domain": domain,
                        "weight": 0.7,
                    })
            for name in self.config.attorney_names:
                if name.lower() in participant_lower:
                    indicators.append({
                        "type": "attorney_name",
                        "value": participant,
                        "name": name,
                        "weight": 0.8,
                    })
            for firm in self.config.law_firm_names:
                if firm.lower() in participant_lower:
                    indicators.append({
                        "type": "law_firm",
                        "value": participant,
                        "firm": firm,
                        "weight": 0.75,
                    })

        # Check for attorney-related terms in text
        attorney_patterns = [
            r"\bEsq\.?\b",
            r"\battorney\b",
            r"\bcounsel\b",
            r"\blegal\s+department\b",
            r"\bgeneral\s+counsel\b",
            r"\boutside\s+counsel\b",
            r"\bJ\.?D\.?\b",
        ]
        text_lower = text.lower()
        for pattern in attorney_patterns:
            if re.search(pattern, text_lower, re.IGNORECASE):
                indicators.append({
                    "type": "attorney_term",
                    "pattern": pattern,
                    "weight": 0.5,
                })

        return indicators

    def _check_privilege_keywords(self, text: str) -> list[dict[str, Any]]:
        """Check for privilege-related keywords."""
        indicators = []
        text_lower = text.lower()
        for kw in self.config.privilege_keywords:
            if kw.lower() in text_lower:
                idx = text_lower.index(kw.lower())
                start = max(0, idx - 50)
                end = min(len(text), idx + len(kw) + 50)
                indicators.append({
                    "type": "privilege_keyword",
                    "keyword": kw,
                    "context": text[start:end],
                    "weight": 0.6,
                })
        return indicators

    def _check_work_product(self, text: str) -> list[dict[str, Any]]:
        """Check for work product doctrine indicators."""
        indicators = []
        text_lower = text.lower()
        for kw in self.config.work_product_keywords:
            if kw.lower() in text_lower:
                indicators.append({
                    "type": "work_product",
                    "keyword": kw,
                    "weight": 0.65,
                })
        return indicators

    def _check_waiver_risks(
        self, text: str, metadata: dict[str, Any] | None
    ) -> list[dict[str, Any]]:
        """Check for privilege waiver indicators."""
        risks = []
        text_lower = text.lower()

        for indicator in self.config.waiver_indicators:
            if indicator.lower() in text_lower:
                risks.append({
                    "type": "waiver_indicator",
                    "indicator": indicator,
                    "severity": "medium",
                })

        # Check for third-party recipients
        if metadata:
            to_list = metadata.get("to", [])
            cc_list = metadata.get("cc", [])
            all_recipients = (to_list if isinstance(to_list, list) else [to_list]) + \
                            (cc_list if isinstance(cc_list, list) else [cc_list])

            client_domains = set(d.lower() for d in self.config.client_domains)
            attorney_domains = set(d.lower() for d in self.config.attorney_domains)

            for recipient in all_recipients:
                r_lower = recipient.lower() if isinstance(recipient, str) else ""
                is_client = any(d in r_lower for d in client_domains)
                is_attorney = any(d in r_lower for d in attorney_domains)
                if r_lower and not is_client and not is_attorney:
                    risks.append({
                        "type": "third_party_recipient",
                        "recipient": recipient,
                        "severity": "high",
                    })

        return risks

    def _rule_based_determination(
        self,
        document_id: uuid.UUID,
        attorney_indicators: list[dict],
        keyword_indicators: list[dict],
        work_product_indicators: list[dict],
        waiver_risks: list[dict],
    ) -> PrivilegeResult:
        """Fallback rule-based privilege determination."""
        all_indicators = attorney_indicators + keyword_indicators + work_product_indicators

        if not all_indicators:
            return PrivilegeResult(
                document_id=document_id,
                privilege_code="not_privileged",
                confidence=0.85,
                explanation="No privilege indicators found",
            )

        # Calculate weighted confidence
        total_weight = sum(i.get("weight", 0.5) for i in all_indicators)
        max_possible = len(all_indicators) * 1.0
        confidence = min(total_weight / max(max_possible, 1), 0.95)

        # Determine privilege type
        has_attorney = len(attorney_indicators) > 0
        has_work_product = len(work_product_indicators) > 0
        has_high_waiver = any(r.get("severity") == "high" for r in waiver_risks)

        if has_high_waiver and confidence < 0.8:
            code = "waived"
        elif has_work_product and has_attorney:
            code = "work_product"
        elif has_attorney:
            code = "attorney_client"
        elif has_work_product:
            code = "work_product"
        else:
            code = "not_privileged"
            confidence *= 0.5  # Lower confidence if no strong indicators

        return PrivilegeResult(
            document_id=document_id,
            privilege_code=code,
            confidence=confidence,
            indicators=all_indicators,
            waiver_risks=waiver_risks,
            explanation=f"Rule-based: {len(attorney_indicators)} attorney, "
                       f"{len(keyword_indicators)} keyword, "
                       f"{len(work_product_indicators)} work product indicators; "
                       f"{len(waiver_risks)} waiver risks",
        )

    async def _bedrock_analysis(
        self,
        text: str,
        metadata: dict[str, Any] | None,
        indicators: list[dict],
        waiver_risks: list[dict],
    ) -> PrivilegeResult:
        """Use Bedrock Claude for nuanced privilege analysis."""
        from app.config import get_settings

        settings = get_settings()

        prompt = f"""Analyze this document for attorney-client privilege and work product doctrine.

Pre-identified indicators: {json.dumps(indicators[:10], default=str)}
Waiver risks: {json.dumps(waiver_risks[:5], default=str)}

Document text (truncated):
{text[:6000]}

Metadata: {json.dumps(metadata or {}, default=str)}

Respond in JSON:
{{
    "privilege_code": "not_privileged" | "attorney_client" | "work_product" | "joint_defense" | "common_interest" | "waived",
    "confidence": 0.0-1.0,
    "explanation": "detailed explanation",
    "privilege_log_description": "description suitable for privilege log",
    "is_clawback_candidate": true/false
}}"""

        try:
            import boto3

            if not self._bedrock_client:
                self._bedrock_client = create_client(bedrock_factory=lambda: boto3.client(
                    "bedrock-runtime", region_name=settings.aws_region
                ))
            response = self._bedrock_client.converse(
                modelId=settings.bedrock_model_id,
                messages=[{"role": "user", "content": [{"text": prompt}]}],
                inferenceConfig={"maxTokens": 1024, "temperature": 0.1},
            )
            resp_text = response["output"]["message"]["content"][0]["text"]
            json_match = re.search(r"\{[\s\S]*\}", resp_text)
            if json_match:
                data = json.loads(json_match.group())
            else:
                data = json.loads(resp_text)

            return PrivilegeResult(
                document_id=uuid.UUID(int=0),  # will be overwritten
                privilege_code=data.get("privilege_code", "not_privileged"),
                confidence=float(data.get("confidence", 0.5)),
                indicators=indicators,
                waiver_risks=waiver_risks,
                explanation=data.get("explanation", ""),
                privilege_log_description=data.get("privilege_log_description", ""),
                is_clawback_candidate=data.get("is_clawback_candidate", False),
            )
        except ImportError:
            raise Exception("boto3 not available")
        except Exception as e:
            raise
