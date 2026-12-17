"""Audit log routes."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends

from ..auth import CurrentUser, get_current_user, require_compliance

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("/")
async def get_audit_log(
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    action: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Query audit log entries.

    In production, this queries the database via AuditService.
    """
    return {
        "status": "success",
        "entries": [],
        "total": 0,
        "filters": {
            "resource_type": resource_type,
            "resource_id": resource_id,
            "action": action,
        },
        "pagination": {"limit": limit, "offset": offset},
    }


@router.get("/resource/{resource_type}/{resource_id}")
async def get_resource_history(
    resource_type: str,
    resource_id: str,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Get full audit history for a specific resource."""
    return {
        "status": "success",
        "resource_type": resource_type,
        "resource_id": resource_id,
        "entries": [],
    }


@router.get("/user/{user_id}")
async def get_user_activity(
    user_id: str,
    limit: int = 100,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Get audit entries for a specific user."""
    return {
        "status": "success",
        "user_id": user_id,
        "entries": [],
        "total": 0,
    }
