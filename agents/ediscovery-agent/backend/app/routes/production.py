"""Production set management, Bates numbering, export routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_associate, require_paralegal
from app.database import get_db
from app.models import (
    Document,
    DocumentStatus,
    Matter,
    PrivilegeLogEntry,
    Production,
    ProductionStatus,
)
from app.schemas import (
    PrivilegeLogEntryCreate,
    PrivilegeLogEntryResponse,
    ProductionAddDocuments,
    ProductionCreate,
    ProductionResponse,
    RedactionRequest,
)

router = APIRouter()


# ---------------------------------------------------------------------------
# Production sets
# ---------------------------------------------------------------------------

@router.post("", response_model=ProductionResponse, status_code=status.HTTP_201_CREATED)
async def create_production(
    matter_id: uuid.UUID,
    body: ProductionCreate,
    user: Annotated[dict, Depends(require_associate)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Create a new production set."""
    prod = Production(
        matter_id=matter_id,
        name=body.name,
        bates_prefix=body.bates_prefix,
        bates_start=body.bates_start,
        production_format=body.production_format,
        load_file_format=body.load_file_format,
        inclusion_criteria=body.inclusion_criteria,
        exclusion_criteria=body.exclusion_criteria,
        notes=body.notes,
        created_by=user["id"],
    )
    db.add(prod)
    await db.flush()
    await db.refresh(prod)
    return _prod_to_response(prod)


