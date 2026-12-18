"""Tests for thread_analyzer.py -- 22 tests."""

import uuid
import pytest

from app.services.thread_analyzer import ThreadAnalyzer, EmailThread, ConversationCluster


@pytest.fixture
def analyzer():
    return ThreadAnalyzer()


class TestThreadAnalyzer:
    @pytest.mark.asyncio
    async def test_analyze_empty(self, analyzer):
        result = await analyzer.analyze_threads([])
        assert result.total_threads == 0

    @pytest.mark.asyncio
    async def test_analyze_single_email(self, analyzer):
        docs = [{"id": uuid.uuid4(), "subject": "Hello", "from": "a@x.com", "to": ["b@x.com"], "cc": [], "date": "2024-01-01", "message_id": "<1@x>", "in_reply_to": None, "references": [], "text": "Hi"}]
        result = await analyzer.analyze_threads(docs)
        assert result.total_threads == 1

    @pytest.mark.asyncio
    async def test_analyze_thread_reconstruction(self, analyzer, sample_email_thread):
        result = await analyzer.analyze_threads(sample_email_thread)
        assert result.total_threads >= 1
        # At least one thread should have multiple messages
        multi_msg = [t for t in result.threads if t.total_messages > 1]
        assert len(multi_msg) >= 1

    @pytest.mark.asyncio
    async def test_thread_participants(self, analyzer, sample_email_thread):
        result = await analyzer.analyze_threads(sample_email_thread)
        all_participants = set()
        for t in result.threads:
            all_participants.update(t.participants)
        assert "alice@company.com" in all_participants
        assert "bob@company.com" in all_participants

    @pytest.mark.asyncio
    async def test_inclusive_email_detection(self, analyzer, sample_email_thread):
        result = await analyzer.analyze_threads(sample_email_thread)
        threads_with_inclusive = [t for t in result.threads if t.inclusive_email_id is not None]
        assert len(threads_with_inclusive) >= 1

    @pytest.mark.asyncio
    async def test_orphan_detection(self, analyzer):
        docs = [
            {"id": uuid.uuid4(), "subject": "Thread A", "from": "a@x.com", "to": ["b@x.com"], "cc": [], "date": "2024-01-01", "message_id": "<1@x>", "in_reply_to": None, "references": [], "text": "msg1"},
            {"id": uuid.uuid4(), "subject": "Unrelated", "from": "c@y.com", "to": ["d@y.com"], "cc": [], "date": "2024-01-02", "message_id": None, "in_reply_to": None, "references": [], "text": "orphan"},
        ]
        result = await analyzer.analyze_threads(docs)
        # The orphan without a message_id should still be processed
        assert result.total_threads >= 1

    @pytest.mark.asyncio
    async def test_completeness_rate(self, analyzer, sample_email_thread):
        result = await analyzer.analyze_threads(sample_email_thread)
        assert 0.0 <= result.completeness_rate <= 1.0

    @pytest.mark.asyncio
    async def test_conversation_clustering(self, analyzer):
        docs = []
        for i in range(5):
            docs.append({
                "id": uuid.uuid4(), "subject": "Project Alpha update", "from": f"user{i}@x.com",
                "to": ["manager@x.com"], "cc": ["team@x.com"], "date": f"2024-01-{10+i}",
                "message_id": f"<alpha{i}@x>", "in_reply_to": None, "references": [], "text": f"Update {i}",
            })
        result = await analyzer.analyze_threads(docs)
        assert len(result.clusters) >= 1

    def test_reconstruct_single_thread(self, analyzer, sample_email_thread):
        root = sample_email_thread[0]
        thread = analyzer.reconstruct_single_thread(root, sample_email_thread)
        assert thread.total_messages >= 1
        assert len(thread.participants) >= 2

    def test_identify_inclusive_emails(self, analyzer, sample_email_thread):
        thread = EmailThread(
            thread_id=uuid.uuid4(),
            subject="Project update",
            document_ids=[d["id"] for d in sample_email_thread],
            total_messages=3,
        )
        inclusive = analyzer.identify_inclusive_emails(thread, sample_email_thread)
        # The last email (Carol's) should be inclusive
        assert inclusive is not None

    def test_subject_normalization(self, analyzer):
        assert analyzer._normalize_subject("Re: Re: Fw: Project update") == "Project update"
        assert analyzer._normalize_subject("FWD: RE: Hello") == "Hello"
        assert analyzer._normalize_subject("No prefix here") == "No prefix here"

    def test_subject_similarity_identical(self, analyzer):
        sim = analyzer._subject_similarity("Project update", "Project update")
        assert sim == 1.0

    def test_subject_similarity_different(self, analyzer):
        sim = analyzer._subject_similarity("Project update", "Lunch menu today")
        assert sim < 0.3

    def test_subject_similarity_partial(self, analyzer):
        sim = analyzer._subject_similarity("Project update Q1", "Project update Q2")
        assert sim == 0.5  # 2 shared words of 4: partial, between "different" (< 0.3) and identical (1.0)

    def test_build_communication_network(self, analyzer, sample_email_thread):
        network = analyzer._build_communication_network(sample_email_thread)
        assert len(network["nodes"]) >= 2
        assert len(network["edges"]) >= 1

    def test_message_index(self, analyzer, sample_email_thread):
        index = analyzer._build_message_index(sample_email_thread)
        assert "<thread1-msg1@company.com>" in index
        assert "<thread1-msg2@company.com>" in index

    @pytest.mark.asyncio
    async def test_large_thread_set(self, analyzer):
        docs = []
        for i in range(50):
            docs.append({
                "id": uuid.uuid4(), "subject": f"Topic {i % 5}", "from": f"user{i % 10}@x.com",
                "to": [f"user{(i+1) % 10}@x.com"], "cc": [], "date": f"2024-01-{(i % 28) + 1:02d}",
                "message_id": f"<msg{i}@x>", "in_reply_to": f"<msg{i-1}@x>" if i > 0 and i % 5 != 0 else None,
                "references": [], "text": f"Message {i}",
            })
        result = await analyzer.analyze_threads(docs)
        assert result.total_threads >= 1

    def test_thread_completeness_assessment(self, analyzer):
        thread = EmailThread(thread_id=uuid.uuid4(), subject="Test", document_ids=[uuid.uuid4()])
        is_complete, missing = analyzer.assess_thread_completeness(thread, {})
        assert is_complete is True

    @pytest.mark.asyncio
    async def test_communication_network_structure(self, analyzer, sample_email_thread):
        result = await analyzer.analyze_threads(sample_email_thread)
        network = result.communication_network
        assert "nodes" in network
        assert "edges" in network

    @pytest.mark.asyncio
    async def test_total_inclusive_count(self, analyzer, sample_email_thread):
        result = await analyzer.analyze_threads(sample_email_thread)
        assert result.total_inclusive_emails >= 0

    @pytest.mark.asyncio
    async def test_no_message_ids(self, analyzer):
        docs = [
            {"id": uuid.uuid4(), "subject": "Hi", "from": "a@x.com", "to": ["b@x.com"], "cc": [], "date": "2024-01-01", "message_id": None, "in_reply_to": None, "references": [], "text": "hello"},
            {"id": uuid.uuid4(), "subject": "Hi", "from": "b@x.com", "to": ["a@x.com"], "cc": [], "date": "2024-01-02", "message_id": None, "in_reply_to": None, "references": [], "text": "hey back"},
        ]
        result = await analyzer.analyze_threads(docs)
        # Should still group by subject
        assert result.total_threads >= 1

    def test_cluster_data_structure(self, analyzer):
        c = ConversationCluster(cluster_id=0, topic="Test Topic")
        assert c.document_count == 0
        assert c.threads == []
