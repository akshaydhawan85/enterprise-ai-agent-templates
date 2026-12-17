"""
Role-Based Access Control (RBAC) for the Clinical Trial Matching Agent.

Roles:
- PI  (Principal Investigator) — Full access to all patient data, matches,
  trials, and IRB submissions. Can view raw PHI.
- CRC (Clinical Research Coordinator) — Can run matching, view de-identified
  results, submit IRB requests. Cannot download raw PHI.
- Sponsor — Can view de-identified, aggregate data only. No individual patient
  data, no raw PHI, no IRB management.

Enforcement is via decorators applied to FastAPI endpoint handlers and
via a dependency-injected ``UserContext`` that carries the authenticated
user's role through the request lifecycle.
"""

from __future__ import annotations

import functools
import inspect
import logging
from typing import Any, Callable

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from config import get_settings
from models.schemas import Role, UserContext

logger = logging.getLogger(__name__)

_bearer_scheme = HTTPBearer()


# ── Permission matrix ──────────────────────────────────────────────────

# Maps (resource, action) -> set of allowed roles.
PERMISSIONS: dict[tuple[str, str], set[Role]] = {
    # Patient data
    ("patient", "view"):       {Role.PI, Role.CRC},
    ("patient", "view_phi"):   {Role.PI},
    ("patient", "export"):     {Role.PI},
    # Match operations
    ("match", "create"):       {Role.PI, Role.CRC},
    ("match", "view"):         {Role.PI, Role.CRC, Role.SPONSOR},
    ("match", "view_detail"):  {Role.PI, Role.CRC},
    # Trial search
    ("trial", "search"):       {Role.PI, Role.CRC, Role.SPONSOR},
    ("trial", "view"):         {Role.PI, Role.CRC, Role.SPONSOR},
    # IRB
    ("irb", "submit"):         {Role.PI, Role.CRC},
    ("irb", "review"):         {Role.PI},
    ("irb", "view"):           {Role.PI, Role.CRC},
    # Audit
    ("audit", "view"):         {Role.PI},
    # Consent
    ("consent", "view"):       {Role.PI, Role.CRC},
    ("consent", "manage"):     {Role.PI},
    # Aggregate / de-identified
    ("aggregate", "view"):     {Role.PI, Role.CRC, Role.SPONSOR},
}


# ── JWT decoding ───────────────────────────────────────────────────────

def _decode_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT, returning its claims."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
        )
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {exc}",
        )


# ── FastAPI dependency ─────────────────────────────────────────────────

async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(_bearer_scheme),
) -> UserContext:
    """
    FastAPI dependency that extracts and validates the user from the JWT.

    Expected JWT claims::

        {
            "sub": "dr.smith",
            "role": "PI",
            "session_id": "sess-abc123"
        }
    """
    payload = _decode_token(credentials.credentials)

    user_id = payload.get("sub")
    role_str = payload.get("role")
    session_id = payload.get("session_id", "")

    if not user_id or not role_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing required claims (sub, role)",
        )

    try:
        role = Role(role_str)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Unknown role: {role_str}",
        )

    # Extract client IP.
    client_ip = request.client.host if request.client else None

    return UserContext(
        user_id=user_id,
        role=role,
        session_id=session_id,
        ip_address=client_ip,
    )


# ── Decorator-based enforcement ───────────────────────────────────────

def _with_resolved_signature(wrapper: Callable, func: Callable) -> Callable:
    """Give FastAPI the route's signature with its annotations already resolved.

    FastAPI resolves string annotations (from `from __future__ import annotations`) in the
    globals of the callable it is handed, which for a decorated route is this module, so
    route models like MatchRequest were unresolved and the body was read as a query param.
    """
    wrapper.__signature__ = inspect.signature(func, eval_str=True)
    return wrapper


def require_permission(resource: str, action: str) -> Callable:
    """
    Decorator that checks the current user has the required role for
    the given (resource, action) pair.

    Usage::

        @app.get("/patients/{id}")
        @require_permission("patient", "view")
        async def get_patient(id: str, user: UserContext = Depends(get_current_user)):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            # Extract UserContext from kwargs (injected by FastAPI Depends).
            user: UserContext | None = kwargs.get("user")
            if user is None:
                # Try positional args — shouldn't happen with proper DI.
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="UserContext not injected. Ensure Depends(get_current_user) is used.",
                )

            allowed_roles = PERMISSIONS.get((resource, action))
            if allowed_roles is None:
                logger.error(
                    "No permission entry for (%s, %s). Denying by default.",
                    resource,
                    action,
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: undefined permission",
                )

            if user.role not in allowed_roles:
                logger.warning(
                    "Access denied: user=%s role=%s attempted (%s, %s)",
                    user.user_id,
                    user.role.value,
                    resource,
                    action,
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Role '{user.role.value}' does not have permission for {resource}:{action}",
                )

            return await func(*args, **kwargs)

        return _with_resolved_signature(wrapper, func)
    return decorator


def require_role(*roles: Role) -> Callable:
    """
    Simpler decorator that checks the user has one of the listed roles.

    Usage::

        @require_role(Role.PI, Role.CRC)
        async def some_handler(user: UserContext = Depends(get_current_user)):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            user: UserContext | None = kwargs.get("user")
            if user is None:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="UserContext not injected.",
                )
            if user.role not in roles:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Role '{user.role.value}' is not authorized for this operation",
                )
            return await func(*args, **kwargs)
        return _with_resolved_signature(wrapper, func)
    return decorator


# ── Utility ────────────────────────────────────────────────────────────

def check_permission(user: UserContext, resource: str, action: str) -> bool:
    """Non-raising permission check. Returns True/False."""
    allowed = PERMISSIONS.get((resource, action), set())
    return user.role in allowed
