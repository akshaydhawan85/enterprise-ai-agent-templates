"""Contract upload, listing, and retrieval endpoints."""

from __future__ import annotations

import hashlib
import os
import uuid
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import get_current_user, require_any_authenticated
from app.config import get_settings
from app.database import get_db
from app.models import Contract, ContractStatus, ContractType, User
from app.schemas import ContractDetailResponse, ContractListResponse, ContractResponse, ContractUpload
from app.services.audit_service import AuditService

router = APIRouter(prefix="/contracts", tags=["contracts"])
settings = get_settings()


def _extract_text(file_path: str, filename: str) -> str:
    """Extract plain text from uploaded contract file."""
    ext = os.path.splitext(filename)[1].lower()
    if ext == ".txt":
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    elif ext == ".pdf":
        try:
            import pdfplumber
            text_parts = []
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
            return "\n\n".join(text_parts)
        except ImportError:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                return f.read()
    elif ext in (".docx", ".doc"):
        try:
            import docx
            doc = docx.Document(file_path)
            return "\n\n".join(p.text for p in doc.paragraphs if p.text.strip())
        except ImportError:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                return f.read()
    else:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()


@router.post("", response_model=ContractResponse, status_code=status.HTTP_201_CREATED)
async def upload_contract(
    file: UploadFile = File(...),
    contract_type: ContractType = Form(ContractType.OTHER),
    company_position: str = Form("buyer"),
    counterparty: Optional[str] = Form(None),
    user: User = Depends(require_any_authenticated),
    db: AsyncSession = Depends(get_db),
):
    """Upload a contract document (PDF, DOCX, or TXT) for review."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    allowed_ext = {".pdf", ".docx", ".doc", ".txt"}
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed_ext:
        raise HTTPException(status_code=400, detail=f"File type '{ext}' not supported. Allowed: {allowed_ext}")

    content = await file.read()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb}MB limit")

    file_hash = hashlib.sha256(content).hexdigest()

    os.makedirs(settings.upload_dir, exist_ok=True)
    file_id = uuid.uuid4()
    file_path = os.path.join(settings.upload_dir, f"{file_id}{ext}")
    with open(file_path, "wb") as f:
        f.write(content)

    original_text = _extract_text(file_path, file.filename)

    contract = Contract(
        id=file_id,
        filename=file.filename,
        original_text=original_text,
        contract_type=contract_type,
        status=ContractStatus.UPLOADED,
        company_position=company_position,
        counterparty=counterparty,
        file_hash=file_hash,
        file_path=file_path,
        uploaded_by=user.id,
    )
    db.add(contract)
    await db.flush()

    audit_svc = AuditService(db)
    await audit_svc.log(
        action="contract_uploaded",
        entity_type="contract",
        entity_id=str(contract.id),
        user_id=user.id,
        contract_id=contract.id,
        details={"filename": file.filename, "contract_type": contract_type.value, "file_hash": file_hash},
    )

    return contract


@router.get("", response_model=ContractListResponse)
async def list_contracts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    contract_type: Optional[ContractType] = None,
    status_filter: Optional[ContractStatus] = Query(None, alias="status"),
    user: User = Depends(require_any_authenticated),
    db: AsyncSession = Depends(get_db),
):
    """List contracts with pagination and optional filters."""
    query = select(Contract)
    count_query = select(func.count(Contract.id))

    if contract_type:
        query = query.where(Contract.contract_type == contract_type)
        count_query = count_query.where(Contract.contract_type == contract_type)
    if status_filter:
        query = query.where(Contract.status == status_filter)
        count_query = count_query.where(Contract.status == status_filter)

    total = (await db.execute(count_query)).scalar() or 0
    offset = (page - 1) * page_size
    query = query.order_by(Contract.created_at.desc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    contracts = result.scalars().all()

    return ContractListResponse(items=contracts, total=total, page=page, page_size=page_size)


@router.get("/{contract_id}", response_model=ContractDetailResponse)
async def get_contract(
    contract_id: uuid.UUID,
    user: User = Depends(require_any_authenticated),
    db: AsyncSession = Depends(get_db),
):
    """Get full contract details including clauses, risks, obligations, and redlines."""
    result = await db.execute(
        select(Contract)
        .where(Contract.id == contract_id)
        .options(
            selectinload(Contract.clauses),
            selectinload(Contract.risks),
            selectinload(Contract.obligations),
            selectinload(Contract.redlines),
        )
    )
    contract = result.scalar_one_or_none()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
    return contract


@router.delete("/{contract_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contract(
    contract_id: uuid.UUID,
    user: User = Depends(require_any_authenticated),
    db: AsyncSession = Depends(get_db),
):
    """Delete a contract and associated analysis data."""
    result = await db.execute(select(Contract).where(Contract.id == contract_id))
    contract = result.scalar_one_or_none()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")

    if os.path.exists(contract.file_path):
        os.remove(contract.file_path)

    await db.delete(contract)
    audit_svc = AuditService(db)
    await audit_svc.log(
        action="contract_deleted",
        entity_type="contract",
        entity_id=str(contract_id),
        user_id=user.id,
        contract_id=contract_id,
        details={"filename": contract.filename},
    )
