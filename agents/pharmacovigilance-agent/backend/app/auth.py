"""JWT authentication and RBAC for the pharmacovigilance API."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Annotated

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from app.config import get_settings
from app.models import UserRole

settings = get_settings()
security = HTTPBearer()

# ── Password Hashing ──────────────────────────────────────────────────────


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


# ── JWT Token Management ─────────────────────────────────────────────────


def create_access_token(
    user_id: str,
    username: str,
    role: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a JWT access token with user claims."""
    expire = datetime.utcnow() + (
        expires_delta or timedelta(minutes=settings.jwt_expiration_minutes)
    )
    payload = {
        "sub": user_id,
        "username": username,
        "role": role,
        "exp": expire,
        "iat": datetime.utcnow(),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        if payload.get("sub") is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: missing subject",
            )
        return payload
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {exc}",
        ) from exc


# ── Dependencies ──────────────────────────────────────────────────────────


class CurrentUser:
    """Represents the authenticated user extracted from JWT."""

    def __init__(self, user_id: str, username: str, role: str):
        self.user_id = user_id
        self.username = username
        self.role = role

    @property
    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN.value

    @property
    def is_medical_reviewer(self) -> bool:
        return self.role == UserRole.MEDICAL_REVIEWER.value

    @property
    def is_safety_officer(self) -> bool:
        return self.role == UserRole.SAFETY_OFFICER.value

    @property
    def is_regulatory_affairs(self) -> bool:
        return self.role == UserRole.REGULATORY_AFFAIRS.value


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
) -> CurrentUser:
    """Extract and validate the current user from the Authorization header."""
    payload = decode_access_token(credentials.credentials)
    return CurrentUser(
        user_id=payload["sub"],
        username=payload["username"],
        role=payload["role"],
    )


def require_roles(*allowed_roles: str):
    """Return a dependency that enforces role-based access control."""

    async def _check_role(
        current_user: Annotated[CurrentUser, Depends(get_current_user)],
    ) -> CurrentUser:
        if current_user.role not in allowed_roles and current_user.role != UserRole.ADMIN.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' is not authorized. Required: {allowed_roles}",
            )
        return current_user

    return _check_role


# Convenience dependencies for common role combinations
require_safety_officer = require_roles(
    UserRole.SAFETY_OFFICER.value,
    UserRole.MEDICAL_REVIEWER.value,
)

require_medical_reviewer = require_roles(
    UserRole.MEDICAL_REVIEWER.value,
)

require_regulatory = require_roles(
    UserRole.REGULATORY_AFFAIRS.value,
)

require_admin = require_roles(
    UserRole.ADMIN.value,
)

require_any_role = require_roles(
    UserRole.SAFETY_OFFICER.value,
    UserRole.MEDICAL_REVIEWER.value,
    UserRole.REGULATORY_AFFAIRS.value,
    UserRole.ADMIN.value,
)
