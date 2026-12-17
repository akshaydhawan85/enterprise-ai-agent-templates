"""Document ingestion: text extraction, metadata, dedup (hash + near-dedup)."""

from __future__ import annotations

import hashlib
import os
import re
import struct
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Document, DocumentStatus

settings = get_settings()


class MinHash:
    """MinHash signature for near-duplicate detection using Jaccard similarity."""

    def __init__(self, num_perm: int = 128, seed: int = 42) -> None:
        self.num_perm = num_perm
        self.seed = seed
        self._hash_a = []
        self._hash_b = []
        self._mersenne_prime = (1 << 61) - 1
        self._max_hash = (1 << 32) - 1
        import random

        rng = random.Random(seed)
        for _ in range(num_perm):
            self._hash_a.append(rng.randint(1, self._mersenne_prime - 1))
            self._hash_b.append(rng.randint(0, self._mersenne_prime - 1))
        self.hashvalues = [self._max_hash] * num_perm

    def update(self, token: str) -> None:
        """Add a token (shingle) to the MinHash."""
        h = self._murmurhash(token)
        for i in range(self.num_perm):
            val = ((self._hash_a[i] * h + self._hash_b[i]) % self._mersenne_prime) & self._max_hash
            if val < self.hashvalues[i]:
                self.hashvalues[i] = val

    @staticmethod
    def _murmurhash(key: str) -> int:
        """Simple hash function for tokens."""
        h = hashlib.md5(key.encode("utf-8")).digest()
        return struct.unpack("<I", h[:4])[0]

    @staticmethod
    def jaccard(a: "MinHash", b: "MinHash") -> float:
        """Estimate Jaccard similarity between two MinHash signatures."""
        if a.num_perm != b.num_perm:
            raise ValueError("MinHash signatures must have the same num_perm")
        matches = sum(1 for av, bv in zip(a.hashvalues, b.hashvalues) if av == bv)
        return matches / a.num_perm


