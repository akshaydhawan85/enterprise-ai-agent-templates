"""JWT authentication and role-based access control (RBAC)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps
from typing import List, Optional

import bcrypt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import Employee, Role

security_scheme = HTTPBearer()


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

def hash_password(plain: str) -> str:
    """Return bcrypt hash of a plain-text password."""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plain-text password against its bcrypt hash."""
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


# ---------------------------------------------------------------------------
# JWT helpers
# ---------------------------------------------------------------------------

def create_access_token(
    employee_id: uuid.UUID,
    role: Role,
    store_id: Optional[uuid.UUID] = None,
    extra_claims: Optional[dict] = None,
) -> str:
    """Create a signed JWT access token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(employee_id),
        "role": role.value,
        "store_id": str(store_id) if store_id else None,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_access_token_expire_minutes),
        "type": "access",
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(employee_id: uuid.UUID) -> str:
    """Create a longer-lived refresh token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(employee_id),
        "iat": now,
        "exp": now + timedelta(days=settings.jwt_refresh_token_expire_days),
        "type": "refresh",
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    """Decode and validate a JWT. Raises HTTPException on failure."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        return payload
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ---------------------------------------------------------------------------
# Current-user dependency
# ---------------------------------------------------------------------------

class CurrentUser:
    """Lightweight representation of the authenticated user from the JWT."""

    def __init__(self, employee_id: uuid.UUID, role: Role, store_id: Optional[uuid.UUID]):
        self.employee_id = employee_id
        self.role = role
        self.store_id = store_id

    @property
    def is_admin(self) -> bool:
        return self.role == Role.ADMIN

    @property
    def is_manager(self) -> bool:
        return self.role in (Role.STORE_MANAGER, Role.DISTRICT_MANAGER, Role.ADMIN)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
) -> CurrentUser:
    """FastAPI dependency that extracts and validates the current user from the JWT."""
    payload = decode_token(credentials.credentials)
    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    employee_id = uuid.UUID(payload["sub"])
    role = Role(payload["role"])
    store_id = uuid.UUID(payload["store_id"]) if payload.get("store_id") else None
    return CurrentUser(employee_id=employee_id, role=role, store_id=store_id)


# ---------------------------------------------------------------------------
# RBAC decorator
# ---------------------------------------------------------------------------

def require_roles(allowed_roles: List[Role]):
    """Dependency factory that restricts access to a set of roles."""

    async def _checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role.value}' is not authorized for this action. Required: {[r.value for r in allowed_roles]}",
            )
        return user

    return _checker


def require_same_store_or_admin(user: CurrentUser, store_id: uuid.UUID) -> None:
    """Raise 403 if the user is not admin and does not belong to the given store."""
    if user.is_admin:
        return
    if user.store_id != store_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this store's data.",
        )


# ---------------------------------------------------------------------------
# Login service
# ---------------------------------------------------------------------------

async def authenticate_employee(email: str, password: str, db: AsyncSession) -> Employee:
    """Validate credentials and return the Employee row. Raises 401 on failure."""
    result = await db.execute(select(Employee).where(Employee.email == email, Employee.is_active == True))
    employee = result.scalar_one_or_none()
    if employee is None or not verify_password(password, employee.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    return employee
