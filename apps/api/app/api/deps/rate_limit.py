"""Request metadata and Redis rate-limit helpers."""

from __future__ import annotations

from fastapi import Request

from app.core.errors import RateLimitedError
from app.core.rate_limit import RateLimiter
from app.core.redis import get_redis_client
from app.core.request_context import get_request_id
from app.core.security.tokens import hash_personal_identifier


def client_ip(request: Request) -> str:
    """Return the direct peer address.

    Forwarded headers are intentionally ignored: without a configured trusted
    proxy they are attacker-controlled and would let a client choose its own
    rate-limit bucket. A deployment behind a proxy must add explicit trusted
    proxy handling before relying on forwarded addresses.
    """
    return request.client.host if request.client else "unknown"


def current_request_id() -> str | None:
    return get_request_id()


def get_rate_limiter() -> RateLimiter:
    return RateLimiter(get_redis_client())


async def enforce_rate_limit(
    limiter: RateLimiter,
    *,
    scope: str,
    identifier: str,
    limit: int,
    window_seconds: int,
) -> None:
    result = await limiter.hit(
        scope=scope,
        identifier=identifier,
        limit=limit,
        window_seconds=window_seconds,
    )
    if not result.allowed:
        raise RateLimitedError(result.retry_after)


def hashed_ip(request: Request) -> str:
    return hash_personal_identifier(client_ip(request))
