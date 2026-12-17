"""JWT authentication and role-based access control."""

from __future__ import annotations

import time
from typing import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from .config import settings
from .models import UserRole
from .schemas import UserInfo

bearer_scheme = HTTPBearer(auto_error=False)

# ── In-memory user store (swap with real IdP in production) ──────────────
DEMO_USERS: dict[str, dict] = {
    "alice_planner": {"password": "plan123", "role": UserRole.DEMAND_PLANNER},
    "bob_supply": {"password": "supply123", "role": UserRole.SUPPLY_PLANNER},
    "carol_sales": {"password": "sales123", "role": UserRole.SALES},
    "dave_finance": {"password": "fin123", "role": UserRole.FINANCE},
    "eve_admin": {"password": "admin123", "role": UserRole.ADMIN},
}


def create_token(username: str, role: str) -> tuple[str, int]:
    """Return (token, expires_in_seconds)."""
    exp = int(time.time()) + settings.jwt_expiry_minutes * 60
    payload = {"sub": username, "role": role, "exp": exp}
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, settings.jwt_expiry_minutes * 60


def decode_token(token: str) -> dict:
    """Decode and validate a JWT. Raises HTTPException on failure."""
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")


async def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> UserInfo:
    """FastAPI dependency that extracts the authenticated user."""
    if creds is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    data = decode_token(creds.credentials)
    return UserInfo(username=data["sub"], role=data["role"])


def require_roles(*roles: UserRole) -> Callable:
    """Decorator / dependency factory that enforces role membership."""

    async def _checker(user: UserInfo = Depends(get_current_user)) -> UserInfo:
        if user.role not in [r.value for r in roles] and user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' not in {[r.value for r in roles]}",
            )
        return user

    return _checker


def authenticate_user(username: str, password: str) -> dict | None:
    """Validate credentials and return user record or None."""
    user = DEMO_USERS.get(username)
    if user and user["password"] == password:
        return {"username": username, "role": user["role"].value}
    return None
