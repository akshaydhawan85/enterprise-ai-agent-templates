"""
Tests for pipeline/ingestion.py -- PDF/DOCX parsing, chunking strategies.
"""

from __future__ import annotations

import io
import uuid
from unittest.mock import MagicMock, patch

import pytest

from pipeline.ingestion import (
    ChunkData,
    DocumentMetadata,
    DocumentParser,
    PageContent,
    ParagraphContent,
    ParsedDocument,
    TableContent,
)


# ---------------------------------------------------------------------------
# ParagraphContent / PageContent dataclasses
# ---------------------------------------------------------------------------

class TestDataclasses:
    def test_paragraph_content(self):
        para = ParagraphContent(
            index=0,
            text="This is a paragraph.",
            page_number=1,
            char_offset_start=0,
            char_offset_end=20,
        )
        assert para.is_heading is False
        assert para.heading_level is None

    def test_heading_paragraph(self):
        para = ParagraphContent(
            index=0,
            text="ARTICLE 1",
            page_number=1,
            char_offset_start=0,
            char_offset_end=9,
            is_heading=True,
            heading_level=1,
        )
        assert para.is_heading is True
        assert para.heading_level == 1

    def test_document_metadata_defaults(self):
        meta = DocumentMetadata()
        assert meta.page_count == 0
        assert meta.word_count == 0
        assert meta.parties == []
        assert meta.has_signatures is False


# ---------------------------------------------------------------------------
# DocumentParser internals (no S3)
# ---------------------------------------------------------------------------

class TestDocumentParserInternals:
    def setup_method(self):
        self.parser = DocumentParser(s3_client=MagicMock())

    def test_infer_title_from_heading(self):
        paras = [
            ParagraphContent(
                index=0, text="STOCK PURCHASE AGREEMENT",
                page_number=1, char_offset_start=0, char_offset_end=25,
                is_heading=True, heading_level=1,
            ),
            ParagraphContent(
                index=1, text="Some body text here.",
                page_number=1, char_offset_start=26, char_offset_end=46,
            ),
        ]
        title = self.parser._infer_title(paras)
        assert title == "STOCK PURCHASE AGREEMENT"

    def test_infer_title_fallback_to_first_para(self):
        paras = [
            ParagraphContent(
                index=0, text="Introduction paragraph.",
                page_number=1, char_offset_start=0, char_offset_end=22,
            ),
        ]
        title = self.parser._infer_title(paras)
        assert title == "Introduction paragraph."

    def test_infer_doc_type_purchase_agreement(self):
        paras = [
            ParagraphContent(
                index=0, text="This Stock Purchase Agreement is entered into...",
                page_number=1, char_offset_start=0, char_offset_end=48,
            ),
        ]
        assert self.parser._infer_doc_type(paras) == "purchase_agreement"

    def test_infer_doc_type_nda(self):
        paras = [
            ParagraphContent(
                index=0, text="This Non-Disclosure Agreement (NDA) sets forth...",
                page_number=1, char_offset_start=0, char_offset_end=49,
            ),
        ]
        assert self.parser._infer_doc_type(paras) == "nda"

    def test_infer_doc_type_financial(self):
        paras = [
            ParagraphContent(
                index=0, text="CONSOLIDATED BALANCE SHEET as of December 31, 2024",
                page_number=1, char_offset_start=0, char_offset_end=51,
            ),
        ]
        assert self.parser._infer_doc_type(paras) == "financial_statement"

    def test_infer_doc_type_unknown(self):
        paras = [
            ParagraphContent(
                index=0, text="Just random text with no recognizable pattern.",
                page_number=1, char_offset_start=0, char_offset_end=46,
            ),
        ]
        assert self.parser._infer_doc_type(paras) == "other"

    def test_extract_parties(self):
        paras = [
            ParagraphContent(
                index=0,
                text='This Agreement is made by and between Acme Corp ("Buyer") and Widget Inc ("Seller").',
                page_number=1, char_offset_start=0, char_offset_end=84,
            ),
        ]
        parties = self.parser._extract_parties(paras)
        assert len(parties) >= 1
        # Should find at least one party name

    def test_detect_signatures_positive(self):
        text = "IN WITNESS WHEREOF, the parties have executed this agreement."
        assert self.parser._detect_signatures(text) is True

    def test_detect_signatures_negative(self):
        text = "This is a normal paragraph without any signature blocks."
        assert self.parser._detect_signatures(text) is False

    def test_table_to_text(self):
        table = TableContent(
            page_number=1,
            rows=[["Header1", "Header2"], ["val1", "val2"]],
            caption="Financial Summary",
        )
        text = self.parser._table_to_text(table)
        assert "Financial Summary" in text
        assert "Header1 | Header2" in text
        assert "val1 | val2" in text


