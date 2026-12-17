"""
Data room API client for Datasite and Intralinks.

Provides a unified interface to:
- List and download documents from virtual data rooms
- Track document versions and new uploads
- Map data room folder structure to document categories
- Handle authentication and rate limiting
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import AsyncIterator, Optional

import httpx
import structlog
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

logger = structlog.get_logger()


class DataRoomProvider(str, Enum):
    DATASITE = "datasite"
    INTRALINKS = "intralinks"


@dataclass
class DataRoomDocument:
    """A document in the virtual data room."""
    doc_id: str
    name: str
    path: str  # Full folder path, e.g., "/3. Legal/3.1 Contracts/NDA_Acme.pdf"
    size_bytes: int
    content_type: str
    version: int
    uploaded_at: str
    uploaded_by: str | None = None
    checksum: str | None = None
    folder_id: str | None = None


@dataclass
class DataRoomFolder:
    """A folder in the data room."""
    folder_id: str
    name: str
    path: str
    parent_id: str | None = None
    document_count: int = 0


@dataclass
class SyncResult:
    """Result of syncing documents from the data room."""
    new_documents: list[DataRoomDocument]
    updated_documents: list[DataRoomDocument]
    total_scanned: int
    sync_duration_seconds: float


class DataRoomClient:
    """Unified client for data room APIs (Datasite, Intralinks)."""

    def __init__(
        self,
        provider: DataRoomProvider,
        base_url: str,
        api_key: str,
        project_id: str,
        rate_limit_per_second: float = 5.0,
    ):
        self.provider = provider
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.project_id = project_id
        self.rate_limit_interval = 1.0 / rate_limit_per_second
        self._last_request_time = 0.0
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=self._build_auth_headers(),
            timeout=httpx.Timeout(30.0, read=120.0),
        )

    def _build_auth_headers(self) -> dict[str, str]:
        """Build provider-specific authentication headers."""
        if self.provider == DataRoomProvider.DATASITE:
            return {
                "Authorization": f"Bearer {self.api_key}",
                "X-DS-Project-Id": self.project_id,
                "Accept": "application/json",
            }
        else:  # Intralinks
            return {
                "Authorization": f"Bearer {self.api_key}",
                "IL-Exchange-Id": self.project_id,
                "Accept": "application/json",
            }

    async def _rate_limit(self) -> None:
        """Enforce rate limiting between API calls."""
        now = time.monotonic()
        elapsed = now - self._last_request_time
        if elapsed < self.rate_limit_interval:
            await _async_sleep(self.rate_limit_interval - elapsed)
        self._last_request_time = time.monotonic()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((httpx.HTTPStatusError, httpx.ConnectTimeout)),
    )
    async def list_folders(self, parent_id: str | None = None) -> list[DataRoomFolder]:
        """List folders in the data room."""
        await self._rate_limit()

        if self.provider == DataRoomProvider.DATASITE:
            params = {"projectId": self.project_id}
            if parent_id:
                params["parentFolderId"] = parent_id
            response = await self._client.get("/api/v2/folders", params=params)
        else:
            params = {"exchangeId": self.project_id}
            if parent_id:
                params["parentId"] = parent_id
            response = await self._client.get("/api/v1/folders", params=params)

        response.raise_for_status()
        data = response.json()

        folders = []
        items = data.get("folders", data.get("items", []))
        for item in items:
            folders.append(
                DataRoomFolder(
                    folder_id=str(item.get("id", item.get("folderId", ""))),
                    name=item.get("name", ""),
                    path=item.get("path", item.get("folderPath", "")),
                    parent_id=str(item.get("parentId", item.get("parentFolderId", ""))) or None,
                    document_count=item.get("documentCount", item.get("fileCount", 0)),
                )
            )

        return folders

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((httpx.HTTPStatusError, httpx.ConnectTimeout)),
    )
    async def list_documents(
        self,
        folder_id: str | None = None,
        modified_since: str | None = None,
        page: int = 1,
        page_size: int = 100,
    ) -> tuple[list[DataRoomDocument], int]:
        """List documents in the data room. Returns (documents, total_count)."""
        await self._rate_limit()

        if self.provider == DataRoomProvider.DATASITE:
            params = {
                "projectId": self.project_id,
                "page": page,
                "pageSize": page_size,
            }
            if folder_id:
                params["folderId"] = folder_id
            if modified_since:
                params["modifiedSince"] = modified_since
            response = await self._client.get("/api/v2/documents", params=params)
        else:
            params = {
                "exchangeId": self.project_id,
                "offset": (page - 1) * page_size,
                "limit": page_size,
            }
            if folder_id:
                params["folderId"] = folder_id
            if modified_since:
                params["updatedAfter"] = modified_since
            response = await self._client.get("/api/v1/documents", params=params)

        response.raise_for_status()
        data = response.json()

        documents = []
        items = data.get("documents", data.get("items", []))
        total = data.get("totalCount", data.get("total", len(items)))

        for item in items:
            documents.append(
                DataRoomDocument(
                    doc_id=str(item.get("id", item.get("documentId", ""))),
                    name=item.get("name", item.get("fileName", "")),
                    path=item.get("path", item.get("folderPath", "")),
                    size_bytes=item.get("sizeBytes", item.get("fileSize", 0)),
                    content_type=item.get("contentType", item.get("mimeType", "application/octet-stream")),
                    version=item.get("version", item.get("versionNumber", 1)),
                    uploaded_at=item.get("uploadedAt", item.get("createdDate", "")),
                    uploaded_by=item.get("uploadedBy", item.get("createdBy")),
                    checksum=item.get("checksum", item.get("md5Hash")),
                    folder_id=str(item.get("folderId", item.get("parentFolderId", ""))) or None,
                )
            )

        return documents, total

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((httpx.HTTPStatusError, httpx.ConnectTimeout)),
    )
    async def download_document(self, doc_id: str) -> tuple[bytes, str]:
        """Download a document's content. Returns (file_bytes, content_type)."""
        await self._rate_limit()

        if self.provider == DataRoomProvider.DATASITE:
            response = await self._client.get(
                f"/api/v2/documents/{doc_id}/content",
                params={"projectId": self.project_id},
            )
        else:
            response = await self._client.get(
                f"/api/v1/documents/{doc_id}/download",
                params={"exchangeId": self.project_id},
            )

        response.raise_for_status()
        content_type = response.headers.get("content-type", "application/octet-stream")
        return response.content, content_type

    async def iter_all_documents(
        self, modified_since: str | None = None
    ) -> AsyncIterator[DataRoomDocument]:
        """Iterate over all documents in the data room with pagination."""
        page = 1
        page_size = 100

        while True:
            documents, total = await self.list_documents(
                modified_since=modified_since,
                page=page,
                page_size=page_size,
            )

            for doc in documents:
                yield doc

            if page * page_size >= total:
                break
            page += 1

    async def sync_documents(
        self,
        known_checksums: dict[str, str],
        modified_since: str | None = None,
    ) -> SyncResult:
        """Sync documents from the data room, identifying new and updated files.

        Args:
            known_checksums: Mapping of data_room_doc_id -> checksum for already-ingested documents.
            modified_since: Only check documents modified after this ISO timestamp.

        Returns:
            SyncResult with new and updated documents.
        """
        start_time = time.monotonic()
        new_docs: list[DataRoomDocument] = []
        updated_docs: list[DataRoomDocument] = []
        total_scanned = 0

        async for doc in self.iter_all_documents(modified_since=modified_since):
            total_scanned += 1

            if doc.doc_id not in known_checksums:
                new_docs.append(doc)
            elif doc.checksum and doc.checksum != known_checksums.get(doc.doc_id):
                updated_docs.append(doc)

        duration = time.monotonic() - start_time

        logger.info(
            "data_room_sync_complete",
            provider=self.provider.value,
            project_id=self.project_id,
            total_scanned=total_scanned,
            new_documents=len(new_docs),
            updated_documents=len(updated_docs),
            duration_seconds=round(duration, 2),
        )

        return SyncResult(
            new_documents=new_docs,
            updated_documents=updated_docs,
            total_scanned=total_scanned,
            sync_duration_seconds=duration,
        )

    async def close(self) -> None:
        """Close the HTTP client."""
        await self._client.aclose()


async def _async_sleep(seconds: float) -> None:
    """Async sleep helper."""
    import asyncio
    await asyncio.sleep(seconds)


# Folder-to-category mapping based on common data room structures
FOLDER_CATEGORY_MAP: dict[str, str] = {
    "corporate": "corporate",
    "legal": "contract",
    "contracts": "contract",
    "agreements": "contract",
    "financial": "financial_statement",
    "financials": "financial_statement",
    "tax": "tax_return",
    "ip": "ip_assignment",
    "intellectual property": "ip_assignment",
    "patents": "ip_assignment",
    "employment": "employment_agreement",
    "hr": "employment_agreement",
    "human resources": "employment_agreement",
    "real estate": "lease",
    "property": "lease",
    "insurance": "insurance_policy",
    "environmental": "environmental_report",
    "regulatory": "regulatory_filing",
    "litigation": "litigation",
    "disputes": "litigation",
}


def infer_doc_type_from_path(path: str) -> str | None:
    """Infer document type from the data room folder path."""
    path_lower = path.lower()
    for keyword, doc_type in FOLDER_CATEGORY_MAP.items():
        if keyword in path_lower:
            return doc_type
    return None
