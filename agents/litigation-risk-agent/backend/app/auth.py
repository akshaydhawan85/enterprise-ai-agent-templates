"""JWT authentication and role-based access control."""

from __future__ import annotations

import hashlib
import hmac
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings

settings = get_settings()
security = HTTPBearer(auto_error=False)

# Role hierarchy and permissions
ROLES = {
    "admin": {
        "permissions": [
            "cases:read", "cases:write", "cases:delete",
            "risk:read", "risk:write",
            "damages:read", "damages:write",
            "settlement:read", "settlement:write",
            "portfolio:read", "portfolio:write",
            "reserves:read", "reserves:write", "reserves:approve",
            "audit:read", "audit:export",
            "users:manage",
        ],
        "level": 100,
    },
    "general_counsel": {
        "permissions": [
            "cases:read", "cases:write",
            "risk:read", "risk:write",
            "damages:read", "damages:write",
            "settlement:read", "settlement:write",
            "portfolio:read", "portfolio:write",
            "reserves:read", "reserves:write", "reserves:approve",
            "audit:read", "audit:export",
        ],
        "level": 90,
    },
    "litigation_attorney": {
        "permissions": [
            "cases:read", "cases:write",
            "risk:read", "risk:write",
            "damages:read", "damages:write",
            "settlement:read", "settlement:write",
            "portfolio:read",
            "reserves:read",
            "audit:read",
        ],
        "level": 70,
    },
    "risk_analyst": {
        "permissions": [
            "cases:read",
            "risk:read", "risk:write",
            "damages:read", "damages:write",
            "portfolio:read", "portfolio:write",
            "reserves:read", "reserves:write",
            "audit:read",
        ],
        "level": 60,
    },
    "finance": {
        "permissions": [
            "cases:read",
            "risk:read",
            "damages:read",
            "portfolio:read",
            "reserves:read", "reserves:write",
            "audit:read",
        ],
        "level": 50,
    },
}

# Demo users for development (in production, use external IdP)
DEMO_USERS = {
    "admin": {"password_hash": hashlib.sha256(b"admin123").hexdigest(), "role": "admin", "name": "System Admin"},
    "gc_smith": {"password_hash": hashlib.sha256(b"counsel123").hexdigest(), "role": "general_counsel", "name": "Jane Smith"},
    "atty_jones": {"password_hash": hashlib.sha256(b"attorney123").hexdigest(), "role": "litigation_attorney", "name": "Bob Jones"},
    "analyst_lee": {"password_hash": hashlib.sha256(b"analyst123").hexdigest(), "role": "risk_analyst", "name": "Sarah Lee"},
    "fin_chen": {"password_hash": hashlib.sha256(b"finance123").hexdigest(), "role": "finance", "name": "Mike Chen"},
}


def create_access_token(user_id: str, username: str, role: str) -> tuple[str, int]:
    """Create a JWT access token and return (token, expires_in_seconds)."""
    expires_delta = timedelta(minutes=settings.jwt_expiration_minutes)
    expire = datetime.now(timezone.utc) + expires_delta
    payload = {
        "sub": user_id,
        "username": username,
        "role": role,
        "permissions": ROLES.get(role, {}).get("permissions", []),
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, int(expires_delta.total_seconds())


def verify_token(token: str) -> dict:
    """Verify and decode a JWT token."""
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")


def authenticate_user(username: str, password: str) -> Optional[dict]:
    """Authenticate a user by username and password."""
    user = DEMO_USERS.get(username)
    if not user:
        return None
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    if not hmac.compare_digest(user["password_hash"], password_hash):
        return None
    return {"user_id": username, "username": username, "role": user["role"], "name": user["name"]}


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> dict:
    """Extract and validate the current user from the JWT token."""
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    payload = verify_token(credentials.credentials)
    return {
        "user_id": payload["sub"],
        "username": payload["username"],
        "role": payload["role"],
        "permissions": payload.get("permissions", []),
    }


def require_permission(permission: str):
    """Dependency factory that checks if user has a specific permission."""
    async def check_permission(user: dict = Depends(get_current_user)) -> dict:
        if permission not in user.get("permissions", []):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: {permission} required",
            )
        return user
    return check_permission


def require_role(min_role: str):
    """Dependency factory that checks if user has at least the specified role level."""
    min_level = ROLES.get(min_role, {}).get("level", 0)

    async def check_role(user: dict = Depends(get_current_user)) -> dict:
        user_level = ROLES.get(user["role"], {}).get("level", 0)
        if user_level < min_level:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient role: {min_role} or higher required",
            )
        return user
    return check_role
