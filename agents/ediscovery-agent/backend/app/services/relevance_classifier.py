"""ML-assisted relevance classification for document review."""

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
class RelevanceResult:
    """Result of relevance classification for a single document."""

    document_id: uuid.UUID
    relevance: str  # relevant, not_relevant, further_review, hot
    confidence: float  # 0.0 - 1.0
    issues: list[str] = field(default_factory=list)
    key_passages: list[dict[str, Any]] = field(default_factory=list)
    explanation: str = ""
    is_hot: bool = False


@dataclass
class ClassificationConfig:
    """Configuration for relevance classification."""

    issues: list[str] = field(default_factory=list)
    high_confidence_threshold: float = 0.85
    low_confidence_threshold: float = 0.50
    hot_document_keywords: list[str] = field(default_factory=lambda: [
        "destroy", "shred", "delete", "cover up", "hide", "do not forward",
        "off the record", "between us", "confidential", "smoking gun",
    ])
    context_window: int = 200


class RelevanceClassifier:
    """Classifies documents for relevance to case issues using Bedrock Claude."""

    def __init__(self, config: ClassificationConfig | None = None) -> None:
        self.config = config or ClassificationConfig()
        self._bedrock_client = None

    async def classify_document(
        self,
        document_id: uuid.UUID,
        text: str,
        issues: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> RelevanceResult:
        """Classify a single document for relevance to case issues."""
        active_issues = issues or self.config.issues
        if not text or not text.strip():
            return RelevanceResult(
                document_id=document_id,
                relevance="not_relevant",
                confidence=0.95,
                explanation="Empty or whitespace-only document",
            )

        # Check for hot document indicators
        is_hot, hot_passages = self._check_hot_indicators(text)

        # Build classification prompt
        prompt = self._build_classification_prompt(text, active_issues, metadata)

        # Call Bedrock Claude for classification
        try:
            result = await self._call_bedrock(prompt)
            parsed = self._parse_classification_response(result, document_id)

            if is_hot and parsed.relevance in ("relevant", "further_review"):
                parsed.is_hot = True
                parsed.relevance = "hot"
                parsed.key_passages.extend(hot_passages)

            return parsed
        except Exception as e:
            logger.error("Classification failed for %s: %s", document_id, e)
            return RelevanceResult(
                document_id=document_id,
                relevance="further_review",
                confidence=0.0,
                explanation=f"Classification error: {str(e)}",
            )

    async def classify_batch(
        self,
        documents: list[dict[str, Any]],
        issues: list[str] | None = None,
    ) -> list[RelevanceResult]:
        """Classify a batch of documents."""
        results = []
        for doc in documents:
            result = await self.classify_document(
                document_id=doc["id"],
                text=doc["text"],
                issues=issues,
                metadata=doc.get("metadata"),
            )
            results.append(result)
        return results

    def compute_issue_relevance(
        self, text: str, issue: str, keywords: list[str] | None = None
    ) -> tuple[float, list[str]]:
        """Compute relevance score for a specific issue using keyword matching."""
        if not text:
            return 0.0, []

        text_lower = text.lower()
        issue_lower = issue.lower()
        score = 0.0
        matched_terms = []

        # Direct issue mention
        if issue_lower in text_lower:
            score += 0.4
            matched_terms.append(issue)

        # Keyword matching
        if keywords:
            for kw in keywords:
                if kw.lower() in text_lower:
                    score += 0.15
                    matched_terms.append(kw)

        # Cap at 1.0
        score = min(score, 1.0)
        return score, matched_terms

    def extract_key_passages(
        self, text: str, issues: list[str], max_passages: int = 5
    ) -> list[dict[str, Any]]:
        """Extract the most relevant passages from a document."""
        passages = []
        sentences = re.split(r"[.!?]\s+", text)

        for issue in issues:
            issue_lower = issue.lower()
            for i, sentence in enumerate(sentences):
                if issue_lower in sentence.lower():
                    start = max(0, i - 1)
                    end = min(len(sentences), i + 2)
                    context = ". ".join(sentences[start:end])
                    passages.append({
                        "text": context[:self.config.context_window],
                        "issue": issue,
                        "position": i,
                        "relevance_score": 0.8,
                    })

        # Deduplicate and limit
        seen = set()
        unique = []
        for p in passages:
            key = p["text"][:50]
            if key not in seen:
                seen.add(key)
                unique.append(p)

        return sorted(unique, key=lambda x: x["relevance_score"], reverse=True)[:max_passages]

    def compute_concept_clusters(
        self, documents: list[dict[str, Any]], num_clusters: int = 10
    ) -> dict[int, list[uuid.UUID]]:
        """Group documents into concept clusters for efficient batch review."""
        # Simplified clustering using keyword frequency similarity
        clusters: dict[int, list[uuid.UUID]] = {}
        if not documents:
            return clusters

        # Extract top keywords per document
        doc_keywords = []
        for doc in documents:
            words = doc.get("text", "").lower().split()
            # Simple term frequency
            freq: dict[str, int] = {}
            for w in words:
                if len(w) > 3:  # Skip short words
                    freq[w] = freq.get(w, 0) + 1
            top = sorted(freq.items(), key=lambda x: x[1], reverse=True)[:20]
            doc_keywords.append(set(k for k, _ in top))

        # Simple agglomerative clustering by keyword overlap
        assigned = [False] * len(documents)
        cluster_id = 0

        for i in range(len(documents)):
            if assigned[i]:
                continue
            cluster = [documents[i]["id"]]
            assigned[i] = True

            for j in range(i + 1, len(documents)):
                if assigned[j]:
                    continue
                if doc_keywords[i] and doc_keywords[j]:
                    overlap = len(doc_keywords[i] & doc_keywords[j])
                    union = len(doc_keywords[i] | doc_keywords[j])
                    similarity = overlap / union if union else 0
                    if similarity > 0.3:
                        cluster.append(documents[j]["id"])
                        assigned[j] = True

            clusters[cluster_id] = cluster
            cluster_id += 1

            if cluster_id >= num_clusters:
                # Put remaining in last cluster
                for j in range(len(documents)):
                    if not assigned[j]:
                        clusters[cluster_id - 1].append(documents[j]["id"])
                        assigned[j] = True
                break

        return clusters

    def should_auto_code(self, confidence: float) -> bool:
        """Determine if a document can be auto-coded based on confidence."""
        return confidence >= self.config.high_confidence_threshold

    def needs_manual_review(self, confidence: float) -> bool:
        """Determine if a document needs manual review due to low confidence."""
        return confidence < self.config.low_confidence_threshold

    # -----------------------------------------------------------------------
    # Private helpers
    # -----------------------------------------------------------------------

    def _check_hot_indicators(self, text: str) -> tuple[bool, list[dict[str, Any]]]:
        """Check for hot document indicators."""
        text_lower = text.lower()
        found = []
        for kw in self.config.hot_document_keywords:
            if kw in text_lower:
                idx = text_lower.index(kw)
                start = max(0, idx - 100)
                end = min(len(text), idx + len(kw) + 100)
                found.append({
                    "text": text[start:end],
                    "issue": "hot_indicator",
                    "keyword": kw,
                    "relevance_score": 0.95,
                })
        return len(found) > 0, found

    def _build_classification_prompt(
        self, text: str, issues: list[str], metadata: dict[str, Any] | None
    ) -> str:
        """Build the classification prompt for Bedrock Claude."""
        truncated_text = text[:8000]  # Limit for prompt
        issues_str = "\n".join(f"- {issue}" for issue in issues) if issues else "- General relevance"

        meta_str = ""
        if metadata:
            meta_str = f"\nDocument metadata: {json.dumps(metadata, default=str)}\n"

        return f"""Analyze this document for relevance to a legal matter.

Case Issues:
{issues_str}
{meta_str}
Document Text:
{truncated_text}

Provide your analysis in JSON format:
{{
    "relevance": "relevant" | "not_relevant" | "further_review",
    "confidence": 0.0-1.0,
    "issues": ["list of relevant issues"],
    "key_passages": ["important excerpts"],
    "explanation": "brief explanation"
}}"""

    async def _call_bedrock(self, prompt: str) -> str:
        """Call AWS Bedrock Claude for classification."""
        from app.config import get_settings

        settings = get_settings()

        try:
            import boto3

            if not self._bedrock_client:
                self._bedrock_client = create_client(bedrock_factory=lambda: boto3.client(
                    "bedrock-runtime", region_name=settings.aws_region
                ))

            response = self._bedrock_client.converse(
                modelId=settings.bedrock_model_id,
                messages=[{"role": "user", "content": [{"text": prompt}]}],
                inferenceConfig={
                    "maxTokens": 1024,
                    "temperature": settings.bedrock_temperature,
                },
            )
            return response["output"]["message"]["content"][0]["text"]
        except ImportError:
            logger.warning("boto3 not available; returning mock classification")
            return json.dumps({
                "relevance": "further_review",
                "confidence": 0.5,
                "issues": [],
                "key_passages": [],
                "explanation": "Mock classification - boto3 not available",
            })
        except Exception as e:
            logger.error("Bedrock call failed: %s", e)
            raise

    def _parse_classification_response(
        self, response: str, document_id: uuid.UUID
    ) -> RelevanceResult:
        """Parse the JSON classification response from Bedrock."""
        try:
            # Find JSON in response
            json_match = re.search(r"\{[\s\S]*\}", response)
            if json_match:
                data = json.loads(json_match.group())
            else:
                data = json.loads(response)

            return RelevanceResult(
                document_id=document_id,
                relevance=data.get("relevance", "further_review"),
                confidence=float(data.get("confidence", 0.5)),
                issues=data.get("issues", []),
                key_passages=[
                    {"text": p, "issue": "extracted", "relevance_score": 0.7}
                    for p in data.get("key_passages", [])
                ],
                explanation=data.get("explanation", ""),
            )
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning("Failed to parse classification response: %s", e)
            return RelevanceResult(
                document_id=document_id,
                relevance="further_review",
                confidence=0.0,
                explanation=f"Parse error: {response[:200]}",
            )
