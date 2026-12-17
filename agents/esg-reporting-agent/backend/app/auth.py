"""JWT authentication and RBAC authorization."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import settings
from .models import UserRole

security = HTTPBearer()


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    """Hash a plaintext password with bcrypt."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    """Verify a plaintext password against its bcrypt hash."""
    return bcrypt.checkpw(password.encode(), hashed.encode())


# ---------------------------------------------------------------------------
# JWT helpers
# ---------------------------------------------------------------------------

def create_access_token(
    user_id: uuid.UUID,
    email: str,
    role: UserRole,
    organization_id: Optional[uuid.UUID] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a signed JWT access token."""
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.jwt_expiry_minutes)
    )
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role.value,
        "org_id": str(organization_id) if organization_id else None,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    """Decode and validate a JWT token."""
    try:
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )


# ---------------------------------------------------------------------------
# Dependencies
# ---------------------------------------------------------------------------

class CurrentUser:
    """Decoded user context extracted from JWT."""

    def __init__(self, user_id: uuid.UUID, email: str, role: UserRole, org_id: Optional[uuid.UUID]):
        self.user_id = user_id
        self.email = email
        self.role = role
        self.org_id = org_id


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> CurrentUser:
    """Extract and validate the current user from the Authorization header."""
    payload = decode_token(credentials.credentials)
    return CurrentUser(
        user_id=uuid.UUID(payload["sub"]),
        email=payload["email"],
        role=UserRole(payload["role"]),
        org_id=uuid.UUID(payload["org_id"]) if payload.get("org_id") else None,
    )


def require_roles(*roles: UserRole):
    """Return a dependency that enforces one of the specified roles."""

    async def _check(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role.value}' is not authorized. Required: {[r.value for r in roles]}",
            )
        return user

    return _check


# Convenience role dependencies
require_admin = require_roles(UserRole.ADMIN)
require_officer_or_admin = require_roles(UserRole.SUSTAINABILITY_OFFICER, UserRole.ADMIN)
require_analyst_plus = require_roles(
    UserRole.ANALYST, UserRole.SUSTAINABILITY_OFFICER, UserRole.DATA_STEWARD, UserRole.ADMIN
)
require_any_role = require_roles(
    UserRole.SUSTAINABILITY_OFFICER,
    UserRole.ANALYST,
    UserRole.DATA_STEWARD,
    UserRole.EXECUTIVE,
    UserRole.ADMIN,
)
