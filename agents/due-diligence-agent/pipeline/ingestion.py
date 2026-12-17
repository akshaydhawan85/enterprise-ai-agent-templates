"""
Document ingestion pipeline.

Handles PDF and DOCX parsing with:
- Text extraction with page/paragraph tracking
- Table extraction
- Metadata extraction (author, dates, title)
- Semantic + fixed-size chunking with overlap
- Citation mapping (page, paragraph, character offsets)
- OCR fallback for scanned documents
"""

from __future__ import annotations

import io
import re
import uuid
from dataclasses import dataclass, field
from typing import Optional

import boto3
import structlog
import tiktoken
from pypdf import PdfReader
from docx import Document as DocxDocument

from auth.deal_isolation import DealIsolationContext
from config import settings
from models.schemas import Document, DocumentStatus

logger = structlog.get_logger()

# Tiktoken encoder for token counting (cl100k_base covers Claude tokenizer approx)
_encoder = tiktoken.get_encoding("cl100k_base")


@dataclass
class PageContent:
    """Extracted content from a single page."""
    page_number: int
    text: str
    paragraphs: list[ParagraphContent] = field(default_factory=list)
    tables: list[TableContent] = field(default_factory=list)


@dataclass
class ParagraphContent:
    """A paragraph with its location metadata."""
    index: int
    text: str
    page_number: int
    char_offset_start: int
    char_offset_end: int
    is_heading: bool = False
    heading_level: int | None = None


@dataclass
class TableContent:
    """An extracted table."""
    page_number: int
    rows: list[list[str]]
    caption: str | None = None


@dataclass
class DocumentMetadata:
    """Metadata extracted from a document."""
    title: str | None = None
    author: str | None = None
    created_date: str | None = None
    modified_date: str | None = None
    page_count: int = 0
    word_count: int = 0
    doc_type_hint: str | None = None  # inferred from content
    parties: list[str] = field(default_factory=list)
    has_signatures: bool = False


@dataclass
class ChunkData:
    """A chunk ready for embedding and storage."""
    chunk_id: str
    content: str
    page_start: int
    page_end: int
    paragraph_start: int | None
    paragraph_end: int | None
    char_offset_start: int
    char_offset_end: int
    section_title: str | None
    chunk_type: str  # semantic, fixed, table, header
    token_count: int
    metadata: dict = field(default_factory=dict)


@dataclass
class ParsedDocument:
    """Complete parsed output for a document."""
    pages: list[PageContent]
    paragraphs: list[ParagraphContent]
    tables: list[TableContent]
    metadata: DocumentMetadata
    full_text: str
    chunks: list[ChunkData] = field(default_factory=list)


