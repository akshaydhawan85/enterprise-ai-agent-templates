"""Named entity recognition, relationship extraction, and timeline construction."""

from __future__ import annotations

import json
import logging
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class Entity:
    """A named entity extracted from a document."""

    text: str
    entity_type: str  # person, organization, location, date, monetary, key_term
    start: int = 0
    end: int = 0
    confidence: float = 0.8
    normalized: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Relationship:
    """A relationship between two entities."""

    source: str
    target: str
    relationship_type: str  # communicated_with, works_at, mentioned_in, paid_to
    document_id: uuid.UUID | None = None
    context: str = ""
    weight: float = 1.0


@dataclass
class TimelineEvent:
    """An event extracted for timeline construction."""

    date: str
    description: str
    document_id: uuid.UUID | None = None
    entities_involved: list[str] = field(default_factory=list)
    event_type: str = "general"


@dataclass
class ExtractionResult:
    """Complete entity extraction result for a document."""

    document_id: uuid.UUID
    entities: list[Entity] = field(default_factory=list)
    relationships: list[Relationship] = field(default_factory=list)
    timeline_events: list[TimelineEvent] = field(default_factory=list)
    key_terms: list[str] = field(default_factory=list)
    communication_pattern: dict[str, Any] = field(default_factory=dict)


