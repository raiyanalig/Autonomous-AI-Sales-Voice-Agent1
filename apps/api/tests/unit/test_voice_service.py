"""Unit tests for LiveKit token minting and voice configuration."""

from __future__ import annotations

import time
from types import SimpleNamespace
from uuid import uuid4

import jwt
import pytest

from app.core.config import Settings
from app.core.errors import VoiceNotConfiguredError
from app.services.voice_service import VoiceService

SECRET = "x" * 32


def _settings(**overrides) -> Settings:
    values = {
        "livekit_api_key": "devkey",
        "livekit_api_secret": SECRET,
        "livekit_url": "ws://localhost:7880",
        "livekit_agent_name": "salespilot-voice-agent",
        "livekit_token_ttl_seconds": 600,
    }
    values.update(overrides)
    return Settings(**values)


def _actor():
    user = SimpleNamespace(id=uuid4(), full_name="Voice Tester")
    membership = SimpleNamespace(id=uuid4(), organization_id=uuid4())
    return user, membership


def test_token_is_short_lived_and_room_scoped() -> None:
    user, membership = _actor()
    result = VoiceService(_settings()).create_token(user=user, membership=membership)

    claims = jwt.decode(
        result.token,
        SECRET,
        algorithms=["HS256"],
        options={"verify_aud": False},
    )

    assert claims["sub"] == result.identity == f"member-{membership.id}"
    assert claims["video"]["room"] == result.room_name
    assert claims["video"]["roomJoin"] is True
    assert claims["video"]["canPublish"] is True
    assert claims["video"]["canSubscribe"] is True
    assert claims["video"]["canPublishData"] is True
    assert claims["video"]["canPublishSources"] == ["MICROPHONE"]
    assert claims["roomConfig"]["agents"][0]["agentName"] == "salespilot-voice-agent"
    assert 590 <= claims["exp"] - int(time.time()) <= 600
    assert result.url == "ws://localhost:7880"
    assert result.expires_in == 600


def test_room_names_are_opaque_and_unique() -> None:
    user, membership = _actor()
    service = VoiceService(_settings())

    first = service.create_token(user=user, membership=membership)
    second = service.create_token(user=user, membership=membership)

    assert first.room_name.startswith("voice-")
    assert first.room_name != second.room_name
    assert str(membership.organization_id) not in first.room_name


def test_identity_uses_membership_not_email() -> None:
    user, membership = _actor()
    result = VoiceService(_settings()).create_token(user=user, membership=membership)

    assert result.identity == f"member-{membership.id}"
    assert "voice-tester" not in result.identity.lower()


def test_unconfigured_service_rejects_token_creation() -> None:
    user, membership = _actor()

    with pytest.raises(VoiceNotConfiguredError):
        VoiceService(Settings()).create_token(user=user, membership=membership)


def test_configured_service_uses_custom_ttl_and_agent_name() -> None:
    user, membership = _actor()
    result = VoiceService(
        _settings(
            livekit_token_ttl_seconds=120,
            livekit_agent_name="custom-agent",
        )
    ).create_token(user=user, membership=membership)

    claims = jwt.decode(
        result.token,
        SECRET,
        algorithms=["HS256"],
        options={"verify_aud": False},
    )
    assert 110 <= claims["exp"] - int(time.time()) <= 120
    assert claims["roomConfig"]["agents"][0]["agentName"] == "custom-agent"


async def test_status_reports_unconfigured_without_network_call() -> None:
    status = await VoiceService(Settings()).get_status()

    assert status.configured is False
    assert status.reachable is False
    assert status.active_rooms is None
    assert status.agent_name == "salespilot-voice-agent"
