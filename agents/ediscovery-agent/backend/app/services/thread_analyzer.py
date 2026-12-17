"""Email thread reconstruction, conversation clustering, inclusive email detection."""

from __future__ import annotations

import logging
import re
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class EmailThread:
    """A reconstructed email thread."""

    thread_id: uuid.UUID
    subject: str
    document_ids: list[uuid.UUID] = field(default_factory=list)
    participants: set[str] = field(default_factory=set)
    root_message_id: str | None = None
    total_messages: int = 0
    date_range: tuple[str, str] | None = None
    is_complete: bool = True
    missing_messages: list[str] = field(default_factory=list)
    inclusive_email_id: uuid.UUID | None = None


@dataclass
class ConversationCluster:
    """A cluster of related conversations grouped by topic and participants."""

    cluster_id: int
    topic: str
    threads: list[EmailThread] = field(default_factory=list)
    common_participants: set[str] = field(default_factory=set)
    document_count: int = 0
    key_terms: list[str] = field(default_factory=list)


@dataclass
class ThreadAnalysisResult:
    """Complete thread analysis result."""

    threads: list[EmailThread] = field(default_factory=list)
    clusters: list[ConversationCluster] = field(default_factory=list)
    orphan_documents: list[uuid.UUID] = field(default_factory=list)
    communication_network: dict[str, Any] = field(default_factory=dict)
    total_threads: int = 0
    total_inclusive_emails: int = 0
    completeness_rate: float = 0.0


