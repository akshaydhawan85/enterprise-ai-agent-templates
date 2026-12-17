"""Tests for entity_extractor.py -- 22 tests."""

import uuid
import pytest

from app.services.entity_extractor import Entity, EntityExtractor, ExtractionResult, Relationship


@pytest.fixture
def extractor():
    return EntityExtractor()


class TestEntityExtractor:
    @pytest.mark.asyncio
    async def test_extract_empty(self, extractor, document_id):
        result = await extractor.extract_entities(document_id, "")
        assert result.entities == []

    @pytest.mark.asyncio
    async def test_extract_person_mr(self, extractor, document_id):
        result = await extractor.extract_entities(document_id, "Meeting with Mr. John Smith regarding the case.")
        persons = [e for e in result.entities if e.entity_type == "person"]
        assert any("John Smith" in e.text for e in persons)

    @pytest.mark.asyncio
    async def test_extract_person_dr(self, extractor, document_id):
        result = await extractor.extract_entities(document_id, "Dr. Sarah Johnson presented the findings.")
        persons = [e for e in result.entities if e.entity_type == "person"]
        assert any("Sarah Johnson" in e.text for e in persons)

    @pytest.mark.asyncio
    async def test_extract_organization(self, extractor, document_id):
        result = await extractor.extract_entities(document_id, "Acme Corp announced the merger with Widget Inc today.")
        orgs = [e for e in result.entities if e.entity_type == "organization"]
        assert len(orgs) >= 1

    @pytest.mark.asyncio
    async def test_extract_date_slash(self, extractor, document_id):
        result = await extractor.extract_entities(document_id, "The contract was signed on 03/15/2024.")
        dates = [e for e in result.entities if e.entity_type == "date"]
        assert any("03/15/2024" in e.text for e in dates)

    @pytest.mark.asyncio
    async def test_extract_date_iso(self, extractor, document_id):
        result = await extractor.extract_entities(document_id, "Effective date: 2024-03-15.")
        dates = [e for e in result.entities if e.entity_type == "date"]
        assert any("2024-03-15" in e.text for e in dates)

    @pytest.mark.asyncio
    async def test_extract_date_long(self, extractor, document_id):
        result = await extractor.extract_entities(document_id, "The hearing is on January 15, 2024.")
        dates = [e for e in result.entities if e.entity_type == "date"]
        assert len(dates) >= 1

    @pytest.mark.asyncio
    async def test_extract_monetary(self, extractor, document_id):
        result = await extractor.extract_entities(document_id, "Damages of $2,500,000.00 were awarded.")
        money = [e for e in result.entities if e.entity_type == "monetary"]
        assert len(money) >= 1

    @pytest.mark.asyncio
    async def test_extract_monetary_millions(self, extractor, document_id):
        result = await extractor.extract_entities(document_id, "Revenue was $45 million this quarter.")
        money = [e for e in result.entities if e.entity_type == "monetary"]
        assert len(money) >= 1

    @pytest.mark.asyncio
    async def test_extract_email_address(self, extractor, document_id):
        result = await extractor.extract_entities(document_id, "Contact john@acmecorp.com for details.")
        emails = [e for e in result.entities if e.entity_type == "email"]
        assert any("john@acmecorp.com" in e.text for e in emails)

    @pytest.mark.asyncio
    async def test_extract_from_metadata(self, extractor, document_id, email_metadata):
        result = await extractor.extract_entities(document_id, "Body text.", email_metadata)
        persons = [e for e in result.entities if e.entity_type == "person"]
        assert any("john.manager@acmecorp.com" in e.text for e in persons)

    @pytest.mark.asyncio
    async def test_extract_key_terms(self, extractor, document_id):
        text = "The contract breach involved significant damages. The breach was material."
        result = await extractor.extract_entities(document_id, text)
        assert "breach" in result.key_terms or "contract" in result.key_terms

    @pytest.mark.asyncio
    async def test_relationships_from_email(self, extractor, document_id, email_metadata):
        result = await extractor.extract_entities(document_id, "Content.", email_metadata)
        comms = [r for r in result.relationships if r.relationship_type == "communicated_with"]
        assert len(comms) >= 1

    @pytest.mark.asyncio
    async def test_timeline_events(self, extractor, document_id):
        text = "On 03/15/2024, John Smith filed the complaint. On 04/01/2024, the response was due."
        result = await extractor.extract_entities(document_id, text)
        assert len(result.timeline_events) >= 2

    @pytest.mark.asyncio
    async def test_communication_pattern(self, extractor, document_id, email_metadata):
        result = await extractor.extract_entities(document_id, "Text.", email_metadata)
        assert result.communication_pattern.get("sender") == "john.manager@acmecorp.com"

    @pytest.mark.asyncio
    async def test_deduplication(self, extractor, document_id):
        text = "Mr. John Smith met Mr. John Smith at the office."
        result = await extractor.extract_entities(document_id, text)
        persons = [e for e in result.entities if e.entity_type == "person" and "John Smith" in e.text]
        assert len(persons) == 1  # Deduped

    def test_build_entity_graph(self, extractor):
        results = [
            ExtractionResult(
                document_id=uuid.uuid4(),
                entities=[Entity(text="Alice", entity_type="person"), Entity(text="Acme Corp", entity_type="organization")],
                relationships=[Relationship(source="Alice", target="Acme Corp", relationship_type="works_at")],
            ),
        ]
        graph = extractor.build_entity_graph(results)
        assert "alice" in graph["nodes"]
        assert len(graph["edges"]) == 1

    def test_build_timeline(self, extractor):
        from app.services.entity_extractor import TimelineEvent
        results = [
            ExtractionResult(
                document_id=uuid.uuid4(),
                timeline_events=[TimelineEvent(date="2024-01-01", description="Event 1"), TimelineEvent(date="2024-02-01", description="Event 2")],
            ),
        ]
        timeline = extractor.build_timeline(results)
        assert len(timeline) == 2
        assert timeline[0].date <= timeline[1].date

    def test_communication_network(self, extractor):
        results = [
            ExtractionResult(document_id=uuid.uuid4(), communication_pattern={"sender": "alice@x.com", "recipients": ["bob@x.com"]}),
            ExtractionResult(document_id=uuid.uuid4(), communication_pattern={"sender": "alice@x.com", "recipients": ["bob@x.com", "carol@x.com"]}),
        ]
        network = extractor.analyze_communication_network(results)
        assert network["total_participants"] == 3
        assert len(network["top_senders"]) >= 1

    @pytest.mark.asyncio
    async def test_batch_extraction(self, extractor):
        docs = [
            {"id": uuid.uuid4(), "text": "Mr. John Smith at Acme Corp.", "metadata": {}},
            {"id": uuid.uuid4(), "text": "Payment of $1,000,000 on 2024-01-01.", "metadata": {}},
        ]
        results = await extractor.extract_batch(docs)
        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_securities_entities(self, extractor, document_id, securities_email):
        result = await extractor.extract_entities(document_id, securities_email)
        money = [e for e in result.entities if e.entity_type == "monetary"]
        assert len(money) >= 1

    @pytest.mark.asyncio
    async def test_ip_theft_entities(self, extractor, document_id, ip_theft_email):
        result = await extractor.extract_entities(document_id, ip_theft_email)
        emails = [e for e in result.entities if e.entity_type == "email"]
        assert len(emails) >= 1
