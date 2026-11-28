"""Redis-backed fixed-window rate limiting for authentication endpoints.

The counter update is a single Lua script, so ``INCR`` and the first ``EXPIRE``
are atomic. Identifiers (email addresses, IP addresses) are hashed before they
become Redis keys, so the key space does not store personal data in the clear.

If Redis is unavailable the limiter fails open and logs a structured warning:
an authentication outage caused by the rate limiter would be worse than a
temporary reduction in brute-force protection. Readiness still reports Redis as
unavailable. This trade-off is documented in the authentication architecture.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass

from redis.asyncio import Redis

from app.core.logging import API_LOGGER_NAME

logger = logging.getLogger(API_LOGGER_NAME)

# KEYS[1] = counter key, ARGV[1] = window seconds. Returns the new count.
_COUNTER_SCRIPT = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
  redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return current
"""


@dataclass(frozen=True)
class RateLimitResult:
    """Outcome of one counter increment."""

    allowed: bool
    limit: int
    remaining: int
    retry_after: int


def _hashed_identifier(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:32]


class RateLimiter:
    """Fixed-window limiter bound to one Redis client."""

    def __init__(self, client: Redis) -> None:
        self._client = client

    async def hit(
        self,
        *,
        scope: str,
        identifier: str,
        limit: int,
        window_seconds: int,
    ) -> RateLimitResult:
        key = f"ratelimit:{scope}:{_hashed_identifier(identifier)}"
        try:
            count = int(await self._client.eval(_COUNTER_SCRIPT, 1, key, window_seconds))
        except Exception:
            logger.warning(
                "Rate limiter unavailable; allowing request",
                extra={"event": "ratelimit.unavailable", "path": scope},
            )
            return RateLimitResult(allowed=True, limit=limit, remaining=limit, retry_after=0)

        if count > limit:
            try:
                ttl = int(await self._client.ttl(key))
            except Exception:
                ttl = window_seconds
            return RateLimitResult(
                allowed=False,
                limit=limit,
                remaining=0,
                retry_after=max(ttl, 1),
            )

        return RateLimitResult(
            allowed=True,
            limit=limit,
            remaining=max(limit - count, 0),
            retry_after=0,
        )
