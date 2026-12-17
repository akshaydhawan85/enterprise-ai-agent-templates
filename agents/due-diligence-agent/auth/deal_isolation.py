"""
Per-deal data isolation layer.

Prevents cross-deal data leakage by enforcing:
- S3 prefix scoping per deal
- Vector namespace isolation in pgvector
- OpenSearch index isolation
- KMS key separation per deal
- Time-bound access expiration
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from functools import wraps
from typing import Callable

import boto3
import structlog
from fastapi import HTTPException, Request
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models.schemas import DealAccess, DealRoom, DealStatus

logger = structlog.get_logger()


class DealIsolationContext:
    """Encapsulates all deal-scoped resource identifiers."""

    def __init__(self, deal_room: DealRoom):
        self.deal_room_id: str = deal_room.id
        self.s3_prefix: str = deal_room.s3_prefix
        self.vector_namespace: str = deal_room.vector_namespace
        self.opensearch_index: str = deal_room.opensearch_index
        self.kms_key_arn: str | None = deal_room.kms_key_arn
        self.is_active: bool = deal_room.status == DealStatus.ACTIVE
        self.access_expires_at: datetime | None = deal_room.access_expires_at

    @property
    def s3_raw_prefix(self) -> str:
        return f"{self.s3_prefix}raw/"

    @property
    def s3_parsed_prefix(self) -> str:
        return f"{self.s3_prefix}parsed/"

    @property
    def s3_chunks_prefix(self) -> str:
        return f"{self.s3_prefix}chunks/"

    @property
    def s3_reports_prefix(self) -> str:
        return f"{self.s3_prefix}reports/"

    def validate_s3_key(self, key: str) -> bool:
        """Ensure an S3 key falls within this deal's prefix."""
        return key.startswith(self.s3_prefix)

    def validate_access(self) -> None:
        """Raise if deal is not active or access has expired."""
        if not self.is_active:
            raise HTTPException(
                status_code=403,
                detail=f"Deal room {self.deal_room_id} is not active (status: closed/terminated).",
            )
        if self.access_expires_at and datetime.now(timezone.utc) > self.access_expires_at:
            raise HTTPException(
                status_code=403,
                detail="Access to this deal room has expired.",
            )


