"""Unit tests for the Redis client factory and readiness probe."""

import app.core.redis as redis_module
from app.core.config import Settings
from app.core.redis import build_redis_client, check_redis_connection, close_redis_client


async def test_build_redis_client_uses_configured_connection() -> None:
    settings = Settings(
        _env_file=None,
        redis_url="rediss://cache.example.com:6380/2",
    )

    client = build_redis_client(settings)
    try:
        kwargs = client.connection_pool.connection_kwargs
        assert kwargs["host"] == "cache.example.com"
        assert kwargs["port"] == 6380
        assert kwargs["db"] == 2
        assert kwargs["socket_timeout"] == 3.0
    finally:
        await client.aclose()


async def test_check_redis_connection_returns_false_when_ping_fails(monkeypatch) -> None:
    class FailingClient:
        async def ping(self) -> bool:
            raise RuntimeError("redis down")

    monkeypatch.setattr("app.core.redis.get_redis_client", lambda: FailingClient())

    assert await check_redis_connection() is False


async def test_close_redis_client_closes_and_clears_the_global(monkeypatch) -> None:
    class FakeClient:
        closed = False

        async def aclose(self) -> None:
            self.closed = True

    client = FakeClient()
    monkeypatch.setattr(redis_module, "_client", client)

    await close_redis_client()

    assert client.closed is True
    assert redis_module._client is None
