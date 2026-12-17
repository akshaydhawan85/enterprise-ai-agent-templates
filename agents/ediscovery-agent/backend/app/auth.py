"""JWT authentication and role-based access control."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings
from app.models import UserRole

settings = get_settings()
security = HTTPBearer()

# In-memory user store for demo; production would use a database table.
DEMO_USERS: dict[str, dict] = {
    "admin": {
        "id": "00000000-0000-0000-0000-000000000001",
        "password": "admin",
        "role": UserRole.ADMIN,
    },
    "partner1": {
        "id": "00000000-0000-0000-0000-000000000002",
        "password": "partner1",
        "role": UserRole.PARTNER,
    },
    "associate1": {
        "id": "00000000-0000-0000-0000-000000000003",
        "password": "associate1",
        "role": UserRole.ASSOCIATE,
    },
    "paralegal1": {
        "id": "00000000-0000-0000-0000-000000000004",
        "password": "paralegal1",
        "role": UserRole.PARALEGAL,
    },
    "reviewer1": {
        "id": "00000000-0000-0000-0000-000000000005",
        "password": "reviewer1",
        "role": UserRole.REVIEWER,
    },
}

# Role hierarchy: higher roles include permissions of lower roles.
ROLE_HIERARCHY: dict[UserRole, int] = {
    UserRole.REVIEWER: 1,
    UserRole.PARALEGAL: 2,
    UserRole.ASSOCIATE: 3,
    UserRole.PARTNER: 4,
    UserRole.ADMIN: 5,
}


def create_token(user_id: str, username: str, role: str) -> tuple[str, int]:
    """Create a JWT token and return (token, expires_in_seconds)."""
    expires_delta = timedelta(minutes=settings.jwt_expiry_minutes)
    expire = datetime.now(timezone.utc) + expires_delta
    payload = {
        "sub": user_id,
        "username": username,
        "role": role,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "jti": str(uuid.uuid4()),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, int(expires_delta.total_seconds())


def decode_token(token: str) -> dict:
    """Decode and validate a JWT token."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")


def authenticate_user(username: str, password: str) -> dict | None:
    """Validate credentials against the demo user store."""
    user = DEMO_USERS.get(username)
    if user and user["password"] == password:
        return {"id": user["id"], "username": username, "role": user["role"].value}
    return None


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
) -> dict:
    """Extract and validate the current user from the Authorization header."""
    payload = decode_token(credentials.credentials)
    return {
        "id": uuid.UUID(payload["sub"]),
        "username": payload["username"],
        "role": payload["role"],
    }


class RequireRole:
    """Dependency that enforces a minimum role level."""

    def __init__(self, minimum_role: UserRole) -> None:
        self.minimum_role = minimum_role

    async def __call__(self, user: Annotated[dict, Depends(get_current_user)]) -> dict:
        user_role = UserRole(user["role"])
        if ROLE_HIERARCHY.get(user_role, 0) < ROLE_HIERARCHY.get(self.minimum_role, 0):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user_role.value}' insufficient; requires '{self.minimum_role.value}' or higher",
            )
        return user


# Convenience dependencies
require_reviewer = RequireRole(UserRole.REVIEWER)
require_paralegal = RequireRole(UserRole.PARALEGAL)
require_associate = RequireRole(UserRole.ASSOCIATE)
require_partner = RequireRole(UserRole.PARTNER)
require_admin = RequireRole(UserRole.ADMIN)