class DealIsolationService:
    """Manages deal room creation, access control, and isolation enforcement."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_deal_room(
        self,
        name: str,
        deal_type: str,
        target_company: str,
        acquirer_company: str | None = None,
        data_room_provider: str | None = None,
        data_room_project_id: str | None = None,
        access_expires_at: datetime | None = None,
    ) -> DealRoom:
        """Create a new deal room with isolated resources."""
        deal_id = str(uuid.uuid4())
        namespace_slug = deal_id.replace("-", "")[:16]

        # Create per-deal KMS key
        kms_key_arn = await self._create_deal_kms_key(deal_id, name)

        deal_room = DealRoom(
            id=deal_id,
            name=name,
            deal_type=deal_type,
            target_company=target_company,
            acquirer_company=acquirer_company,
            status=DealStatus.ACTIVE,
            kms_key_arn=kms_key_arn,
            s3_prefix=f"deals/{deal_id}/",
            vector_namespace=f"deal_{namespace_slug}",
            opensearch_index=f"deal-{deal_id}",
            data_room_provider=data_room_provider,
            data_room_project_id=data_room_project_id,
            access_expires_at=access_expires_at,
        )

        self.db.add(deal_room)
        await self.db.commit()
        await self.db.refresh(deal_room)

        # Create the OpenSearch index for this deal
        await self._create_opensearch_index(deal_room.opensearch_index)

        logger.info(
            "deal_room_created",
            deal_room_id=deal_id,
            name=name,
            target=target_company,
        )
        return deal_room

    async def get_isolation_context(
        self, deal_room_id: str, user_id: str
    ) -> DealIsolationContext:
        """Get an isolation context after verifying user access."""
        deal_room = await self.db.get(DealRoom, deal_room_id)
        if not deal_room:
            raise HTTPException(status_code=404, detail="Deal room not found.")

        # Verify user has access
        access = await self.db.execute(
            select(DealAccess).where(
                DealAccess.deal_room_id == deal_room_id,
                DealAccess.user_id == user_id,
                DealAccess.is_active == True,  # noqa: E712
            )
        )
        access_record = access.scalar_one_or_none()

        if not access_record:
            logger.warning(
                "unauthorized_deal_access_attempt",
                deal_room_id=deal_room_id,
                user_id=user_id,
            )
            raise HTTPException(
                status_code=403,
                detail="You do not have access to this deal room.",
            )

        # Check access expiration
        if access_record.expires_at and datetime.now(timezone.utc) > access_record.expires_at:
            raise HTTPException(
                status_code=403,
                detail="Your access to this deal room has expired.",
            )

        context = DealIsolationContext(deal_room)
        context.validate_access()
        return context

    async def grant_access(
        self,
        deal_room_id: str,
        user_id: str,
        role: str,
        granted_by: str,
        expires_at: datetime | None = None,
    ) -> DealAccess:
        """Grant a user access to a deal room."""
        access = DealAccess(
            deal_room_id=deal_room_id,
            user_id=user_id,
            role=role,
            granted_by=granted_by,
            expires_at=expires_at,
            is_active=True,
        )
        self.db.add(access)
        await self.db.commit()
        await self.db.refresh(access)
        logger.info(
            "deal_access_granted",
            deal_room_id=deal_room_id,
            user_id=user_id,
            role=role,
        )
        return access

    async def revoke_access(self, deal_room_id: str, user_id: str) -> None:
        """Revoke a user's access to a deal room."""
        result = await self.db.execute(
            select(DealAccess).where(
                DealAccess.deal_room_id == deal_room_id,
                DealAccess.user_id == user_id,
            )
        )
        access_record = result.scalar_one_or_none()
        if access_record:
            access_record.is_active = False
            await self.db.commit()
            logger.info(
                "deal_access_revoked",
                deal_room_id=deal_room_id,
                user_id=user_id,
            )

    async def close_deal_room(self, deal_room_id: str) -> None:
        """Close a deal room -- marks inactive, schedules key deletion."""
        deal_room = await self.db.get(DealRoom, deal_room_id)
        if not deal_room:
            raise HTTPException(status_code=404, detail="Deal room not found.")

        deal_room.status = DealStatus.CLOSED

        # Deactivate all access
        result = await self.db.execute(
            select(DealAccess).where(DealAccess.deal_room_id == deal_room_id)
        )
        for access_record in result.scalars():
            access_record.is_active = False

        await self.db.commit()

        # Schedule KMS key deletion (30-day waiting period is AWS default)
        if deal_room.kms_key_arn:
            await self._schedule_key_deletion(deal_room.kms_key_arn)

        logger.info("deal_room_closed", deal_room_id=deal_room_id)

    async def _create_deal_kms_key(self, deal_id: str, deal_name: str) -> str | None:
        """Create a KMS key scoped to this deal."""
        try:
            kms = boto3.client("kms", region_name=settings.aws_region)
            response = kms.create_key(
                Description=f"Encryption key for deal: {deal_name} ({deal_id})",
                KeyUsage="ENCRYPT_DECRYPT",
                KeySpec="SYMMETRIC_DEFAULT",
                Tags=[
                    {"TagKey": "DealId", "TagValue": deal_id},
                    {"TagKey": "Purpose", "TagValue": "deal-document-encryption"},
                    {"TagKey": "ManagedBy", "TagValue": "mna-diligence-agent"},
                ],
            )
            key_arn = response["KeyMetadata"]["Arn"]
            # Create alias for readability
            kms.create_alias(
                AliasName=f"alias/deal-{deal_id[:8]}",
                TargetKeyId=key_arn,
            )
            return key_arn
        except Exception:
            logger.warning("kms_key_creation_failed", deal_id=deal_id, exc_info=True)
            return None

    async def _schedule_key_deletion(self, key_arn: str) -> None:
        """Schedule a KMS key for deletion after the mandatory waiting period."""
        try:
            kms = boto3.client("kms", region_name=settings.aws_region)
            kms.schedule_key_deletion(
                KeyId=key_arn,
                PendingWindowInDays=30,
            )
            logger.info("kms_key_deletion_scheduled", key_arn=key_arn)
        except Exception:
            logger.error("kms_key_deletion_failed", key_arn=key_arn, exc_info=True)

    async def _create_opensearch_index(self, index_name: str) -> None:
        """Create a dedicated OpenSearch index for this deal."""
        from opensearchpy import AsyncOpenSearch

        client = AsyncOpenSearch(
            hosts=[{"host": settings.opensearch_host, "port": settings.opensearch_port}],
            use_ssl=settings.opensearch_use_ssl,
        )
        try:
            if not await client.indices.exists(index=index_name):
                await client.indices.create(
                    index=index_name,
                    body={
                        "settings": {
                            "number_of_shards": 2,
                            "number_of_replicas": 1,
                            "analysis": {
                                "analyzer": {
                                    "legal_analyzer": {
                                        "type": "custom",
                                        "tokenizer": "standard",
                                        "filter": [
                                            "lowercase",
                                            "legal_synonyms",
                                            "english_stemmer",
                                        ],
                                    }
                                },
                                "filter": {
                                    "legal_synonyms": {
                                        "type": "synonym",
                                        "synonyms": [
                                            "indemnify,indemnification,hold harmless",
                                            "mac,material adverse change,material adverse effect,mae",
                                            "coc,change of control",
                                            "ip,intellectual property",
                                            "reps,representations,representations and warranties",
                                        ],
                                    },
                                    "english_stemmer": {
                                        "type": "stemmer",
                                        "language": "english",
                                    },
                                },
                            },
                        },
                        "mappings": {
                            "properties": {
                                "content": {
                                    "type": "text",
                                    "analyzer": "legal_analyzer",
                                },
                                "document_id": {"type": "keyword"},
                                "chunk_id": {"type": "keyword"},
                                "deal_room_id": {"type": "keyword"},
                                "filename": {"type": "keyword"},
                                "doc_type": {"type": "keyword"},
                                "page_start": {"type": "integer"},
                                "page_end": {"type": "integer"},
                                "section_title": {"type": "text"},
                                "created_at": {"type": "date"},
                            }
                        },
                    },
                )
                logger.info("opensearch_index_created", index_name=index_name)
        finally:
            await client.close()


