"""Evidence document management with S3 backend and PostgreSQL metadata."""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime
from typing import Any

import boto3
from botocore.exceptions import ClientError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from models.schemas import EvidenceDocument, EvidenceLink

logger = logging.getLogger(__name__)


class DocumentStore:
    """
    Manages evidence documents: upload, version, tag, and link to tax positions.

    Storage: S3 with versioning enabled.
    Metadata: PostgreSQL via SQLAlchemy async.
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._bucket = settings.s3_bucket_name
        self._region = settings.s3_region
        s3_kwargs: dict[str, Any] = {
            "region_name": self._region,
        }
        if settings.s3_endpoint_url:
            s3_kwargs["endpoint_url"] = settings.s3_endpoint_url
        if settings.aws_access_key_id:
            s3_kwargs["aws_access_key_id"] = settings.aws_access_key_id
            s3_kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
        self._s3 = boto3.client("s3", **s3_kwargs)

    # ------------------------------------------------------------------
    # Upload
    # ------------------------------------------------------------------
    async def upload(
        self,
        session: AsyncSession,
        *,
        engagement_id: str,
        filename: str,
        content: bytes,
        content_type: str,
        tags: dict[str, str] | None = None,
        uploaded_by: str,
    ) -> EvidenceDocument:
        """
        Upload a document to S3 and record metadata in PostgreSQL.

        Returns the created EvidenceDocument ORM object.
        """
        doc_id = uuid.uuid4()
        file_hash = hashlib.sha256(content).hexdigest()
        s3_key = f"evidence/{engagement_id}/{doc_id}/{filename}"

        # Upload to S3 with server-side encryption
        try:
            put_response = self._s3.put_object(
                Bucket=self._bucket,
                Key=s3_key,
                Body=content,
                ContentType=content_type,
                ServerSideEncryption="aws:kms",
                Metadata={
                    "engagement_id": engagement_id,
                    "uploaded_by": uploaded_by,
                    "sha256": file_hash,
                },
            )
            version_id = put_response.get("VersionId")
        except ClientError as exc:
            logger.error("S3 upload failed for %s: %s", s3_key, exc)
            raise DocumentStoreError(f"S3 upload failed: {exc}") from exc

        # Persist metadata
        doc = EvidenceDocument(
            id=doc_id,
            engagement_id=engagement_id,
            filename=filename,
            content_type=content_type,
            s3_key=s3_key,
            s3_bucket=self._bucket,
            s3_version_id=version_id,
            file_hash_sha256=file_hash,
            file_size_bytes=len(content),
            tags=tags or {},
            uploaded_by=uploaded_by,
        )
        session.add(doc)
        await session.flush()

        logger.info("Document uploaded: %s (%s bytes, hash=%s)", s3_key, len(content), file_hash[:12])
        return doc

    # ------------------------------------------------------------------
    # Download
    # ------------------------------------------------------------------
    async def download(
        self, session: AsyncSession, document_id: uuid.UUID
    ) -> tuple[bytes, EvidenceDocument]:
        """Download document content from S3."""
        doc = await session.get(EvidenceDocument, document_id)
        if doc is None:
            raise DocumentNotFoundError(f"Document {document_id} not found")

        try:
            get_kwargs: dict[str, Any] = {"Bucket": doc.s3_bucket, "Key": doc.s3_key}
            if doc.s3_version_id:
                get_kwargs["VersionId"] = doc.s3_version_id
            response = self._s3.get_object(**get_kwargs)
            content = response["Body"].read()
        except ClientError as exc:
            logger.error("S3 download failed for %s: %s", doc.s3_key, exc)
            raise DocumentStoreError(f"S3 download failed: {exc}") from exc

        # Verify integrity
        actual_hash = hashlib.sha256(content).hexdigest()
        if actual_hash != doc.file_hash_sha256:
            raise DocumentIntegrityError(
                f"Hash mismatch for {document_id}: expected {doc.file_hash_sha256}, got {actual_hash}"
            )

        return content, doc

    # ------------------------------------------------------------------
    # Tagging
    # ------------------------------------------------------------------
    async def update_tags(
        self,
        session: AsyncSession,
        document_id: uuid.UUID,
        tags: dict[str, str],
        merge: bool = True,
    ) -> EvidenceDocument:
        """Update tags on a document. If merge=True, merges with existing tags."""
        doc = await session.get(EvidenceDocument, document_id)
        if doc is None:
            raise DocumentNotFoundError(f"Document {document_id} not found")

        if merge:
            updated = {**doc.tags, **tags}
        else:
            updated = tags
        doc.tags = updated
        await session.flush()
        return doc

    # ------------------------------------------------------------------
    # Linking to tax positions
    # ------------------------------------------------------------------
    async def link_to_position(
        self,
        session: AsyncSession,
        *,
        document_id: uuid.UUID,
        tax_position_id: uuid.UUID,
        link_type: str = "supporting",
        description: str | None = None,
    ) -> EvidenceLink:
        """Link a document to a tax position."""
        link = EvidenceLink(
            tax_position_id=tax_position_id,
            document_id=document_id,
            link_type=link_type,
            description=description,
        )
        session.add(link)
        await session.flush()
        logger.info("Linked document %s to position %s (%s)", document_id, tax_position_id, link_type)
        return link

    # ------------------------------------------------------------------
    # List documents
    # ------------------------------------------------------------------
    async def list_for_engagement(
        self, session: AsyncSession, engagement_id: str
    ) -> list[EvidenceDocument]:
        """List all documents for an engagement."""
        stmt = (
            select(EvidenceDocument)
            .where(EvidenceDocument.engagement_id == engagement_id)
            .order_by(EvidenceDocument.created_at.desc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def list_for_position(
        self, session: AsyncSession, tax_position_id: uuid.UUID
    ) -> list[EvidenceDocument]:
        """List all documents linked to a tax position."""
        stmt = (
            select(EvidenceDocument)
            .join(EvidenceLink, EvidenceLink.document_id == EvidenceDocument.id)
            .where(EvidenceLink.tax_position_id == tax_position_id)
            .order_by(EvidenceDocument.created_at.desc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    # ------------------------------------------------------------------
    # Versioning
    # ------------------------------------------------------------------
    async def list_versions(self, document_id: uuid.UUID, session: AsyncSession) -> list[dict[str, Any]]:
        """List all S3 versions of a document."""
        doc = await session.get(EvidenceDocument, document_id)
        if doc is None:
            raise DocumentNotFoundError(f"Document {document_id} not found")

        try:
            response = self._s3.list_object_versions(
                Bucket=doc.s3_bucket,
                Prefix=doc.s3_key,
            )
            versions = [
                {
                    "version_id": v["VersionId"],
                    "last_modified": v["LastModified"].isoformat(),
                    "size": v["Size"],
                    "is_latest": v["IsLatest"],
                }
                for v in response.get("Versions", [])
            ]
            return versions
        except ClientError as exc:
            logger.error("Version listing failed for %s: %s", doc.s3_key, exc)
            raise DocumentStoreError(f"Version listing failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Pre-signed URLs
    # ------------------------------------------------------------------
    def generate_presigned_url(
        self, s3_key: str, expiration: int = 3600
    ) -> str:
        """Generate a pre-signed URL for secure document access."""
        try:
            url = self._s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": self._bucket, "Key": s3_key},
                ExpiresIn=expiration,
            )
            return url
        except ClientError as exc:
            logger.error("Presigned URL generation failed: %s", exc)
            raise DocumentStoreError(f"Presigned URL generation failed: {exc}") from exc


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------
class DocumentStoreError(Exception):
    """Base error for document store operations."""


class DocumentNotFoundError(DocumentStoreError):
    """Raised when a document is not found."""


class DocumentIntegrityError(DocumentStoreError):
    """Raised when a document fails integrity verification."""