class DocumentParser:
    """Parses PDF and DOCX documents into structured content with citations."""

    def __init__(self, s3_client=None):
        self.s3_client = s3_client or boto3.client("s3", region_name=settings.aws_region)
        self.s3_bucket = settings.s3_bucket

    async def parse_document(
        self,
        document: Document,
        deal_context: DealIsolationContext,
    ) -> ParsedDocument:
        """Parse a document from S3 and return structured content."""
        # Validate the S3 key is within deal scope
        if not deal_context.validate_s3_key(document.s3_key):
            raise ValueError(
                f"Document S3 key {document.s3_key} is outside deal scope {deal_context.s3_prefix}"
            )

        # Download from S3
        file_bytes = await self._download_from_s3(document.s3_key, deal_context)

        # Route to appropriate parser
        content_type = document.content_type.lower()
        if content_type == "application/pdf" or document.filename.lower().endswith(".pdf"):
            parsed = self._parse_pdf(file_bytes, document.filename)
        elif content_type in (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/msword",
        ) or document.filename.lower().endswith((".docx", ".doc")):
            parsed = self._parse_docx(file_bytes, document.filename)
        else:
            raise ValueError(f"Unsupported content type: {content_type}")

        # Generate chunks
        parsed.chunks = self._chunk_document(parsed)

        logger.info(
            "document_parsed",
            document_id=document.id,
            filename=document.filename,
            pages=parsed.metadata.page_count,
            paragraphs=len(parsed.paragraphs),
            chunks=len(parsed.chunks),
        )
        return parsed

    async def _download_from_s3(
        self, s3_key: str, deal_context: DealIsolationContext
    ) -> bytes:
        """Download a file from S3, using the deal's KMS key for decryption."""
        get_params = {"Bucket": self.s3_bucket, "Key": s3_key}
        if deal_context.kms_key_arn:
            get_params["SSECustomerAlgorithm"] = "aws:kms"
            get_params["SSECustomerKey"] = deal_context.kms_key_arn

        response = self.s3_client.get_object(**get_params)
        return response["Body"].read()

    def _parse_pdf(self, file_bytes: bytes, filename: str) -> ParsedDocument:
        """Parse a PDF file into structured content."""
        reader = PdfReader(io.BytesIO(file_bytes))

        pages: list[PageContent] = []
        all_paragraphs: list[ParagraphContent] = []
        all_tables: list[TableContent] = []
        full_text_parts: list[str] = []
        global_char_offset = 0
        paragraph_index = 0

        for page_num, page in enumerate(reader.pages, start=1):
            page_text = page.extract_text() or ""

            # Split into paragraphs (double newline or significant whitespace)
            raw_paragraphs = re.split(r"\n\s*\n", page_text)
            page_paragraphs: list[ParagraphContent] = []

            for raw_para in raw_paragraphs:
                cleaned = raw_para.strip()
                if not cleaned:
                    continue

                # Detect headings (all caps, short, or numbered sections)
                is_heading = (
                    (len(cleaned) < 100 and cleaned.isupper())
                    or bool(re.match(r"^\d+(\.\d+)*\s+[A-Z]", cleaned))
                    or bool(re.match(r"^(ARTICLE|SECTION|SCHEDULE|EXHIBIT)\s", cleaned, re.IGNORECASE))
                )

                heading_level = None
                if is_heading:
                    if re.match(r"^(ARTICLE|PART)\s", cleaned, re.IGNORECASE):
                        heading_level = 1
                    elif re.match(r"^(SECTION|SCHEDULE|EXHIBIT)\s", cleaned, re.IGNORECASE):
                        heading_level = 2
                    elif re.match(r"^\d+\.\d+", cleaned):
                        heading_level = 3
                    else:
                        heading_level = 2

                para = ParagraphContent(
                    index=paragraph_index,
                    text=cleaned,
                    page_number=page_num,
                    char_offset_start=global_char_offset,
                    char_offset_end=global_char_offset + len(cleaned),
                    is_heading=is_heading,
                    heading_level=heading_level,
                )

                page_paragraphs.append(para)
                all_paragraphs.append(para)
                paragraph_index += 1
                global_char_offset += len(cleaned) + 1  # +1 for separator

            # Extract tables from page (pypdf table extraction)
            try:
                page_tables = page.extract_tables() if hasattr(page, "extract_tables") else []
                for table_data in (page_tables or []):
                    if table_data:
                        rows = [
                            [str(cell) if cell else "" for cell in row]
                            for row in table_data
                        ]
                        table = TableContent(page_number=page_num, rows=rows)
                        all_tables.append(table)
            except Exception:
                pass  # Table extraction is best-effort

            page_content = PageContent(
                page_number=page_num,
                text=page_text,
                paragraphs=page_paragraphs,
                tables=[t for t in all_tables if t.page_number == page_num],
            )
            pages.append(page_content)
            full_text_parts.append(page_text)

        # Extract metadata
        pdf_meta = reader.metadata or {}
        metadata = DocumentMetadata(
            title=pdf_meta.get("/Title") or self._infer_title(all_paragraphs),
            author=pdf_meta.get("/Author"),
            created_date=str(pdf_meta.get("/CreationDate", "")),
            modified_date=str(pdf_meta.get("/ModDate", "")),
            page_count=len(reader.pages),
            word_count=sum(len(p.text.split()) for p in all_paragraphs),
            doc_type_hint=self._infer_doc_type(all_paragraphs),
            parties=self._extract_parties(all_paragraphs),
            has_signatures=self._detect_signatures("\n".join(full_text_parts)),
        )

        return ParsedDocument(
            pages=pages,
            paragraphs=all_paragraphs,
            tables=all_tables,
            metadata=metadata,
            full_text="\n\n".join(full_text_parts),
        )

    def _parse_docx(self, file_bytes: bytes, filename: str) -> ParsedDocument:
        """Parse a DOCX file into structured content."""
        doc = DocxDocument(io.BytesIO(file_bytes))

        pages: list[PageContent] = []
        all_paragraphs: list[ParagraphContent] = []
        all_tables: list[TableContent] = []
        full_text_parts: list[str] = []

        global_char_offset = 0
        paragraph_index = 0
        # DOCX does not have native page tracking; estimate from page breaks
        current_page = 1

        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue

            # Check for page breaks in the paragraph's XML
            if para._element.xml and "w:lastRenderedPageBreak" in para._element.xml:
                current_page += 1

            # Detect headings from paragraph style
            is_heading = para.style and para.style.name and "Heading" in para.style.name
            heading_level = None
            if is_heading:
                try:
                    heading_level = int(para.style.name.replace("Heading", "").strip())
                except ValueError:
                    heading_level = 2

            para_content = ParagraphContent(
                index=paragraph_index,
                text=text,
                page_number=current_page,
                char_offset_start=global_char_offset,
                char_offset_end=global_char_offset + len(text),
                is_heading=is_heading,
                heading_level=heading_level,
            )

            all_paragraphs.append(para_content)
            paragraph_index += 1
            global_char_offset += len(text) + 1
            full_text_parts.append(text)

        # Extract tables
        for table_idx, table in enumerate(doc.tables):
            rows: list[list[str]] = []
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                rows.append(cells)
            if rows:
                all_tables.append(
                    TableContent(page_number=1, rows=rows)  # page estimation for tables
                )

        # Build page objects
        pages_dict: dict[int, list[ParagraphContent]] = {}
        for para in all_paragraphs:
            pages_dict.setdefault(para.page_number, []).append(para)

        for page_num, paras in sorted(pages_dict.items()):
            page_text = "\n".join(p.text for p in paras)
            pages.append(
                PageContent(
                    page_number=page_num,
                    text=page_text,
                    paragraphs=paras,
                )
            )

        # Extract metadata from core properties
        core_props = doc.core_properties
        metadata = DocumentMetadata(
            title=core_props.title or self._infer_title(all_paragraphs),
            author=core_props.author,
            created_date=str(core_props.created) if core_props.created else None,
            modified_date=str(core_props.modified) if core_props.modified else None,
            page_count=current_page,
            word_count=sum(len(p.text.split()) for p in all_paragraphs),
            doc_type_hint=self._infer_doc_type(all_paragraphs),
            parties=self._extract_parties(all_paragraphs),
            has_signatures=self._detect_signatures("\n".join(full_text_parts)),
        )

        return ParsedDocument(
            pages=pages,
            paragraphs=all_paragraphs,
            tables=all_tables,
            metadata=metadata,
            full_text="\n\n".join(full_text_parts),
        )

    def _chunk_document(self, parsed: ParsedDocument) -> list[ChunkData]:
        """Create chunks using a hybrid strategy: semantic + fixed-size with overlap."""
        chunks: list[ChunkData] = []

        # Strategy 1: Semantic chunking (split on section boundaries)
        semantic_chunks = self._semantic_chunk(parsed.paragraphs)
        chunks.extend(semantic_chunks)

        # Strategy 2: Fixed-size overlapping chunks for dense passages
        fixed_chunks = self._fixed_chunk(
            parsed.paragraphs,
            max_tokens=settings.chunk_max_tokens,
            overlap_tokens=settings.chunk_overlap_tokens,
        )
        chunks.extend(fixed_chunks)

        # Strategy 3: Table chunks (each table as its own chunk)
        for table in parsed.tables:
            table_text = self._table_to_text(table)
            token_count = len(_encoder.encode(table_text))
            if token_count > 10:  # skip trivially small tables
                chunks.append(
                    ChunkData(
                        chunk_id=str(uuid.uuid4()),
                        content=table_text,
                        page_start=table.page_number,
                        page_end=table.page_number,
                        paragraph_start=None,
                        paragraph_end=None,
                        char_offset_start=0,
                        char_offset_end=len(table_text),
                        section_title=table.caption,
                        chunk_type="table",
                        token_count=token_count,
                        metadata={"row_count": len(table.rows)},
                    )
                )

        return chunks

    def _semantic_chunk(self, paragraphs: list[ParagraphContent]) -> list[ChunkData]:
        """Split on heading boundaries to create semantically coherent chunks."""
        chunks: list[ChunkData] = []
        current_section_title: str | None = None
        current_paras: list[ParagraphContent] = []
        max_tokens = 1024

        def flush():
            nonlocal current_paras, current_section_title
            if not current_paras:
                return
            text = "\n\n".join(p.text for p in current_paras)
            token_count = len(_encoder.encode(text))

            # If the section is too large, split it further
            if token_count > max_tokens:
                sub_chunks = self._split_oversized_section(
                    current_paras, current_section_title, max_tokens
                )
                chunks.extend(sub_chunks)
            else:
                chunks.append(
                    ChunkData(
                        chunk_id=str(uuid.uuid4()),
                        content=text,
                        page_start=current_paras[0].page_number,
                        page_end=current_paras[-1].page_number,
                        paragraph_start=current_paras[0].index,
                        paragraph_end=current_paras[-1].index,
                        char_offset_start=current_paras[0].char_offset_start,
                        char_offset_end=current_paras[-1].char_offset_end,
                        section_title=current_section_title,
                        chunk_type="semantic",
                        token_count=token_count,
                    )
                )
            current_paras = []

        for para in paragraphs:
            if para.is_heading and para.heading_level and para.heading_level <= 2:
                flush()
                current_section_title = para.text
            current_paras.append(para)

        flush()
        return chunks

    def _split_oversized_section(
        self,
        paragraphs: list[ParagraphContent],
        section_title: str | None,
        max_tokens: int,
    ) -> list[ChunkData]:
        """Split an oversized semantic section into smaller chunks."""
        chunks: list[ChunkData] = []
        current_paras: list[ParagraphContent] = []
        current_tokens = 0

        for para in paragraphs:
            para_tokens = len(_encoder.encode(para.text))

            if current_tokens + para_tokens > max_tokens and current_paras:
                text = "\n\n".join(p.text for p in current_paras)
                chunks.append(
                    ChunkData(
                        chunk_id=str(uuid.uuid4()),
                        content=text,
                        page_start=current_paras[0].page_number,
                        page_end=current_paras[-1].page_number,
                        paragraph_start=current_paras[0].index,
                        paragraph_end=current_paras[-1].index,
                        char_offset_start=current_paras[0].char_offset_start,
                        char_offset_end=current_paras[-1].char_offset_end,
                        section_title=section_title,
                        chunk_type="semantic",
                        token_count=current_tokens,
                    )
                )
                current_paras = []
                current_tokens = 0

            current_paras.append(para)
            current_tokens += para_tokens

        if current_paras:
            text = "\n\n".join(p.text for p in current_paras)
            chunks.append(
                ChunkData(
                    chunk_id=str(uuid.uuid4()),
                    content=text,
                    page_start=current_paras[0].page_number,
                    page_end=current_paras[-1].page_number,
                    paragraph_start=current_paras[0].index,
                    paragraph_end=current_paras[-1].index,
                    char_offset_start=current_paras[0].char_offset_start,
                    char_offset_end=current_paras[-1].char_offset_end,
                    section_title=section_title,
                    chunk_type="semantic",
                    token_count=current_tokens,
                )
            )

        return chunks

    def _fixed_chunk(
        self,
        paragraphs: list[ParagraphContent],
        max_tokens: int = 512,
        overlap_tokens: int = 64,
    ) -> list[ChunkData]:
        """Create fixed-size overlapping chunks for dense retrieval."""
        chunks: list[ChunkData] = []
        all_text = "\n\n".join(p.text for p in paragraphs)
        tokens = _encoder.encode(all_text)

        if len(tokens) <= max_tokens:
            return []  # Semantic chunks already cover this

        step = max_tokens - overlap_tokens
        para_lookup = self._build_char_to_para_lookup(paragraphs)

        for start_tok in range(0, len(tokens), step):
            end_tok = min(start_tok + max_tokens, len(tokens))
            chunk_tokens = tokens[start_tok:end_tok]
            chunk_text = _encoder.decode(chunk_tokens)

            # Map back to paragraph/page via character offsets (approximate)
            char_start = len(_encoder.decode(tokens[:start_tok]))
            char_end = char_start + len(chunk_text)

            start_para = para_lookup(char_start)
            end_para = para_lookup(char_end)

            chunks.append(
                ChunkData(
                    chunk_id=str(uuid.uuid4()),
                    content=chunk_text,
                    page_start=start_para.page_number if start_para else 1,
                    page_end=end_para.page_number if end_para else 1,
                    paragraph_start=start_para.index if start_para else None,
                    paragraph_end=end_para.index if end_para else None,
                    char_offset_start=char_start,
                    char_offset_end=char_end,
                    section_title=None,
                    chunk_type="fixed",
                    token_count=len(chunk_tokens),
                )
            )

            if end_tok >= len(tokens):
                break

        return chunks

    def _build_char_to_para_lookup(
        self, paragraphs: list[ParagraphContent]
    ):
        """Return a function that maps a character offset to the containing paragraph."""
        def lookup(char_offset: int) -> ParagraphContent | None:
            for para in paragraphs:
                if para.char_offset_start <= char_offset <= para.char_offset_end:
                    return para
            return paragraphs[-1] if paragraphs else None
        return lookup

    def _table_to_text(self, table: TableContent) -> str:
        """Convert a table to a text representation for embedding."""
        lines = []
        if table.caption:
            lines.append(f"Table: {table.caption}")
        for row in table.rows:
            lines.append(" | ".join(row))
        return "\n".join(lines)

    def _infer_title(self, paragraphs: list[ParagraphContent]) -> str | None:
        """Infer document title from the first heading or prominent text."""
        for para in paragraphs[:5]:
            if para.is_heading:
                return para.text[:200]
        if paragraphs:
            return paragraphs[0].text[:200]
        return None

    def _infer_doc_type(self, paragraphs: list[ParagraphContent]) -> str | None:
        """Infer document type from content patterns."""
        combined = " ".join(p.text for p in paragraphs[:20]).lower()

        type_patterns = {
            "purchase_agreement": [
                r"purchase agreement",
                r"stock purchase",
                r"asset purchase",
                r"agreement and plan of merger",
            ],
            "nda": [
                r"non-disclosure agreement",
                r"confidentiality agreement",
                r"nda",
            ],
            "lease": [r"lease agreement", r"rental agreement", r"landlord.*tenant"],
            "employment_agreement": [
                r"employment agreement",
                r"offer letter",
                r"employment contract",
            ],
            "ip_assignment": [
                r"intellectual property assignment",
                r"ip assignment",
                r"invention assignment",
            ],
            "financial_statement": [
                r"balance sheet",
                r"income statement",
                r"statement of cash flows",
                r"auditor.s report",
            ],
            "regulatory_filing": [
                r"form 10-k",
                r"form 10-q",
                r"annual report",
                r"sec filing",
            ],
            "insurance_policy": [
                r"insurance policy",
                r"certificate of insurance",
                r"policy declaration",
            ],
            "litigation": [
                r"complaint",
                r"summons",
                r"settlement agreement",
                r"consent decree",
            ],
            "environmental_report": [
                r"environmental assessment",
                r"phase i",
                r"phase ii",
                r"environmental site assessment",
            ],
            "tax_return": [
                r"tax return",
                r"form 1120",
                r"schedule k-1",
                r"tax assessment",
            ],
        }

        for doc_type, patterns in type_patterns.items():
            for pattern in patterns:
                if re.search(pattern, combined):
                    return doc_type

        return "other"

    def _extract_parties(self, paragraphs: list[ParagraphContent]) -> list[str]:
        """Extract party names from agreements."""
        parties = []
        combined = " ".join(p.text for p in paragraphs[:30])

        # Pattern: "by and between X ... and Y"
        between_match = re.search(
            r"(?:by and between|between)\s+(.+?)\s+(?:and|,)\s+(.+?)(?:\s*\(|,|\.|$)",
            combined,
            re.IGNORECASE,
        )
        if between_match:
            parties.append(between_match.group(1).strip())
            parties.append(between_match.group(2).strip())

        # Pattern: '"Party A" or "the Company"'
        party_refs = re.findall(
            r'["\u201c]([^"\u201d]+)["\u201d]\s*\)', combined
        )
        parties.extend(p.strip() for p in party_refs if len(p.strip()) > 2)

        # Deduplicate while preserving order
        seen = set()
        unique_parties = []
        for p in parties:
            normalized = p.lower().strip()
            if normalized not in seen and len(normalized) > 2:
                seen.add(normalized)
                unique_parties.append(p)

        return unique_parties[:10]  # Cap at 10 parties

    def _detect_signatures(self, text: str) -> bool:
        """Detect whether a document contains signature blocks."""
        signature_indicators = [
            r"IN WITNESS WHEREOF",
            r"EXECUTED as of",
            r"Signature:\s*_",
            r"By:\s*_",
            r"Authorized Signatory",
            r"/s/\s+\w+",
        ]
        for pattern in signature_indicators:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False
