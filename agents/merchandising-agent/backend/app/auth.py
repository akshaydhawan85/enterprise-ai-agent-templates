"""JWT authentication and role-based access control."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_config
from app.database import get_session
from app.models import User, UserRole

_config = get_config()
_security = HTTPBearer()

# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------


def hash_password(password: str) -> str:
    """Hash a plaintext password with bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plaintext password against its bcrypt hash."""
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


# ---------------------------------------------------------------------------
# JWT creation
# ---------------------------------------------------------------------------


def create_access_token(user_id: str, role: str, expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed JWT access token."""
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=_config.auth.access_token_expire_minutes))
    payload = {
        "sub": user_id,
        "role": role,
        "iat": now,
        "exp": expire,
        "type": "access",
    }
    return jwt.encode(payload, _config.auth.secret_key, algorithm=_config.auth.algorithm)


def create_refresh_token(user_id: str) -> str:
    """Create a signed JWT refresh token."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=_config.auth.refresh_token_expire_days)
    payload = {
        "sub": user_id,
        "iat": now,
        "exp": expire,
        "type": "refresh",
    }
    return jwt.encode(payload, _config.auth.secret_key, algorithm=_config.auth.algorithm)


def decode_token(token: str) -> dict:
    """Decode and validate a JWT token, raising on expiry or bad signature."""
    try:
        return jwt.decode(token, _config.auth.secret_key, algorithms=[_config.auth.algorithm])
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ---------------------------------------------------------------------------
# FastAPI dependencies
# ---------------------------------------------------------------------------


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_security),
    session: AsyncSession = Depends(get_session),
) -> User:
    """Resolve the current authenticated user from the Bearer token."""
    payload = decode_token(credentials.credentials)
    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token missing subject")

    result = await session.execute(select(User).where(User.id == uuid.UUID(user_id)))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


# ---------------------------------------------------------------------------
# Role-based access control
# ---------------------------------------------------------------------------

ROLE_HIERARCHY: dict[UserRole, int] = {
    UserRole.ADMIN: 100,
    UserRole.MERCH_DIRECTOR: 80,
    UserRole.CATEGORY_MANAGER: 60,
    UserRole.BUYER: 40,
    UserRole.PLANNER: 20,
}

# Permissions matrix: action -> minimum roles allowed
PERMISSIONS: dict[str, set[UserRole]] = {
    "assortment:read": {UserRole.ADMIN, UserRole.MERCH_DIRECTOR, UserRole.CATEGORY_MANAGER, UserRole.BUYER, UserRole.PLANNER},
    "assortment:write": {UserRole.ADMIN, UserRole.MERCH_DIRECTOR, UserRole.CATEGORY_MANAGER, UserRole.BUYER},
    "assortment:approve": {UserRole.ADMIN, UserRole.MERCH_DIRECTOR, UserRole.CATEGORY_MANAGER},
    "pricing:read": {UserRole.ADMIN, UserRole.MERCH_DIRECTOR, UserRole.CATEGORY_MANAGER, UserRole.BUYER, UserRole.PLANNER},
    "pricing:write": {UserRole.ADMIN, UserRole.MERCH_DIRECTOR, UserRole.CATEGORY_MANAGER},
    "pricing:approve": {UserRole.ADMIN, UserRole.MERCH_DIRECTOR},
    "markdown:read": {UserRole.ADMIN, UserRole.MERCH_DIRECTOR, UserRole.CATEGORY_MANAGER, UserRole.BUYER, UserRole.PLANNER},
    "markdown:write": {UserRole.ADMIN, UserRole.MERCH_DIRECTOR, UserRole.CATEGORY_MANAGER, UserRole.BUYER},
    "markdown:approve": {UserRole.ADMIN, UserRole.MERCH_DIRECTOR, UserRole.CATEGORY_MANAGER},
    "planogram:read": {UserRole.ADMIN, UserRole.MERCH_DIRECTOR, UserRole.CATEGORY_MANAGER, UserRole.BUYER, UserRole.PLANNER},
    "planogram:write": {UserRole.ADMIN, UserRole.MERCH_DIRECTOR, UserRole.CATEGORY_MANAGER, UserRole.PLANNER},
    "performance:read": {UserRole.ADMIN, UserRole.MERCH_DIRECTOR, UserRole.CATEGORY_MANAGER, UserRole.BUYER, UserRole.PLANNER},
    "audit:read": {UserRole.ADMIN, UserRole.MERCH_DIRECTOR},
    "admin:manage_users": {UserRole.ADMIN},
}


def require_permission(permission: str):
    """FastAPI dependency factory that enforces a specific permission."""

    async def _check(user: User = Depends(get_current_user)) -> User:
        allowed_roles = PERMISSIONS.get(permission, set())
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role.value}' lacks permission '{permission}'",
            )
        return user

    return _check


def require_any_role(*roles: UserRole):
    """FastAPI dependency factory that requires the user to hold one of the listed roles."""

    async def _check(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of: {[r.value for r in roles]}",
            )
        return user

    return _check


# ---------------------------------------------------------------------------
# Login helper
# ---------------------------------------------------------------------------


async def authenticate_user(email: str, password: str, session: AsyncSession) -> Optional[User]:
    """Validate credentials and return the user or None."""
    result = await session.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if user is None:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    if not user.is_active:
        return None
    return user
