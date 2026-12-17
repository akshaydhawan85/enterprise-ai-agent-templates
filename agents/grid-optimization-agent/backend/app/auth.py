"""JWT authentication and role-based access control."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import get_settings
from .models import UserRole

settings = get_settings()
security_scheme = HTTPBearer()

# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plaintext password against its hash."""
    return bcrypt.checkpw(plain.encode(), hashed.encode())


# ---------------------------------------------------------------------------
# JWT helpers
# ---------------------------------------------------------------------------

def create_access_token(
    user_id: uuid.UUID,
    username: str,
    role: UserRole,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT access token."""
    now = datetime.now(timezone.utc)
    expires = now + (expires_delta or timedelta(minutes=settings.jwt_expiry_minutes))
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role.value,
        "iat": now,
        "exp": expires,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT token. Raises HTTPException on failure."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")


# ---------------------------------------------------------------------------
# Dependency: current user
# ---------------------------------------------------------------------------

class CurrentUser:
    """Resolved from a valid JWT."""

    def __init__(self, user_id: uuid.UUID, username: str, role: UserRole):
        self.user_id = user_id
        self.username = username
        self.role = role


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Security(security_scheme)],
) -> CurrentUser:
    """FastAPI dependency that extracts and validates the current user from JWT."""
    payload = decode_access_token(credentials.credentials)
    return CurrentUser(
        user_id=uuid.UUID(payload["sub"]),
        username=payload["username"],
        role=UserRole(payload["role"]),
    )


# ---------------------------------------------------------------------------
# Role checkers
# ---------------------------------------------------------------------------

class RoleChecker:
    """Dependency factory: ensures user has one of the allowed roles."""

    def __init__(self, allowed_roles: list[UserRole]):
        self.allowed_roles = allowed_roles

    def __call__(self, user: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
        if user.role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role.value}' is not authorized. Required: {[r.value for r in self.allowed_roles]}",
            )
        return user


require_operator = RoleChecker([UserRole.GRID_OPERATOR, UserRole.ADMIN])
require_dispatcher = RoleChecker([UserRole.DISPATCHER, UserRole.GRID_OPERATOR, UserRole.ADMIN])
require_analyst = RoleChecker([UserRole.ANALYST, UserRole.DISPATCHER, UserRole.GRID_OPERATOR, UserRole.ADMIN])
require_engineer = RoleChecker([UserRole.ENGINEER, UserRole.ADMIN])
require_admin = RoleChecker([UserRole.ADMIN])
