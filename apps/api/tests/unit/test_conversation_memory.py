"""Unit tests for the contextual conversation memory service."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from app.services.conversation_memory import (
    SHORT_TERM_MAX_MESSAGES,
    SHORT_TERM_TTL_SECONDS,
    ConversationMemoryService,
    MemoryKey,
)


class _FakeRedis:
    """In-memory stand-in for the org+customer-scoped short-term store."""

    def __init__(self) -> None:
        self._data: dict[str, str] = {}
        self._ttl: dict[str, int] = {}
        self.deleted: list[str] = []

    async def get(self, key: str):
        return self._data.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:  # noqa: ANN001
        self._data[key] = value
        self._ttl[key] = ex or 0

    async def delete(self, key: str) -> None:
        self.deleted.append(key)
        self._data.pop(key, None)


class _FakeSession:
    def in_transaction(self) -> bool:
        return False


def _service(redis: _FakeRedis) -> ConversationMemoryService:
    return ConversationMemoryService(_FakeSession(), redis=redis)


def test_memory_key_is_org_scoped() -> None:
    org = uuid.uuid4()
    key = MemoryKey.recent(org, "cust-1")
    assert str(org) in key
    assert "cust-1" in key
    # A different org with the same customer must produce a different key.
    assert key != MemoryKey.recent(uuid.uuid4(), "cust-1")


async def test_add_and_get_recent_messages() -> None:
    redis = _FakeRedis()
    service = _service(redis)
    org = uuid.uuid4()
    await service.add_message(org, "cust-1", "user", "hello")
    await service.add_message(org, "cust-1", "assistant", "hi there")
    messages = await service.get_recent(org, "cust-1")
    assert messages == [
        {"role": "user", "content": "hello"},
        {"role": "assistant", "content": "hi there"},
    ]
    # The stored blob must carry the TTL for the short-term window.
    key = MemoryKey.recent(org, "cust-1")
    assert redis._ttl[key] == SHORT_TERM_TTL_SECONDS


async def test_short_term_capped() -> None:
    redis = _FakeRedis()
    service = _service(redis)
    org = uuid.uuid4()
    count = SHORT_TERM_MAX_MESSAGES + 10
    for i in range(count):
        await service.add_message(org, "cust-1", "user", f"m{i}")
    messages = await service.get_recent(org, "cust-1")
    assert len(messages) == SHORT_TERM_MAX_MESSAGES
    assert messages[0]["content"] == f"m{count - SHORT_TERM_MAX_MESSAGES}"


async def test_clear_recent_deletes_key() -> None:
    redis = _FakeRedis()
    service = _service(redis)
    org = uuid.uuid4()
    await service.add_message(org, "cust-1", "user", "hello")
    await service.clear_recent(org, "cust-1")
    assert await service.get_recent(org, "cust-1") == []
    assert MemoryKey.recent(org, "cust-1") in redis.deleted


async def test_redis_failure_degrades_gracefully() -> None:
    class _BrokenRedis:
        async def get(self, key):  # noqa: ANN001
            raise RuntimeError("redis down")

        async def set(self, *args, **kwargs):  # noqa: ANN002, ANN003
            raise RuntimeError("redis down")

        async def delete(self, *args, **kwargs):  # noqa: ANN002, ANN003
            raise RuntimeError("redis down")

    service = _service(_BrokenRedis())
    org = uuid.uuid4()
    # Memory must never block the conversation when Redis is unavailable.
    await service.add_message(org, "cust-1", "user", "hello")
    assert await service.get_recent(org, "cust-1") == []
    await service.clear_recent(org, "cust-1")


def test_expired_logs() -> None:
    service = ConversationMemoryService
    now = datetime.now(UTC)
    # Retained rows never expire.
    assert not service._expired(SimpleNamespace(_retained=True, expires_at=now - timedelta(days=1)))
    # Non-retained with a future expiry is still valid.
    assert not service._expired(
        SimpleNamespace(_retained=False, expires_at=now + timedelta(days=1))
    )
    # Non-retained with a past expiry is treated as absent.
    assert service._expired(SimpleNamespace(_retained=False, expires_at=now - timedelta(days=1)))
    # No expiry means it never expires.
    assert not service._expired(SimpleNamespace(_retained=False, expires_at=None))
