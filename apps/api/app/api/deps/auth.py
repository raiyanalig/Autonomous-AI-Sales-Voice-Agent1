"""Authentication dependencies for protected routes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security.tokens import AccessTokenClaims, TokenValidationError, decode_access_token
from app.db.models.auth_session import AuthSession
from app.db.models.user import User
from app.db.session import get_db_session
from app.repositories.auth_session_repository import AuthSessionRepository
from app.repositories.user_repository import UserRepository

_UNAUTHORIZED_HEADERS = {"WWW-Authenticate": "Bearer"}
_SESSION_INVALID = "Your session is invalid or has expired. Please sign in again."

bearer_scheme = HTTPBearer(
    auto_error=False,
    description="Short-lived access token returned by /api/v1/auth/login.",
)


@dataclass(frozen=True)
class AuthContext:
    """Verified identity plus the server-side session it belongs to."""

    user: User
    auth_session: AuthSession
    claims: AccessTokenClaims


def _unauthorized(message: str = _SESSION_INVALID) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=message,
        headers=_UNAUTHORIZED_HEADERS,
    )


async def get_access_token_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AccessTokenClaims:
    """Decode and validate the bearer access token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Authentication is required.")
    try:
        return decode_access_token(credentials.credentials)
    except TokenValidationError as exc:
        raise _unauthorized() from exc


async def get_auth_context(
    claims: AccessTokenClaims = Depends(get_access_token_claims),
    session: AsyncSession = Depends(get_db_session),
) -> AuthContext:
    """Load the session and user, and reject revoked or stale sessions.

    A JWT alone is never enough: every request checks the server-side session.
    Logout, logout-all, replay detection and session expiry therefore take
    effect immediately, even while an access token is still within its
    cryptographic lifetime.
    """
    auth_sessions = AuthSessionRepository(session)
    auth_session = await auth_sessions.get_by_id(claims.session_id)
    if auth_session is None or auth_session.user_id != claims.user_id:
        raise _unauthorized()

    now = datetime.now(UTC)
    if (
        auth_session.revoked_at is not None
        or auth_session.expires_at <= now
        or auth_session.family_expires_at <= now
    ):
        raise _unauthorized()

    # Organization selection updates the session. An older access token that
    # still names the previous organization is rejected rather than silently
    # granting access under a stale tenant.
    if claims.organization_id != auth_session.active_organization_id:
        raise _unauthorized("Your active organization changed. Please refresh your session.")

    user = await UserRepository(session).get_by_id(claims.user_id)
    if user is None or not user.is_active:
        raise _unauthorized()

    return AuthContext(user=user, auth_session=auth_session, claims=claims)