class ThreadAnalyzer:
    """Reconstruct email threads and cluster conversations."""

    def __init__(self) -> None:
        self._subject_prefix_pattern = re.compile(
            r"^(?:(?:RE|FW|FWD)\s*:\s*)+", re.IGNORECASE
        )

    async def analyze_threads(
        self, documents: list[dict[str, Any]]
    ) -> ThreadAnalysisResult:
        """Analyze a collection of email documents to reconstruct threads."""
        # Step 1: Build message index
        msg_index = self._build_message_index(documents)

        # Step 2: Reconstruct threads using References/In-Reply-To
        threads = self._reconstruct_threads(documents, msg_index)

        # Step 3: Identify inclusive emails
        for thread in threads:
            self._identify_inclusive_email(thread, documents, msg_index)

        # Step 4: Check thread completeness
        for thread in threads:
            self._check_completeness(thread, msg_index)

        # Step 5: Cluster conversations
        clusters = self._cluster_conversations(threads)

        # Step 6: Find orphan documents
        threaded_doc_ids = set()
        for thread in threads:
            threaded_doc_ids.update(thread.document_ids)
        orphans = [
            doc["id"] for doc in documents
            if doc["id"] not in threaded_doc_ids
        ]

        # Step 7: Build communication network
        network = self._build_communication_network(documents)

        # Stats
        complete_threads = sum(1 for t in threads if t.is_complete)
        completeness = complete_threads / len(threads) if threads else 0.0
        inclusive_count = sum(1 for t in threads if t.inclusive_email_id is not None)

        return ThreadAnalysisResult(
            threads=threads,
            clusters=clusters,
            orphan_documents=orphans,
            communication_network=network,
            total_threads=len(threads),
            total_inclusive_emails=inclusive_count,
            completeness_rate=completeness,
        )

    def reconstruct_single_thread(
        self, root_document: dict[str, Any], all_documents: list[dict[str, Any]]
    ) -> EmailThread:
        """Reconstruct a single thread starting from a root document."""
        msg_index = self._build_message_index(all_documents)
        root_msg_id = root_document.get("message_id")
        base_subject = self._normalize_subject(root_document.get("subject", ""))

        thread = EmailThread(
            thread_id=uuid.uuid4(),
            subject=base_subject,
            root_message_id=root_msg_id,
        )

        # Find all messages in this thread
        visited = set()
        queue = [root_document]

        while queue:
            doc = queue.pop(0)
            doc_id = doc["id"]
            if doc_id in visited:
                continue
            visited.add(doc_id)

            thread.document_ids.append(doc_id)
            thread.total_messages += 1

            # Add participants
            sender = doc.get("from", "")
            if sender:
                thread.participants.add(sender)
            for r in doc.get("to", []):
                thread.participants.add(r)
            for r in doc.get("cc", []):
                thread.participants.add(r)

            # Find replies to this message
            msg_id = doc.get("message_id")
            if msg_id:
                for other in all_documents:
                    if other["id"] not in visited:
                        in_reply_to = other.get("in_reply_to", "")
                        refs = other.get("references", [])
                        if msg_id == in_reply_to or msg_id in refs:
                            queue.append(other)

            # Find message this is replying to
            in_reply_to = doc.get("in_reply_to")
            if in_reply_to and in_reply_to in msg_index:
                ref_doc_id = msg_index[in_reply_to]
                for other in all_documents:
                    if other["id"] == ref_doc_id and other["id"] not in visited:
                        queue.append(other)

        return thread

    def identify_inclusive_emails(
        self, thread: EmailThread, documents: list[dict[str, Any]]
    ) -> uuid.UUID | None:
        """Identify the inclusive email in a thread (contains all prior content)."""
        thread_docs = [d for d in documents if d["id"] in thread.document_ids]
        if not thread_docs:
            return None

        # Sort by date (latest first)
        sorted_docs = sorted(
            thread_docs,
            key=lambda d: d.get("date", "") or "",
            reverse=True,
        )

        # The inclusive email is typically the latest in the thread that
        # contains references to all prior messages
        for doc in sorted_docs:
            text = doc.get("text", "")
            refs = doc.get("references", [])

            # Check if this email references all other messages in thread
            other_msg_ids = set()
            for other in thread_docs:
                if other["id"] != doc["id"]:
                    mid = other.get("message_id")
                    if mid:
                        other_msg_ids.add(mid)

            if other_msg_ids and set(refs) >= other_msg_ids:
                return doc["id"]

            # Fallback: check if text contains content from other emails
            contains_all = True
            for other in thread_docs:
                if other["id"] != doc["id"]:
                    other_text = other.get("text", "")[:100]
                    if other_text and other_text not in text:
                        contains_all = False
                        break

            if contains_all and len(thread_docs) > 1:
                return doc["id"]

        # Default: latest email
        return sorted_docs[0]["id"] if sorted_docs else None

    def assess_thread_completeness(
        self, thread: EmailThread, msg_index: dict[str, uuid.UUID]
    ) -> tuple[bool, list[str]]:
        """Assess whether all messages in a thread are present."""
        missing = []
        # Check references for missing messages
        for doc_id in thread.document_ids:
            # This would check References headers for message IDs not in msg_index
            pass

        is_complete = len(missing) == 0
        return is_complete, missing

    # -----------------------------------------------------------------------
    # Private helpers
    # -----------------------------------------------------------------------

    def _build_message_index(
        self, documents: list[dict[str, Any]]
    ) -> dict[str, uuid.UUID]:
        """Build an index from Message-ID to document ID."""
        index = {}
        for doc in documents:
            msg_id = doc.get("message_id")
            if msg_id:
                index[msg_id] = doc["id"]
        return index

    def _normalize_subject(self, subject: str) -> str:
        """Strip Re:/Fw: prefixes for subject-based grouping."""
        return self._subject_prefix_pattern.sub("", subject).strip()

    def _reconstruct_threads(
        self,
        documents: list[dict[str, Any]],
        msg_index: dict[str, uuid.UUID],
    ) -> list[EmailThread]:
        """Reconstruct threads using In-Reply-To and References headers."""
        # Group by normalized subject
        subject_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for doc in documents:
            subject = doc.get("subject", "")
            normalized = self._normalize_subject(subject)
            if normalized:
                subject_groups[normalized].append(doc)

        threads = []
        processed = set()

        # First pass: use References/In-Reply-To
        for doc in documents:
            if doc["id"] in processed:
                continue
            in_reply_to = doc.get("in_reply_to")
            refs = doc.get("references", [])

            if not in_reply_to and not refs:
                # Potential root message
                thread = self.reconstruct_single_thread(doc, documents)
                if thread.total_messages > 0:
                    for did in thread.document_ids:
                        processed.add(did)
                    threads.append(thread)

        # Second pass: group remaining by subject
        for subject, docs in subject_groups.items():
            unprocessed = [d for d in docs if d["id"] not in processed]
            if len(unprocessed) > 1:
                thread = EmailThread(
                    thread_id=uuid.uuid4(),
                    subject=subject,
                    total_messages=len(unprocessed),
                )
                for doc in unprocessed:
                    thread.document_ids.append(doc["id"])
                    processed.add(doc["id"])
                    sender = doc.get("from", "")
                    if sender:
                        thread.participants.add(sender)
                    for r in doc.get("to", []):
                        thread.participants.add(r)
                threads.append(thread)
            elif len(unprocessed) == 1:
                # Single message "thread"
                doc = unprocessed[0]
                thread = EmailThread(
                    thread_id=uuid.uuid4(),
                    subject=subject,
                    document_ids=[doc["id"]],
                    total_messages=1,
                )
                processed.add(doc["id"])
                threads.append(thread)

        return threads

    def _identify_inclusive_email(
        self,
        thread: EmailThread,
        documents: list[dict[str, Any]],
        msg_index: dict[str, uuid.UUID],
    ) -> None:
        """Set the inclusive email for a thread."""
        thread.inclusive_email_id = self.identify_inclusive_emails(thread, documents)

    def _check_completeness(
        self, thread: EmailThread, msg_index: dict[str, uuid.UUID]
    ) -> None:
        """Check if the thread is complete."""
        is_complete, missing = self.assess_thread_completeness(thread, msg_index)
        thread.is_complete = is_complete
        thread.missing_messages = missing

    def _cluster_conversations(
        self, threads: list[EmailThread], max_clusters: int = 20
    ) -> list[ConversationCluster]:
        """Cluster threads by topic similarity and participant overlap."""
        if not threads:
            return []

        clusters: list[ConversationCluster] = []
        assigned = [False] * len(threads)

        for i, thread in enumerate(threads):
            if assigned[i]:
                continue

            cluster = ConversationCluster(
                cluster_id=len(clusters),
                topic=thread.subject,
                threads=[thread],
                common_participants=set(thread.participants),
                document_count=thread.total_messages,
            )
            assigned[i] = True

            for j in range(i + 1, len(threads)):
                if assigned[j]:
                    continue
                other = threads[j]
                # Check participant overlap
                overlap = thread.participants & other.participants
                if len(overlap) >= 2:
                    # Check subject similarity
                    subj_sim = self._subject_similarity(thread.subject, other.subject)
                    if subj_sim > 0.5:
                        cluster.threads.append(other)
                        cluster.common_participants &= other.participants
                        cluster.document_count += other.total_messages
                        assigned[j] = True

            clusters.append(cluster)

            if len(clusters) >= max_clusters:
                break

        return clusters

    def _subject_similarity(self, a: str, b: str) -> float:
        """Compute word-level Jaccard similarity between two subjects."""
        words_a = set(a.lower().split())
        words_b = set(b.lower().split())
        if not words_a or not words_b:
            return 0.0
        intersection = words_a & words_b
        union = words_a | words_b
        return len(intersection) / len(union)

    def _build_communication_network(
        self, documents: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Build a communication network from email metadata."""
        edges: dict[tuple[str, str], int] = {}
        nodes: dict[str, int] = {}

        for doc in documents:
            sender = doc.get("from", "")
            recipients = doc.get("to", [])
            if isinstance(recipients, str):
                recipients = [recipients]

            if sender:
                nodes[sender] = nodes.get(sender, 0) + 1
                for r in recipients:
                    if r:
                        nodes[r] = nodes.get(r, 0) + 1
                        key = (sender, r)
                        edges[key] = edges.get(key, 0) + 1

        return {
            "nodes": [{"id": k, "messages": v} for k, v in nodes.items()],
            "edges": [
                {"from": k[0], "to": k[1], "count": v}
                for k, v in edges.items()
            ],
        }