@router.get("", response_model=list[ProductionResponse])
async def list_productions(
    matter_id: uuid.UUID,
    user: Annotated[dict, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
):
    """List all production sets for a matter."""
    result = await db.execute(
        select(Production)
        .where(Production.matter_id == matter_id)
        .order_by(Production.created_at.desc())
    )
    return [_prod_to_response(p) for p in result.scalars().all()]


@router.get("/{production_id}", response_model=ProductionResponse)
async def get_production(
    matter_id: uuid.UUID,
    production_id: uuid.UUID,
    user: Annotated[dict, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Get a single production set."""
    prod = await _get_prod_or_404(db, matter_id, production_id)
    return _prod_to_response(prod)


@router.post("/{production_id}/documents", status_code=status.HTTP_200_OK)
async def add_documents_to_production(
    matter_id: uuid.UUID,
    production_id: uuid.UUID,
    body: ProductionAddDocuments,
    user: Annotated[dict, Depends(require_paralegal)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Add documents to a production set and assign Bates numbers."""
    prod = await _get_prod_or_404(db, matter_id, production_id)
    if prod.status not in (ProductionStatus.DRAFT, ProductionStatus.PREPARING):
        raise HTTPException(status_code=400, detail="Production is finalized; cannot add documents")

    prod.status = ProductionStatus.PREPARING

    result = await db.execute(
        select(Document).where(
            Document.id.in_(body.document_ids),
            Document.matter_id == matter_id,
        )
    )
    docs = list(result.scalars().all())
    if not docs:
        raise HTTPException(status_code=404, detail="No matching documents found")

    current_bates = prod.bates_start + prod.total_documents
    assigned = []
    for doc in docs:
        pages = doc.page_count or 1
        bates_begin = f"{prod.bates_prefix}{str(current_bates).zfill(7)}"
        bates_end = f"{prod.bates_prefix}{str(current_bates + pages - 1).zfill(7)}"
        doc.bates_begin = bates_begin
        doc.bates_end = bates_end
        doc.production_id = prod.id
        doc.status = DocumentStatus.PRODUCED
        doc.produced_at = datetime.now(timezone.utc)
        assigned.append(
            {"document_id": str(doc.id), "bates_begin": bates_begin, "bates_end": bates_end}
        )
        current_bates += pages

    prod.bates_end = current_bates - 1
    prod.total_documents += len(docs)
    prod.total_pages += sum(d.page_count or 1 for d in docs)
    await db.flush()

    return {"assigned": assigned, "total_documents": prod.total_documents}


@router.post("/{production_id}/finalize", response_model=ProductionResponse)
async def finalize_production(
    matter_id: uuid.UUID,
    production_id: uuid.UUID,
    user: Annotated[dict, Depends(require_associate)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Finalize a production for delivery."""
    prod = await _get_prod_or_404(db, matter_id, production_id)
    if prod.total_documents == 0:
        raise HTTPException(status_code=400, detail="Cannot finalize empty production")
    prod.status = ProductionStatus.FINALIZED
    await db.flush()
    await db.refresh(prod)
    return _prod_to_response(prod)


@router.post("/{production_id}/deliver", response_model=ProductionResponse)
async def deliver_production(
    matter_id: uuid.UUID,
    production_id: uuid.UUID,
    delivered_to: str,
    user: Annotated[dict, Depends(require_associate)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Record that a production has been delivered."""
    prod = await _get_prod_or_404(db, matter_id, production_id)
    if prod.status != ProductionStatus.FINALIZED:
        raise HTTPException(status_code=400, detail="Production must be finalized before delivery")
    prod.status = ProductionStatus.DELIVERED
    prod.delivered_to = delivered_to
    prod.delivered_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(prod)
    return _prod_to_response(prod)


@router.get("/{production_id}/load-file")
async def generate_load_file(
    matter_id: uuid.UUID,
    production_id: uuid.UUID,
    user: Annotated[dict, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Generate a Concordance DAT or EDRM XML load file for the production."""
    prod = await _get_prod_or_404(db, matter_id, production_id)
    result = await db.execute(
        select(Document).where(Document.production_id == prod.id).order_by(Document.bates_begin)
    )
    docs = result.scalars().all()

    if prod.load_file_format == "concordance_dat":
        header = "þBATES_BEGINþþBATES_ENDþþCUSTODIANþþFILE_NAMEþþSUBJECTþþFROMþþDATEþ"
        rows = [header]
        for d in docs:
            rows.append(
                f"þ{d.bates_begin}þþ{d.bates_end}þþ{d.custodian_id or ''}þ"
                f"þ{d.file_name}þþ{d.email_subject or ''}þþ{d.email_from or ''}þ"
                f"þ{d.doc_date or d.email_date or ''}þ"
            )
        return {"format": "concordance_dat", "content": "\n".join(rows)}
    elif prod.load_file_format == "edrm_xml":
        xml_parts = ['<?xml version="1.0" encoding="UTF-8"?>', "<Root>", "  <Batch>"]
        for d in docs:
            xml_parts.append(f'    <Document DocID="{d.bates_begin}">')
            xml_parts.append(f"      <BatesBegin>{d.bates_begin}</BatesBegin>")
            xml_parts.append(f"      <BatesEnd>{d.bates_end}</BatesEnd>")
            xml_parts.append(f"      <FileName>{d.file_name}</FileName>")
            xml_parts.append(f"      <Custodian>{d.custodian_id or ''}</Custodian>")
            xml_parts.append("    </Document>")
        xml_parts.extend(["  </Batch>", "</Root>"])
        return {"format": "edrm_xml", "content": "\n".join(xml_parts)}
    else:
        return {"format": prod.load_file_format, "content": "Unsupported format"}


# ---------------------------------------------------------------------------
# Redactions
# ---------------------------------------------------------------------------

@router.post("/redactions", status_code=status.HTTP_201_CREATED)
async def add_redaction(
    matter_id: uuid.UUID,
    body: RedactionRequest,
    user: Annotated[dict, Depends(require_paralegal)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Add a redaction to a document."""
    result = await db.execute(
        select(Document).where(Document.id == body.document_id, Document.matter_id == matter_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    redaction = {
        "type": body.redaction_type,
        "page": body.page,
        "x": body.x,
        "y": body.y,
        "width": body.width,
        "height": body.height,
        "reason": body.reason,
        "added_by": str(user["id"]),
        "added_at": datetime.now(timezone.utc).isoformat(),
    }
    existing = doc.redactions or []
    existing.append(redaction)
    doc.redactions = existing
    await db.flush()
    return {"redaction_count": len(existing)}


# ---------------------------------------------------------------------------
# Privilege Log
# ---------------------------------------------------------------------------

@router.get("/privilege-log", response_model=list[PrivilegeLogEntryResponse])
async def get_privilege_log(
    matter_id: uuid.UUID,
    user: Annotated[dict, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Get the privilege log for the matter."""
    result = await db.execute(
        select(PrivilegeLogEntry)
        .where(PrivilegeLogEntry.matter_id == matter_id)
        .order_by(PrivilegeLogEntry.bates_begin)
    )
    entries = result.scalars().all()
    return [
        PrivilegeLogEntryResponse(
            id=e.id,
            document_id=e.document_id,
            bates_begin=e.bates_begin,
            bates_end=e.bates_end,
            doc_date=e.doc_date,
            doc_from=e.doc_from,
            doc_to=e.doc_to,
            doc_cc=e.doc_cc,
            subject=e.subject,
            doc_type=e.doc_type,
            privilege_basis=e.privilege_basis,
            description=e.description,
            created_at=e.created_at,
        )
        for e in entries
    ]


@router.post(
    "/privilege-log/{document_id}",
    response_model=PrivilegeLogEntryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_privilege_log_entry(
    matter_id: uuid.UUID,
    document_id: uuid.UUID,
    body: PrivilegeLogEntryCreate,
    user: Annotated[dict, Depends(require_associate)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Create a privilege log entry for a withheld document."""
    result = await db.execute(
        select(Document).where(Document.id == document_id, Document.matter_id == matter_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    entry = PrivilegeLogEntry(
        document_id=document_id,
        matter_id=matter_id,
        bates_begin=doc.bates_begin,
        bates_end=doc.bates_end,
        doc_date=doc.doc_date or doc.email_date,
        doc_from=doc.email_from or doc.author,
        doc_to=", ".join(doc.email_to) if doc.email_to else None,
        doc_cc=", ".join(doc.email_cc) if doc.email_cc else None,
        subject=doc.email_subject or doc.title,
        doc_type=doc.file_extension,
        privilege_basis=body.privilege_basis,
        description=body.description,
        created_by=user["id"],
    )
    doc.status = DocumentStatus.WITHHELD
    db.add(entry)
    await db.flush()
    await db.refresh(entry)
    return PrivilegeLogEntryResponse(
        id=entry.id,
        document_id=entry.document_id,
        bates_begin=entry.bates_begin,
        bates_end=entry.bates_end,
        doc_date=entry.doc_date,
        doc_from=entry.doc_from,
        doc_to=entry.doc_to,
        doc_cc=entry.doc_cc,
        subject=entry.subject,
        doc_type=entry.doc_type,
        privilege_basis=entry.privilege_basis,
        description=entry.description,
        created_at=entry.created_at,
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _get_prod_or_404(
    db: AsyncSession, matter_id: uuid.UUID, production_id: uuid.UUID
) -> Production:
    result = await db.execute(
        select(Production).where(
            Production.id == production_id,
            Production.matter_id == matter_id,
        )
    )
    prod = result.scalar_one_or_none()
    if not prod:
        raise HTTPException(status_code=404, detail="Production not found")
    return prod


def _prod_to_response(prod: Production) -> ProductionResponse:
    return ProductionResponse(
        id=prod.id,
        matter_id=prod.matter_id,
        name=prod.name,
        status=prod.status.value,
        bates_prefix=prod.bates_prefix,
        bates_start=prod.bates_start,
        bates_end=prod.bates_end,
        total_documents=prod.total_documents,
        total_pages=prod.total_pages,
        production_format=prod.production_format,
        load_file_format=prod.load_file_format,
        delivered_to=prod.delivered_to,
        delivered_at=prod.delivered_at,
        created_at=prod.created_at,
    )
