"""Unit tests for the Redis-backed fixed-window rate limiter."""

import pytest

from app.core.rate_limit import RateLimiter, _hashed_identifier


class _FakeRedis:
    """Minimal in-memory stand-in exposing only what the limiter uses."""

    def __init__(self) -> None:
        self.store: dict[str, int] = {}
        self.ttls: dict[str, int] = {}
        self.fail = False

    async def eval(self, script, numkeys, *args) -> int:
        if self.fail:
            raise ConnectionError("redis down")
        key, window = args[0], int(args[1])
        current = self.store.get(key, 0) + 1
        self.store[key] = current
        if current == 1:
            self.ttls[key] = window
        return current

    async def ttl(self, key: str) -> int:
        return self.ttls.get(key, 0)


def test_hashed_identifier_hides_raw_value() -> None:
    digest = _hashed_identifier("user@example.com")

    assert digest != "user@example.com"
    assert len(digest) == 32


async def test_first_hit_is_allowed() -> None:
    limiter = RateLimiter(_FakeRedis())

    result = await limiter.hit(
        scope="auth.login.identity",
        identifier="user@example.com",
        limit=5,
        window_seconds=300,
    )

    assert result.allowed is True
    assert result.remaining == 4
    assert result.retry_after == 0


async def test_hits_within_limit_are_allowed() -> None:
    limiter = RateLimiter(_FakeRedis())

    for _ in range(5):
        result = await limiter.hit(
            scope="auth.login.identity",
            identifier="user@example.com",
            limit=5,
            window_seconds=300,
        )
        assert result.allowed is True

    assert result.remaining == 0


async def test_exceeding_limit_is_rejected_with_retry_after() -> None:
    limiter = RateLimiter(_FakeRedis())

    for _ in range(5):
        await limiter.hit(
            scope="auth.login.identity",
            identifier="user@example.com",
            limit=5,
            window_seconds=300,
        )
    result = await limiter.hit(
        scope="auth.login.identity",
        identifier="user@example.com",
        limit=5,
        window_seconds=300,
    )

    assert result.allowed is False
    assert result.remaining == 0
    assert result.retry_after >= 1


async def test_different_scopes_are_independent() -> None:
    limiter = RateLimiter(_FakeRedis())

    await limiter.hit(
        scope="auth.login.identity",
        identifier="user@example.com",
        limit=1,
        window_seconds=300,
    )
    result = await limiter.hit(
        scope="auth.register.ip",
        identifier="user@example.com",
        limit=1,
        window_seconds=300,
    )

    assert result.allowed is True


async def test_different_identifiers_are_independent() -> None:
    limiter = RateLimiter(_FakeRedis())

    await limiter.hit(
        scope="auth.login.identity",
        identifier="user-a@example.com",
        limit=1,
        window_seconds=300,
    )
    result = await limiter.hit(
        scope="auth.login.identity",
        identifier="user-b@example.com",
        limit=1,
        window_seconds=300,
    )

    assert result.allowed is True


async def test_redis_failure_fails_open(monkeypatch) -> None:
    client = _FakeRedis()
    client.fail = True
    limiter = RateLimiter(client)

    result = await limiter.hit(
        scope="auth.login.identity",
        identifier="user@example.com",
        limit=5,
        window_seconds=300,
    )

    assert result.allowed is True
    assert result.remaining == 5


@pytest.mark.parametrize("limit", [0, -1])
async def test_zero_or_negative_limit_rejects_every_request(limit: int) -> None:
    limiter = RateLimiter(_FakeRedis())

    result = await limiter.hit(
        scope="auth.login.identity",
        identifier="user@example.com",
        limit=limit,
        window_seconds=300,
    )

    assert result.allowed is False
