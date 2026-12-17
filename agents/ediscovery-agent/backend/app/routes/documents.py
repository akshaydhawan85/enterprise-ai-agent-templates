"""Document ingestion, search, and batch operations routes."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, status
from sqlalchemy import func, select, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_paralegal
from app.database import get_db
from app.models import Document, DocumentStatus, Matter
from app.schemas import (
    BatchCodingRequest,
    DocumentIngest,
    DocumentResponse,
    DocumentSearchRequest,
)
from app.services.document_processor import DocumentProcessor

router = APIRouter()


@router.post("", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def ingest_document(
    matter_id: uuid.UUID,
    file: UploadFile = File(...),
    custodian_id: uuid.UUID | None = Query(None),
    user: Annotated[dict, Depends(require_paralegal)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Ingest a single document into a matter."""
    # Verify matter exists
    result = await db.execute(select(Matter).where(Matter.id == matter_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Matter not found")

    processor = DocumentProcessor()
    content = await file.read()
    doc = await processor.ingest_document(
        db=db,
        matter_id=matter_id,
        file_name=file.filename or "unnamed",
        content=content,
        custodian_id=custodian_id,
    )
    return _doc_to_response(doc)


@router.post("/batch", response_model=list[DocumentResponse], status_code=status.HTTP_201_CREATED)
async def ingest_batch(
    matter_id: uuid.UUID,
    files: list[UploadFile] = File(...),
    custodian_id: uuid.UUID | None = Query(None),
    user: Annotated[dict, Depends(require_paralegal)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Ingest multiple documents as a batch."""
    processor = DocumentProcessor()
    docs = []
    for file in files:
        content = await file.read()
        doc = await processor.ingest_document(
            db=db,
            matter_id=matter_id,
            file_name=file.filename or "unnamed",
            content=content,
            custodian_id=custodian_id,
        )
        docs.append(doc)
    return [_doc_to_response(d) for d in docs]


@router.post("/search", response_model=dict)
async def search_documents(
    matter_id: uuid.UUID,
    body: DocumentSearchRequest,
    user: Annotated[dict, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Search documents with full-text, metadata, and coding filters."""
    stmt = select(Document).where(Document.matter_id == matter_id)

    if body.query:
        stmt = stmt.where(
            or_(
                Document.extracted_text.ilike(f"%{body.query}%"),
                Document.email_subject.ilike(f"%{body.query}%"),
                Document.file_name.ilike(f"%{body.query}%"),
            )
        )
    if body.custodian_ids:
        stmt = stmt.where(Document.custodian_id.in_(body.custodian_ids))
    if body.date_from:
        stmt = stmt.where(
            or_(Document.doc_date >= body.date_from, Document.email_date >= body.date_from)
        )
    if body.date_to:
        stmt = stmt.where(
            or_(Document.doc_date <= body.date_to, Document.email_date <= body.date_to)
        )
    if body.status:
        stmt = stmt.where(Document.status.in_([DocumentStatus(s) for s in body.status]))
    if body.relevance_codes:
        stmt = stmt.where(Document.relevance_code.in_(body.relevance_codes))
    if body.privilege_codes:
        stmt = stmt.where(Document.privilege_code.in_(body.privilege_codes))
    if body.file_extensions:
        stmt = stmt.where(Document.file_extension.in_(body.file_extensions))
    if body.is_hot is not None:
        stmt = stmt.where(Document.is_hot_document == body.is_hot)
    if body.is_duplicate is not None:
        stmt = stmt.where(Document.is_duplicate == body.is_duplicate)

    # Count
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0

    # Sort
    sort_col = getattr(Document, body.sort_by, Document.ingested_at)
    if body.sort_order == "asc":
        stmt = stmt.order_by(sort_col.asc())
    else:
        stmt = stmt.order_by(sort_col.desc())

    # Paginate
    offset = (body.page - 1) * body.page_size
    stmt = stmt.offset(offset).limit(body.page_size)
    result = await db.execute(stmt)
    docs = result.scalars().all()

    return {
        "total": total,
        "page": body.page,
        "page_size": body.page_size,
        "documents": [_doc_to_response(d) for d in docs],
    }


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    matter_id: uuid.UUID,
    document_id: uuid.UUID,
    user: Annotated[dict, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Get a single document with full details."""
    doc = await _get_doc_or_404(db, matter_id, document_id)
    return _doc_to_response(doc)


@router.get("/{document_id}/text")
async def get_document_text(
    matter_id: uuid.UUID,
    document_id: uuid.UUID,
    user: Annotated[dict, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Get extracted text for a document."""
    doc = await _get_doc_or_404(db, matter_id, document_id)
    return {"document_id": str(doc.id), "text": doc.extracted_text or ""}


@router.get("/{document_id}/family", response_model=list[DocumentResponse])
async def get_document_family(
    matter_id: uuid.UUID,
    document_id: uuid.UUID,
    user: Annotated[dict, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Get all documents in the same family group."""
    doc = await _get_doc_or_404(db, matter_id, document_id)
    if not doc.family_id:
        return [_doc_to_response(doc)]
    result = await db.execute(
        select(Document).where(Document.family_id == doc.family_id).order_by(Document.ingested_at)
    )
    return [_doc_to_response(d) for d in result.scalars().all()]


@router.post("/batch-code", status_code=status.HTTP_200_OK)
async def batch_code_documents(
    matter_id: uuid.UUID,
    body: BatchCodingRequest,
    user: Annotated[dict, Depends(require_paralegal)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Apply a coding decision to multiple documents at once."""
    result = await db.execute(
        select(Document).where(
            Document.matter_id == matter_id,
            Document.id.in_(body.document_ids),
        )
    )
    docs = result.scalars().all()
    if not docs:
        raise HTTPException(status_code=404, detail="No matching documents found")

    updated_count = 0
    for doc in docs:
        if body.decision_type == "relevance":
            doc.relevance_code = body.code
            doc.relevance_issues = body.issues
        elif body.decision_type == "privilege":
            doc.privilege_code = body.code
        elif body.decision_type == "confidentiality":
            doc.confidentiality_code = body.code
        doc.status = DocumentStatus.REVIEWED
        updated_count += 1

    await db.flush()
    return {"updated_count": updated_count}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _get_doc_or_404(
    db: AsyncSession, matter_id: uuid.UUID, document_id: uuid.UUID
) -> Document:
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.matter_id == matter_id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


def _doc_to_response(doc: Document) -> DocumentResponse:
    return DocumentResponse(
        id=doc.id,
        matter_id=doc.matter_id,
        custodian_id=doc.custodian_id,
        family_id=doc.family_id,
        file_name=doc.file_name,
        file_extension=doc.file_extension,
        file_size_bytes=doc.file_size_bytes,
        text_length=doc.text_length or 0,
        page_count=doc.page_count,
        md5_hash=doc.md5_hash,
        sha256_hash=doc.sha256_hash,
        is_duplicate=doc.is_duplicate or False,
        status=doc.status.value if doc.status else "ingested",
        relevance_code=doc.relevance_code.value if doc.relevance_code else None,
        relevance_confidence=doc.relevance_confidence,
        relevance_issues=doc.relevance_issues or [],
        privilege_code=doc.privilege_code.value if doc.privilege_code else None,
        privilege_confidence=doc.privilege_confidence,
        confidentiality_code=doc.confidentiality_code.value if doc.confidentiality_code else None,
        is_hot_document=doc.is_hot_document or False,
        entities=doc.entities or {},
        tar_score=doc.tar_score,
        tar_rank=doc.tar_rank,
        bates_begin=doc.bates_begin,
        bates_end=doc.bates_end,
        email_subject=doc.email_subject,
        email_from=doc.email_from,
        email_to=doc.email_to,
        email_date=doc.email_date,
        ingested_at=doc.ingested_at,
        reviewed_at=doc.reviewed_at,
    )
