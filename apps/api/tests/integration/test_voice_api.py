"""Integration tests for the authenticated voice token endpoints."""

from __future__ import annotations

import asyncio
import os
import time
import uuid
from collections.abc import Iterator
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient
from redis.asyncio import Redis
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.db.models.organization import Organization
from app.db.models.organization_membership import OrganizationMembership
from app.db.models.user import User

pytestmark = pytest.mark.integration

API = "/api/v1"
PASSWORD = "CorrectHorseBattery9"
LIVEKIT_SECRET = "x" * 32


def _email() -> str:
    return f"voice-{uuid.uuid4().hex[:10]}@example.com"


def _clear_rate_limits() -> None:
    async def _run() -> None:
        client = Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
        try:
            keys = [key async for key in client.scan_iter("ratelimit:*")]
            if keys:
                await client.delete(*keys)
        finally:
            await client.aclose()

    asyncio.run(_run())


def _cleanup(emails: list[str]) -> None:
    if not emails:
        return

    async def _run() -> None:
        engine = create_async_engine(os.environ["MIGRATION_DATABASE_URL"], poolclass=NullPool)
        try:
            async with engine.begin() as connection:
                user_ids = (
                    (await connection.execute(select(User.id).where(User.email.in_(emails))))
                    .scalars()
                    .all()
                )
                if not user_ids:
                    return
                organization_ids = (
                    (
                        await connection.execute(
                            select(OrganizationMembership.organization_id).where(
                                OrganizationMembership.user_id.in_(user_ids)
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                if organization_ids:
                    await connection.execute(
                        delete(Organization).where(Organization.id.in_(organization_ids))
                    )
                await connection.execute(delete(User).where(User.id.in_(user_ids)))
        finally:
            await engine.dispose()

    asyncio.run(_run())


@pytest.fixture(autouse=True)
def clean_environment(emails: list[str]) -> Iterator[None]:
    _clear_rate_limits()
    yield
    _cleanup(emails)


@pytest.fixture(name="emails")
def emails_fixture() -> list[str]:
    return []


@pytest.fixture
def configured_voice(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("LIVEKIT_API_KEY", "devkey")
    monkeypatch.setenv("LIVEKIT_API_SECRET", LIVEKIT_SECRET)
    monkeypatch.setenv("LIVEKIT_URL", "ws://127.0.0.1:7880")
    monkeypatch.setenv("LIVEKIT_INTERNAL_URL", "ws://127.0.0.1:7880")
    monkeypatch.setenv("LIVEKIT_AGENT_NAME", "salespilot-voice-agent")
    monkeypatch.setenv("LIVEKIT_TOKEN_TTL_SECONDS", "600")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def unconfigured_voice(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for name in (
        "LIVEKIT_API_KEY",
        "LIVEKIT_API_SECRET",
        "LIVEKIT_URL",
        "LIVEKIT_INTERNAL_URL",
        "LIVEKIT_AGENT_NAME",
        "LIVEKIT_TOKEN_TTL_SECONDS",
    ):
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_owner(client: TestClient, emails: list[str]) -> dict[str, Any]:
    email = _email()
    emails.append(email)
    response = client.post(
        f"{API}/auth/register",
        json={
            "full_name": "Voice Owner",
            "email": email,
            "password": PASSWORD,
            "organization_name": "Voice Test Org",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    body["email"] = email
    return body


def test_voice_endpoints_require_authentication(api_client: TestClient) -> None:
    assert api_client.post(f"{API}/voice/token").status_code == 401
    assert api_client.get(f"{API}/voice/status").status_code == 401


def test_token_creation_requires_voice_configuration(
    api_client: TestClient,
    emails: list[str],
    unconfigured_voice: None,
) -> None:
    owner = _register_owner(api_client, emails)

    response = api_client.post(f"{API}/voice/token", headers=_bearer(owner["access_token"]))

    assert response.status_code == 503
    assert "not configured" in response.json()["error"]["message"].lower()


def test_token_is_scoped_to_one_opaque_room(
    api_client: TestClient,
    emails: list[str],
    configured_voice: None,
) -> None:
    owner = _register_owner(api_client, emails)
    headers = _bearer(owner["access_token"])

    first = api_client.post(f"{API}/voice/token", headers=headers)
    second = api_client.post(f"{API}/voice/token", headers=headers)

    assert first.status_code == 200, first.text
    payload = first.json()
    assert payload["url"] == "ws://127.0.0.1:7880"
    assert payload["room_name"].startswith("voice-")
    assert payload["room_name"] != second.json()["room_name"]
    assert payload["expires_in"] == 600
    assert LIVEKIT_SECRET not in first.text

    claims = jwt.decode(
        payload["token"],
        LIVEKIT_SECRET,
        algorithms=["HS256"],
        options={"verify_aud": False},
    )
    assert claims["video"]["room"] == payload["room_name"]
    assert claims["video"]["roomJoin"] is True
    assert claims["video"]["canPublishSources"] == ["MICROPHONE"]
    assert claims["video"]["canPublishData"] is True
    assert claims["video"]["canSubscribe"] is True
    assert claims["roomConfig"]["agents"][0]["agentName"] == "salespilot-voice-agent"
    assert 590 <= claims["exp"] - int(time.time()) <= 600
    assert claims["sub"] == payload["identity"]


def test_status_reports_configuration_and_server_state(
    api_client: TestClient,
    emails: list[str],
    configured_voice: None,
) -> None:
    owner = _register_owner(api_client, emails)

    response = api_client.get(f"{API}/voice/status", headers=_bearer(owner["access_token"]))

    assert response.status_code == 200
    body = response.json()
    assert body["configured"] is True
    assert body["url"] == "ws://127.0.0.1:7880"
    assert body["agent_name"] == "salespilot-voice-agent"
    assert isinstance(body["reachable"], bool)
    if body["reachable"]:
        assert body["active_rooms"] is not None
        assert body["active_rooms"] >= 0
    else:
        assert body["active_rooms"] is None