class DocumentProcessor:
    """Handles document ingestion, text extraction, metadata, and deduplication."""

    def __init__(self) -> None:
        self.supported_extensions = set(settings.supported_extensions)
        self.near_dedup_threshold = settings.near_dedup_threshold
        self.num_perm = settings.minhash_num_perm

    async def ingest_document(
        self,
        db: AsyncSession,
        matter_id: uuid.UUID,
        file_name: str,
        content: bytes,
        custodian_id: uuid.UUID | None = None,
        parent_id: uuid.UUID | None = None,
        family_id: uuid.UUID | None = None,
    ) -> Document:
        """Ingest a single document: extract text, compute hashes, check dedup."""
        ext = self._get_extension(file_name)
        text = self.extract_text(content, ext)
        metadata = self.extract_metadata(content, ext, file_name)

        md5 = hashlib.md5(content).hexdigest()
        sha256 = hashlib.sha256(content).hexdigest()

        # Exact dedup check
        is_duplicate = False
        duplicate_of_id = None
        existing = await db.execute(
            select(Document).where(
                Document.matter_id == matter_id,
                Document.sha256_hash == sha256,
            )
        )
        existing_doc = existing.scalar_one_or_none()
        if existing_doc:
            is_duplicate = True
            duplicate_of_id = existing_doc.id

        doc = Document(
            matter_id=matter_id,
            custodian_id=custodian_id,
            family_id=family_id or uuid.uuid4(),
            parent_id=parent_id,
            file_name=file_name,
            file_path=None,
            file_extension=ext,
            file_size_bytes=len(content),
            extracted_text=text,
            text_length=len(text) if text else 0,
            page_count=metadata.get("page_count"),
            md5_hash=md5,
            sha256_hash=sha256,
            is_duplicate=is_duplicate,
            duplicate_of_id=duplicate_of_id,
            author=metadata.get("author"),
            title=metadata.get("title"),
            email_subject=metadata.get("subject"),
            email_from=metadata.get("from"),
            email_to=metadata.get("to"),
            email_cc=metadata.get("cc"),
            email_bcc=metadata.get("bcc"),
            email_date=metadata.get("date"),
            email_message_id=metadata.get("message_id"),
            email_in_reply_to=metadata.get("in_reply_to"),
            email_references=metadata.get("references"),
            metadata_json=metadata,
            status=DocumentStatus.PENDING_REVIEW if not is_duplicate else DocumentStatus.INGESTED,
        )
        db.add(doc)
        await db.flush()
        await db.refresh(doc)
        return doc

    def extract_text(self, content: bytes, extension: str) -> str:
        """Extract text from document content based on file type."""
        if extension in (".txt", ".csv"):
            return self._extract_plaintext(content)
        elif extension == ".html":
            return self._extract_html(content)
        elif extension == ".eml":
            return self._extract_email(content)
        elif extension == ".json":
            return self._extract_json(content)
        elif extension == ".pdf":
            return self._extract_pdf_stub(content)
        elif extension in (".docx", ".xlsx", ".pptx"):
            return self._extract_office_stub(content, extension)
        elif extension == ".msg":
            return self._extract_msg_stub(content)
        else:
            # Best-effort: try UTF-8 decode
            try:
                return content.decode("utf-8", errors="replace")
            except Exception:
                return ""

    def extract_metadata(self, content: bytes, extension: str, file_name: str) -> dict[str, Any]:
        """Extract metadata from document content."""
        metadata: dict[str, Any] = {
            "file_name": file_name,
            "file_size": len(content),
            "extension": extension,
        }

        if extension in (".eml",):
            email_meta = self._parse_email_headers(content)
            metadata.update(email_meta)
        elif extension == ".json":
            json_meta = self._parse_json_metadata(content)
            metadata.update(json_meta)

        return metadata

    def compute_minhash(self, text: str, shingle_size: int = 3) -> MinHash:
        """Compute MinHash signature from text using word-level shingles."""
        words = text.lower().split()
        mh = MinHash(num_perm=self.num_perm)
        for i in range(len(words) - shingle_size + 1):
            shingle = " ".join(words[i : i + shingle_size])
            mh.update(shingle)
        return mh

    def check_near_duplicate(self, text_a: str, text_b: str) -> tuple[bool, float]:
        """Check if two documents are near-duplicates using MinHash."""
        mh_a = self.compute_minhash(text_a)
        mh_b = self.compute_minhash(text_b)
        similarity = MinHash.jaccard(mh_a, mh_b)
        return similarity >= self.near_dedup_threshold, similarity

    async def find_near_duplicates(
        self, db: AsyncSession, matter_id: uuid.UUID, document: Document
    ) -> list[tuple[uuid.UUID, float]]:
        """Find near-duplicate documents within the same matter."""
        if not document.extracted_text:
            return []

        result = await db.execute(
            select(Document).where(
                Document.matter_id == matter_id,
                Document.id != document.id,
                Document.extracted_text.isnot(None),
                Document.is_duplicate == False,
            )
        )
        candidates = result.scalars().all()
        source_mh = self.compute_minhash(document.extracted_text)

        near_dupes = []
        for cand in candidates:
            if cand.extracted_text:
                cand_mh = self.compute_minhash(cand.extracted_text)
                sim = MinHash.jaccard(source_mh, cand_mh)
                if sim >= self.near_dedup_threshold:
                    near_dupes.append((cand.id, sim))

        return sorted(near_dupes, key=lambda x: x[1], reverse=True)

    def group_family(self, email_doc: Document, attachments: list[Document]) -> uuid.UUID:
        """Assign a shared family_id to an email and its attachments."""
        fam_id = email_doc.family_id or uuid.uuid4()
        email_doc.family_id = fam_id
        for att in attachments:
            att.family_id = fam_id
            att.parent_id = email_doc.id
        return fam_id

    # -----------------------------------------------------------------------
    # Private extraction helpers
    # -----------------------------------------------------------------------

    @staticmethod
    def _get_extension(file_name: str) -> str:
        _, ext = os.path.splitext(file_name.lower())
        return ext

    @staticmethod
    def _extract_plaintext(content: bytes) -> str:
        return content.decode("utf-8", errors="replace")

    @staticmethod
    def _extract_html(content: bytes) -> str:
        text = content.decode("utf-8", errors="replace")
        # Strip HTML tags
        clean = re.sub(r"<[^>]+>", " ", text)
        clean = re.sub(r"\s+", " ", clean).strip()
        return clean

    @staticmethod
    def _extract_email(content: bytes) -> str:
        """Extract text from .eml format."""
        text = content.decode("utf-8", errors="replace")
        # Simple extraction: split headers from body at first double newline
        parts = text.split("\n\n", 1)
        if len(parts) == 2:
            return parts[1].strip()
        return text

    @staticmethod
    def _extract_json(content: bytes) -> str:
        import json

        try:
            data = json.loads(content)
            if isinstance(data, dict):
                text_parts = []
                for key, value in data.items():
                    text_parts.append(f"{key}: {value}")
                return "\n".join(text_parts)
            elif isinstance(data, list):
                return "\n".join(str(item) for item in data)
            return str(data)
        except json.JSONDecodeError:
            return content.decode("utf-8", errors="replace")

    @staticmethod
    def _extract_pdf_stub(content: bytes) -> str:
        """Stub for PDF extraction; in production, use pdfplumber or PyMuPDF."""
        return "[PDF content - extraction requires pdfplumber/PyMuPDF]"

    @staticmethod
    def _extract_office_stub(content: bytes, ext: str) -> str:
        """Stub for Office document extraction; in production, use python-docx / openpyxl."""
        type_map = {".docx": "Word", ".xlsx": "Excel", ".pptx": "PowerPoint"}
        doc_type = type_map.get(ext, "Office")
        return f"[{doc_type} content - extraction requires python-docx/openpyxl/python-pptx]"

    @staticmethod
    def _extract_msg_stub(content: bytes) -> str:
        """Stub for .msg extraction; in production, use extract-msg."""
        return "[MSG content - extraction requires extract-msg]"

    @staticmethod
    def _parse_email_headers(content: bytes) -> dict[str, Any]:
        """Parse email headers from .eml content."""
        text = content.decode("utf-8", errors="replace")
        headers, _, body = text.partition("\n\n")
        meta: dict[str, Any] = {}

        for line in headers.split("\n"):
            if line.startswith("From:"):
                meta["from"] = line[5:].strip()
            elif line.startswith("To:"):
                meta["to"] = [addr.strip() for addr in line[3:].split(",")]
            elif line.startswith("Cc:"):
                meta["cc"] = [addr.strip() for addr in line[3:].split(",")]
            elif line.startswith("Bcc:"):
                meta["bcc"] = [addr.strip() for addr in line[4:].split(",")]
            elif line.startswith("Subject:"):
                meta["subject"] = line[8:].strip()
            elif line.startswith("Date:"):
                meta["date_str"] = line[5:].strip()
            elif line.startswith("Message-ID:"):
                meta["message_id"] = line[11:].strip()
            elif line.startswith("In-Reply-To:"):
                meta["in_reply_to"] = line[12:].strip()
            elif line.startswith("References:"):
                meta["references"] = line[11:].strip().split()

        return meta

    @staticmethod
    def _parse_json_metadata(content: bytes) -> dict[str, Any]:
        """Parse metadata from JSON chat logs (Teams/Slack format)."""
        import json

        try:
            data = json.loads(content)
            if isinstance(data, dict):
                return {
                    "title": data.get("channel", data.get("title", "")),
                    "author": data.get("sender", data.get("user", "")),
                }
        except json.JSONDecodeError:
            pass
        return {}
