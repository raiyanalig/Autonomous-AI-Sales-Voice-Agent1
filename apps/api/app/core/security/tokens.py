"""JWT access tokens and opaque refresh tokens.

Access tokens are short-lived JWTs. Refresh tokens are cryptographically random
opaque strings; only their SHA-256 hash is stored, so a database leak does not
yield usable refresh credentials.

Every access token is validated explicitly for algorithm, signature, issuer,
audience, expiration, issued-at time and the required claim set. The ``none``
algorithm is impossible because ``jwt_algorithm`` is a constrained literal and
``algorithms`` is always passed to PyJWT.
"""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt

from app.core.config import Settings, get_settings

ACCESS_TOKEN_TYPE = "access"
_REQUIRED_CLAIMS = ("sub", "sid", "jti", "iat", "exp", "iss", "aud", "typ")


class TokenValidationError(ValueError):
    """Raised when an access token is missing, malformed or no longer valid."""


@dataclass(frozen=True)
class AccessTokenClaims:
    """Verified access-token claims used by request dependencies."""

    user_id: UUID
    session_id: UUID
    token_id: UUID
    organization_id: UUID | None
    issued_at: datetime
    expires_at: datetime


def create_access_token(
    *,
    user_id: UUID,
    session_id: UUID,
    organization_id: UUID | None,
    settings: Settings | None = None,
) -> tuple[str, int]:
    """Create a signed access token and return ``(token, expires_in_seconds)``."""
    resolved = settings or get_settings()
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=resolved.access_token_expire_minutes)

    payload: dict[str, object] = {
        "sub": str(user_id),
        "sid": str(session_id),
        "jti": str(uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "iss": resolved.jwt_issuer,
        "aud": resolved.jwt_audience,
        "typ": ACCESS_TOKEN_TYPE,
    }
    if organization_id is not None:
        payload["org"] = str(organization_id)

    token = jwt.encode(
        payload,
        resolved.jwt_secret_key.get_secret_value(),
        algorithm=resolved.jwt_algorithm,
    )
    return token, resolved.access_token_expire_minutes * 60


def decode_access_token(token: str, settings: Settings | None = None) -> AccessTokenClaims:
    """Validate an access token and return its typed claims."""
    resolved = settings or get_settings()

    try:
        payload = jwt.decode(
            token,
            resolved.jwt_secret_key.get_secret_value(),
            algorithms=[resolved.jwt_algorithm],
            audience=resolved.jwt_audience,
            issuer=resolved.jwt_issuer,
            options={
                "require": list(_REQUIRED_CLAIMS),
                "verify_signature": True,
                "verify_exp": True,
                "verify_iat": True,
                "verify_iss": True,
                "verify_aud": True,
            },
        )
    except jwt.PyJWTError as exc:
        raise TokenValidationError("Access token validation failed") from exc

    if payload.get("typ") != ACCESS_TOKEN_TYPE:
        raise TokenValidationError("Unexpected token type")

    try:
        user_id = UUID(str(payload["sub"]))
        session_id = UUID(str(payload["sid"]))
        token_id = UUID(str(payload["jti"]))
        organization_id = UUID(str(payload["org"])) if payload.get("org") else None
        issued_at = datetime.fromtimestamp(int(payload["iat"]), tz=UTC)
        expires_at = datetime.fromtimestamp(int(payload["exp"]), tz=UTC)
    except (KeyError, TypeError, ValueError) as exc:
        raise TokenValidationError("Access token claims are malformed") from exc

    return AccessTokenClaims(
        user_id=user_id,
        session_id=session_id,
        token_id=token_id,
        organization_id=organization_id,
        issued_at=issued_at,
        expires_at=expires_at,
    )


def generate_refresh_token() -> str:
    """Return a high-entropy opaque refresh token (never a JWT)."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    """Return the SHA-256 hex digest stored for a refresh token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """Return a random double-submit CSRF token."""
    return secrets.token_urlsafe(32)


def hash_personal_identifier(value: str) -> str:
    """Hash an IP address or similar identifier before storing it.

    Audit rows and rate-limit keys keep only this digest, so they never contain
    a raw address in the clear.
    """
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:32]


def sanitize_user_agent(value: str | None) -> str | None:
    """Remove control characters and bound the stored user-agent length."""
    if not value:
        return None
    cleaned = "".join(
        character for character in value if character.isprintable() or character == " "
    )
    return cleaned[:255] or None