def extract_user_from_token(request: Request) -> dict:
    """Extract user identity from JWT token in the request."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization header.")

    token = auth_header[7:]
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return {
            "user_id": payload["sub"],
            "email": payload.get("email", ""),
            "name": payload.get("name", ""),
            "roles": payload.get("roles", []),
        }
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")


def require_deal_access(allowed_roles: list[str] | None = None):
    """Decorator that enforces deal-room access on route handlers.

    The decorated function must accept `deal_room_id` as a path or query parameter.
    """
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            request: Request = kwargs.get("request") or args[0]
            db: AsyncSession = kwargs.get("db")
            deal_room_id: str = kwargs.get("deal_room_id", "")

            user = extract_user_from_token(request)
            user_id = user["user_id"]

            isolation_svc = DealIsolationService(db)
            context = await isolation_svc.get_isolation_context(deal_room_id, user_id)

            if allowed_roles:
                result = await db.execute(
                    select(DealAccess).where(
                        DealAccess.deal_room_id == deal_room_id,
                        DealAccess.user_id == user_id,
                        DealAccess.is_active == True,  # noqa: E712
                    )
                )
                access_record = result.scalar_one_or_none()
                if access_record and access_record.role not in allowed_roles:
                    raise HTTPException(
                        status_code=403,
                        detail=f"Role '{access_record.role}' not authorized. Required: {allowed_roles}",
                    )

            kwargs["deal_context"] = context
            kwargs["current_user"] = user
            return await func(*args, **kwargs)
        return wrapper
    return decorator
