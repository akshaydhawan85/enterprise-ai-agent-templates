"""JWT authentication and role-based access control."""

from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import get_settings
from .models import UserRole

settings = get_settings()
security = HTTPBearer()

# ---------------------------------------------------------------------------
# Password hashing (simple PBKDF2 -- no bcrypt dependency needed)
# ---------------------------------------------------------------------------


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-SHA256."""
    salt = "predictive-maintenance-static-salt"
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a password against its hash."""
    return hmac.compare_digest(hash_password(plain), hashed)


# ---------------------------------------------------------------------------
# JWT creation / verification
# ---------------------------------------------------------------------------


def create_access_token(user_id: str, email: str, role: UserRole) -> str:
    """Create a signed JWT."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role.value,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expiry_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    """Decode and validate a JWT.  Raises HTTPException on failure."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")


# ---------------------------------------------------------------------------
# FastAPI dependencies
# ---------------------------------------------------------------------------


class CurrentUser:
    """Represents the authenticated caller extracted from the JWT."""

    def __init__(self, user_id: str, email: str, role: UserRole):
        self.user_id = user_id
        self.email = email
        self.role = role


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
) -> CurrentUser:
    """Dependency that extracts and validates the current user from the JWT."""
    payload = decode_token(credentials.credentials)
    return CurrentUser(
        user_id=payload["sub"],
        email=payload["email"],
        role=UserRole(payload["role"]),
    )


def require_roles(*allowed_roles: UserRole):
    """Return a dependency that enforces one or more roles."""

    async def _check(user: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role.value}' is not authorised for this action",
            )
        return user

    return _check


# Convenience shortcuts
require_admin = require_roles(UserRole.ADMIN)
require_engineer = require_roles(UserRole.ADMIN, UserRole.MAINTENANCE_ENGINEER, UserRole.PLANT_MANAGER)
require_analyst = require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.MAINTENANCE_ENGINEER, UserRole.PLANT_MANAGER)
require_technician = require_roles(
    UserRole.ADMIN, UserRole.MAINTENANCE_ENGINEER, UserRole.TECHNICIAN, UserRole.PLANT_MANAGER
)
require_any = require_roles(
    UserRole.ADMIN, UserRole.PLANT_MANAGER, UserRole.MAINTENANCE_ENGINEER, UserRole.TECHNICIAN, UserRole.ANALYST
)


def get_client_ip(request: Request) -> str:
    """Extract client IP from request, accounting for proxies."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
