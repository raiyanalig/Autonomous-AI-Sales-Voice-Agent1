"""Redis client factory, readiness probe and shutdown handling."""

import logging

from redis.asyncio import Redis, from_url

from app.core.config import Settings, get_settings
from app.core.logging import API_LOGGER_NAME

logger = logging.getLogger(API_LOGGER_NAME)

_client: Redis | None = None


def build_redis_client(settings: Settings | None = None) -> Redis:
    """Create an async Redis client with pool and socket timeouts."""
    resolved = settings or get_settings()
    return from_url(
        resolved.redis_url,
        encoding="utf-8",
        decode_responses=True,
        socket_timeout=3.0,
        socket_connect_timeout=3.0,
        health_check_interval=30,
    )


def get_redis_client() -> Redis:
    """Return the process-wide Redis client, creating it lazily."""
    global _client
    if _client is None:
        _client = build_redis_client()
    return _client


async def check_redis_connection() -> bool:
    """Return True when Redis answers PING."""
    try:
        return bool(await get_redis_client().ping())
    except Exception:
        logger.warning(
            "Redis readiness check failed",
            extra={"event": "readiness.redis_failed"},
        )
        return False


async def close_redis_client() -> None:
    """Close pooled Redis connections during application shutdown."""
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None