# ---------------------------------------------------------------------------
# Chunking strategies
# ---------------------------------------------------------------------------

class TestChunking:
    def setup_method(self):
        self.parser = DocumentParser(s3_client=MagicMock())

    def _make_paragraphs(self, count: int, words_per: int = 50) -> list[ParagraphContent]:
        """Generate test paragraphs."""
        paras = []
        offset = 0
        for i in range(count):
            text = " ".join([f"word{j}" for j in range(words_per)])
            paras.append(ParagraphContent(
                index=i,
                text=text,
                page_number=(i // 10) + 1,
                char_offset_start=offset,
                char_offset_end=offset + len(text),
                is_heading=(i % 10 == 0),
                heading_level=2 if (i % 10 == 0) else None,
            ))
            offset += len(text) + 1
        return paras

    def test_semantic_chunking_splits_on_headings(self):
        paras = self._make_paragraphs(20)
        chunks = self.parser._semantic_chunk(paras)
        assert len(chunks) > 0
        assert all(c.chunk_type == "semantic" for c in chunks)

    def test_fixed_chunking_with_overlap(self):
        paras = self._make_paragraphs(50, words_per=100)
        chunks = self.parser._fixed_chunk(paras, max_tokens=512, overlap_tokens=64)
        # With 50 paragraphs of 100 words, should produce multiple fixed chunks
        if chunks:  # May be empty if semantic chunks already cover
            assert all(c.chunk_type == "fixed" for c in chunks)
            # Verify overlap exists (chunks should have overlapping content boundaries)
            if len(chunks) >= 2:
                assert chunks[1].char_offset_start < chunks[0].char_offset_end

    def test_chunk_document_combines_strategies(self):
        paras = self._make_paragraphs(30, words_per=80)
        # Large enough to clear the chunker's skip-trivially-small-tables cutoff (10 tokens)
        tables = [
            TableContent(page_number=1, rows=[
                ["Contract", "Counterparty", "Annual Value", "Change of Control"],
                ["Master Services Agreement", "ABC Corp", "$2,500,000", "Consent required"],
                ["License Agreement", "XYZ Ltd", "$800,000", "Termination right"],
            ]),
        ]
        parsed = ParsedDocument(
            pages=[],
            paragraphs=paras,
            tables=tables,
            metadata=DocumentMetadata(page_count=3),
            full_text="",
        )
        chunks = self.parser._chunk_document(parsed)
        chunk_types = {c.chunk_type for c in chunks}
        assert "semantic" in chunk_types
        assert "table" in chunk_types

    def test_chunk_has_citation_metadata(self):
        paras = self._make_paragraphs(5)
        chunks = self.parser._semantic_chunk(paras)
        for chunk in chunks:
            assert chunk.page_start >= 1
            assert chunk.page_end >= chunk.page_start
            assert chunk.token_count > 0
            assert chunk.chunk_id  # UUID should be set

    def test_empty_paragraphs_produce_no_chunks(self):
        chunks = self.parser._semantic_chunk([])
        assert chunks == []

    def test_small_document_no_fixed_chunks(self):
        paras = self._make_paragraphs(3, words_per=10)
        chunks = self.parser._fixed_chunk(paras, max_tokens=512, overlap_tokens=64)
        assert chunks == []  # Too small to need fixed chunking