class EntityExtractor:
    """Extract named entities, relationships, and timelines from documents."""

    # Regex patterns for rule-based NER
    PERSON_PATTERNS = [
        r"\b(?:Mr|Mrs|Ms|Dr|Prof|Hon)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+",
        r"\b[A-Z][a-z]+\s+[A-Z]\.\s+[A-Z][a-z]+",
    ]
    ORG_PATTERNS = [
        r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\s+(?:Inc|Corp|LLC|LLP|Ltd|Co|Group|Partners|Associates|Bank|Fund)\.?\b",
        r"\b(?:Department|Division|Bureau|Office|Committee)\s+of\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*",
    ]
    DATE_PATTERNS = [
        r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",
        r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}\b",
        r"\b\d{4}-\d{2}-\d{2}\b",
    ]
    MONEY_PATTERNS = [
        r"\$\s?\d{1,3}(?:,\d{3})*(?:\.\d{2})?(?:\s*(?:million|billion|thousand|M|B|K))?\b",
        r"\b\d{1,3}(?:,\d{3})*(?:\.\d{2})?\s*(?:USD|EUR|GBP)\b",
    ]
    EMAIL_PATTERN = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"

    def __init__(self) -> None:
        self._bedrock_client = None

    async def extract_entities(
        self,
        document_id: uuid.UUID,
        text: str,
        metadata: dict[str, Any] | None = None,
    ) -> ExtractionResult:
        """Extract all entities from a document."""
        if not text or not text.strip():
            return ExtractionResult(document_id=document_id)

        # Rule-based extraction
        entities = self._extract_entities_regex(text)

        # Extract from metadata
        if metadata:
            entities.extend(self._extract_entities_from_metadata(metadata))

        # Extract key terms
        key_terms = self._extract_key_terms(text)

        # Build relationships from communication metadata
        relationships = self._build_relationships(document_id, metadata, entities)

        # Build timeline events
        timeline = self._extract_timeline_events(document_id, text, entities)

        # Communication pattern
        comm_pattern = self._analyze_communication_pattern(metadata)

        # Deduplicate entities
        entities = self._deduplicate_entities(entities)

        return ExtractionResult(
            document_id=document_id,
            entities=entities,
            relationships=relationships,
            timeline_events=timeline,
            key_terms=key_terms,
            communication_pattern=comm_pattern,
        )

    async def extract_batch(
        self, documents: list[dict[str, Any]]
    ) -> list[ExtractionResult]:
        """Extract entities from a batch of documents."""
        results = []
        for doc in documents:
            result = await self.extract_entities(
                document_id=doc["id"],
                text=doc["text"],
                metadata=doc.get("metadata"),
            )
            results.append(result)
        return results

    def build_entity_graph(
        self, extraction_results: list[ExtractionResult]
    ) -> dict[str, Any]:
        """Build an entity relationship graph from multiple extraction results."""
        nodes: dict[str, dict[str, Any]] = {}
        edges: list[dict[str, Any]] = []

        for result in extraction_results:
            for entity in result.entities:
                key = entity.normalized or entity.text.lower()
                if key not in nodes:
                    nodes[key] = {
                        "name": entity.text,
                        "type": entity.entity_type,
                        "mentions": 0,
                        "documents": set(),
                    }
                nodes[key]["mentions"] += 1
                nodes[key]["documents"].add(str(result.document_id))

            for rel in result.relationships:
                edges.append({
                    "source": rel.source.lower(),
                    "target": rel.target.lower(),
                    "type": rel.relationship_type,
                    "document_id": str(rel.document_id),
                    "weight": rel.weight,
                })

        # Convert sets to lists for JSON
        for node in nodes.values():
            node["documents"] = list(node["documents"])

        return {"nodes": nodes, "edges": edges}

    def build_timeline(
        self, extraction_results: list[ExtractionResult]
    ) -> list[TimelineEvent]:
        """Aggregate and sort timeline events from multiple documents."""
        all_events = []
        for result in extraction_results:
            all_events.extend(result.timeline_events)

        # Sort by date
        return sorted(all_events, key=lambda e: e.date)

    def analyze_communication_network(
        self, extraction_results: list[ExtractionResult]
    ) -> dict[str, Any]:
        """Analyze communication patterns across documents."""
        comm_counts: dict[str, dict[str, int]] = {}  # from -> to -> count
        participant_docs: dict[str, int] = {}

        for result in extraction_results:
            pattern = result.communication_pattern
            sender = pattern.get("sender", "")
            recipients = pattern.get("recipients", [])

            if sender:
                participant_docs[sender] = participant_docs.get(sender, 0) + 1
                if sender not in comm_counts:
                    comm_counts[sender] = {}
                for recipient in recipients:
                    participant_docs[recipient] = participant_docs.get(recipient, 0) + 1
                    comm_counts[sender][recipient] = comm_counts[sender].get(recipient, 0) + 1

        # Find top communicators
        top_senders = sorted(
            ((k, sum(v.values())) for k, v in comm_counts.items()),
            key=lambda x: x[1],
            reverse=True,
        )[:20]

        # Find strongest connections
        connections = []
        for sender, recipients in comm_counts.items():
            for recipient, count in recipients.items():
                connections.append({"from": sender, "to": recipient, "count": count})
        connections.sort(key=lambda x: x["count"], reverse=True)

        return {
            "total_participants": len(participant_docs),
            "top_senders": [{"name": k, "count": v} for k, v in top_senders],
            "top_connections": connections[:20],
            "participant_document_counts": participant_docs,
        }

    # -----------------------------------------------------------------------
    # Private helpers
    # -----------------------------------------------------------------------

    def _extract_entities_regex(self, text: str) -> list[Entity]:
        """Extract entities using regex patterns."""
        entities = []

        for pattern in self.PERSON_PATTERNS:
            for match in re.finditer(pattern, text):
                entities.append(Entity(
                    text=match.group().strip(),
                    entity_type="person",
                    start=match.start(),
                    end=match.end(),
                    confidence=0.7,
                    normalized=match.group().strip().lower(),
                ))

        for pattern in self.ORG_PATTERNS:
            for match in re.finditer(pattern, text):
                entities.append(Entity(
                    text=match.group().strip(),
                    entity_type="organization",
                    start=match.start(),
                    end=match.end(),
                    confidence=0.7,
                    normalized=match.group().strip().lower(),
                ))

        for pattern in self.DATE_PATTERNS:
            for match in re.finditer(pattern, text):
                entities.append(Entity(
                    text=match.group().strip(),
                    entity_type="date",
                    start=match.start(),
                    end=match.end(),
                    confidence=0.85,
                    normalized=match.group().strip(),
                ))

        for pattern in self.MONEY_PATTERNS:
            for match in re.finditer(pattern, text):
                entities.append(Entity(
                    text=match.group().strip(),
                    entity_type="monetary",
                    start=match.start(),
                    end=match.end(),
                    confidence=0.9,
                    normalized=match.group().strip(),
                ))

        for match in re.finditer(self.EMAIL_PATTERN, text):
            entities.append(Entity(
                text=match.group(),
                entity_type="email",
                start=match.start(),
                end=match.end(),
                confidence=0.95,
                normalized=match.group().lower(),
            ))

        return entities

    def _extract_entities_from_metadata(self, metadata: dict[str, Any]) -> list[Entity]:
        """Extract entities from document metadata."""
        entities = []
        sender = metadata.get("from", "")
        if sender:
            entities.append(Entity(
                text=sender, entity_type="person", confidence=0.95, normalized=sender.lower()
            ))

        for field_name in ("to", "cc", "bcc"):
            recipients = metadata.get(field_name, [])
            if isinstance(recipients, str):
                recipients = [recipients]
            for r in recipients:
                if r:
                    entities.append(Entity(
                        text=r, entity_type="person", confidence=0.90, normalized=r.lower()
                    ))

        author = metadata.get("author", "")
        if author:
            entities.append(Entity(
                text=author, entity_type="person", confidence=0.85, normalized=author.lower()
            ))

        return entities

    def _extract_key_terms(self, text: str, top_n: int = 20) -> list[str]:
        """Extract key terms from text using TF-based scoring."""
        words = re.findall(r"\b[a-zA-Z]{4,}\b", text.lower())
        # Simple stopwords
        stopwords = {
            "that", "this", "with", "from", "have", "been", "will", "were",
            "they", "their", "them", "than", "then", "when", "what", "which",
            "where", "would", "could", "should", "about", "after", "before",
            "other", "some", "also", "more", "most", "very", "just", "only",
        }
        freq: dict[str, int] = {}
        for w in words:
            if w not in stopwords:
                freq[w] = freq.get(w, 0) + 1
        sorted_terms = sorted(freq.items(), key=lambda x: x[1], reverse=True)
        return [t for t, _ in sorted_terms[:top_n]]

    def _build_relationships(
        self,
        document_id: uuid.UUID,
        metadata: dict[str, Any] | None,
        entities: list[Entity],
    ) -> list[Relationship]:
        """Build relationships between extracted entities."""
        relationships = []

        if metadata:
            sender = metadata.get("from", "")
            recipients = metadata.get("to", [])
            if isinstance(recipients, str):
                recipients = [recipients]

            for recipient in recipients:
                if sender and recipient:
                    relationships.append(Relationship(
                        source=sender,
                        target=recipient,
                        relationship_type="communicated_with",
                        document_id=document_id,
                        weight=1.0,
                    ))

            cc_list = metadata.get("cc", [])
            if isinstance(cc_list, str):
                cc_list = [cc_list]
            for cc in cc_list:
                if sender and cc:
                    relationships.append(Relationship(
                        source=sender,
                        target=cc,
                        relationship_type="communicated_with",
                        document_id=document_id,
                        weight=0.5,
                    ))

        # Co-occurrence relationships between entities in same document
        persons = [e for e in entities if e.entity_type == "person"]
        orgs = [e for e in entities if e.entity_type == "organization"]
        for person in persons:
            for org in orgs:
                relationships.append(Relationship(
                    source=person.text,
                    target=org.text,
                    relationship_type="mentioned_with",
                    document_id=document_id,
                    weight=0.3,
                ))

        return relationships

    def _extract_timeline_events(
        self, document_id: uuid.UUID, text: str, entities: list[Entity]
    ) -> list[TimelineEvent]:
        """Extract timeline events from text and date entities."""
        events = []
        date_entities = [e for e in entities if e.entity_type == "date"]

        for date_entity in date_entities:
            # Get surrounding context for the event description
            start = max(0, date_entity.start - 100)
            end = min(len(text), date_entity.end + 100)
            context = text[start:end].strip()

            # Find involved entities near this date
            involved = []
            for e in entities:
                if e.entity_type in ("person", "organization"):
                    if abs(e.start - date_entity.start) < 200:
                        involved.append(e.text)

            events.append(TimelineEvent(
                date=date_entity.text,
                description=context,
                document_id=document_id,
                entities_involved=involved,
            ))

        return events

    def _analyze_communication_pattern(
        self, metadata: dict[str, Any] | None
    ) -> dict[str, Any]:
        """Analyze communication pattern from email metadata."""
        if not metadata:
            return {}

        sender = metadata.get("from", "")
        to_list = metadata.get("to", [])
        cc_list = metadata.get("cc", [])
        if isinstance(to_list, str):
            to_list = [to_list]
        if isinstance(cc_list, str):
            cc_list = [cc_list]

        return {
            "sender": sender,
            "recipients": to_list + cc_list,
            "direct_recipients": to_list,
            "cc_recipients": cc_list,
            "total_recipients": len(to_list) + len(cc_list),
            "subject": metadata.get("subject", ""),
        }

    def _deduplicate_entities(self, entities: list[Entity]) -> list[Entity]:
        """Remove duplicate entities by normalized form."""
        seen: dict[str, Entity] = {}
        for entity in entities:
            key = f"{entity.entity_type}:{entity.normalized or entity.text.lower()}"
            if key not in seen or entity.confidence > seen[key].confidence:
                seen[key] = entity
        return list(seen.values())
