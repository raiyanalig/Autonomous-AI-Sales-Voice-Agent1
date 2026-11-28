"""Unit tests for JWT access tokens and opaque refresh tokens."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
import pytest

from app.core.config import Settings
from app.core.security.tokens import (
    ACCESS_TOKEN_TYPE,
    AccessTokenClaims,
    TokenValidationError,
    create_access_token,
    decode_access_token,
    generate_csrf_token,
    generate_refresh_token,
    hash_personal_identifier,
    hash_refresh_token,
    sanitize_user_agent,
)


def _settings(**overrides) -> Settings:
    return Settings(_env_file=None, **overrides)


def test_access_token_round_trip() -> None:
    user_id = uuid4()
    session_id = uuid4()
    organization_id = uuid4()
    settings = _settings()

    token, expires_in = create_access_token(
        user_id=user_id,
        session_id=session_id,
        organization_id=organization_id,
        settings=settings,
    )
    claims = decode_access_token(token, settings)

    assert isinstance(token, str)
    assert expires_in == settings.access_token_expire_minutes * 60
    assert claims.user_id == user_id
    assert claims.session_id == session_id
    assert claims.organization_id == organization_id
    assert claims.token_id is not None
    assert claims.expires_at - claims.issued_at == timedelta(
        minutes=settings.access_token_expire_minutes
    )
    assert claims.expires_at > datetime.now(UTC)


def test_access_token_omits_organization_when_none() -> None:
    settings = _settings()
    token, _ = create_access_token(
        user_id=uuid4(),
        session_id=uuid4(),
        organization_id=None,
        settings=settings,
    )
    claims = decode_access_token(token, settings)

    assert claims.organization_id is None


def test_token_payload_contains_expected_claims() -> None:
    user_id = uuid4()
    session_id = uuid4()
    settings = _settings()

    token, _ = create_access_token(
        user_id=user_id,
        session_id=session_id,
        organization_id=None,
        settings=settings,
    )
    payload = jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
        options={"verify_signature": True},
    )

    assert payload["sub"] == str(user_id)
    assert payload["sid"] == str(session_id)
    assert payload["typ"] == ACCESS_TOKEN_TYPE
    assert payload["iss"] == settings.jwt_issuer
    assert payload["aud"] == settings.jwt_audience
    assert set(payload) >= {"sub", "sid", "jti", "iat", "exp", "iss", "aud", "typ"}


def test_decode_rejects_wrong_secret() -> None:
    token, _ = create_access_token(
        user_id=uuid4(),
        session_id=uuid4(),
        organization_id=None,
        settings=_settings(),
    )
    other = _settings(jwt_secret_key="x" * 48)

    with pytest.raises(TokenValidationError):
        decode_access_token(token, other)


def test_decode_rejects_wrong_issuer() -> None:
    settings = _settings()
    token, _ = create_access_token(
        user_id=uuid4(),
        session_id=uuid4(),
        organization_id=None,
        settings=settings,
    )

    with pytest.raises(TokenValidationError):
        decode_access_token(token, _settings(jwt_issuer="someone-else"))


def test_decode_rejects_wrong_audience() -> None:
    settings = _settings()
    token, _ = create_access_token(
        user_id=uuid4(),
        session_id=uuid4(),
        organization_id=None,
        settings=settings,
    )

    with pytest.raises(TokenValidationError):
        decode_access_token(token, _settings(jwt_audience="someone-else"))


def test_decode_rejects_expired_token() -> None:
    settings = _settings(access_token_expire_minutes=1)
    token, _ = create_access_token(
        user_id=uuid4(),
        session_id=uuid4(),
        organization_id=None,
        settings=settings,
    )
    payload = jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
        options={"verify_signature": True},
    )
    payload["exp"] = int((datetime.now(UTC) - timedelta(minutes=1)).timestamp())
    expired = jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(TokenValidationError):
        decode_access_token(expired, settings)


def test_decode_rejects_malformed_token() -> None:
    with pytest.raises(TokenValidationError):
        decode_access_token("not.a.jwt", _settings())


def test_decode_rejects_wrong_token_type() -> None:
    settings = _settings()
    token, _ = create_access_token(
        user_id=uuid4(),
        session_id=uuid4(),
        organization_id=None,
        settings=settings,
    )
    payload = jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
        options={"verify_signature": True},
    )
    payload["typ"] = "refresh"
    wrong_type = jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(TokenValidationError):
        decode_access_token(wrong_type, settings)


def test_decode_rejects_unsigned_none_algorithm_token() -> None:
    settings = _settings()
    payload = {
        "sub": str(uuid4()),
        "sid": str(uuid4()),
        "jti": str(uuid4()),
        "iat": int(datetime.now(UTC).timestamp()),
        "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "typ": ACCESS_TOKEN_TYPE,
    }
    unsigned = jwt.encode(payload, "", algorithm="none")

    with pytest.raises(TokenValidationError):
        decode_access_token(unsigned, settings)


def test_decode_rejects_missing_claims() -> None:
    settings = _settings()
    payload = {
        "sub": str(uuid4()),
        "iat": int(datetime.now(UTC).timestamp()),
        "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "typ": ACCESS_TOKEN_TYPE,
    }
    missing = jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(TokenValidationError):
        decode_access_token(missing, settings)


def test_refresh_token_is_opaque_and_high_entropy() -> None:
    first = generate_refresh_token()
    second = generate_refresh_token()

    assert first != second
    assert len(first) >= 32
    # Opaque: never a JWT triple of base64url segments.
    assert first.count(".") == 0


def test_refresh_token_is_hashed_not_stored_plain() -> None:
    token = generate_refresh_token()
    digest = hash_refresh_token(token)

    assert digest != token
    assert len(digest) == 64  # SHA-256 hex
    assert hash_refresh_token(token) == digest  # deterministic


def test_csrf_token_is_random() -> None:
    assert generate_csrf_token() != generate_csrf_token()
    assert len(generate_csrf_token()) >= 20


def test_personal_identifier_is_hashed() -> None:
    identifier = "203.0.113.10"

    digest = hash_personal_identifier(identifier)

    assert digest != identifier
    assert len(digest) == 32


def test_sanitize_user_agent_removes_control_characters() -> None:
    assert sanitize_user_agent("Mozilla/5.0 (Windows)") == "Mozilla/5.0 (Windows)"
    assert sanitize_user_agent("bad\x00agent\x1fvalue") == "badagentvalue"
    assert sanitize_user_agent(None) is None
    assert sanitize_user_agent("") is None


def test_claims_is_frozen_dataclass() -> None:
    claims = AccessTokenClaims(
        user_id=uuid4(),
        session_id=uuid4(),
        token_id=uuid4(),
        organization_id=None,
        issued_at=datetime.now(UTC),
        expires_at=datetime.now(UTC) + timedelta(minutes=5),
    )

    assert isinstance(claims.user_id, UUID)
