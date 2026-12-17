"""JWT authentication and role-based access control."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext

from .config import settings
from .models import UserRole

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer()


def hash_password(password: str) -> str:
    """Hash a plain-text password."""
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plain-text password against a hash."""
    return pwd_context.verify(plain, hashed)


def create_access_token(
    user_id: uuid.UUID,
    email: str,
    role: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a signed JWT access token."""
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.jwt_expiry_minutes))
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "iat": now,
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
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


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    """Extract current user from bearer token."""
    payload = decode_access_token(credentials.credentials)
    return {
        "user_id": uuid.UUID(payload["sub"]),
        "email": payload["email"],
        "role": payload["role"],
    }


class RoleChecker:
    """Dependency that enforces role-based access control."""

    def __init__(self, allowed_roles: List[str]) -> None:
        self.allowed_roles = allowed_roles

    async def __call__(self, user: dict = Depends(get_current_user)) -> dict:
        if user["role"] not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user['role']}' does not have access to this resource",
            )
        return user


# Pre-built role checkers
require_admin = RoleChecker([UserRole.ADMIN.value])
require_program_officer = RoleChecker([UserRole.ADMIN.value, UserRole.PROGRAM_OFFICER.value])
require_reviewer = RoleChecker([UserRole.ADMIN.value, UserRole.REVIEWER.value, UserRole.PROGRAM_OFFICER.value])
require_grants_manager = RoleChecker([UserRole.ADMIN.value, UserRole.GRANTS_MANAGER.value])
require_finance = RoleChecker([UserRole.ADMIN.value, UserRole.FINANCE.value, UserRole.GRANTS_MANAGER.value])
require_any_authenticated = RoleChecker([r.value for r in UserRole])
