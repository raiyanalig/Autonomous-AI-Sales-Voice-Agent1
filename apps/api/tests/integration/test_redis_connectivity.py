"""Integration tests for Redis connectivity and readiness probes."""

import os

import pytest

from app.core.config import Settings
from app.core.redis import build_redis_client, check_redis_connection, close_redis_client
from app.db.session import check_database_connection, dispose_engine

pytestmark = pytest.mark.integration


def _redis_url() -> str:
    value = os.getenv("REDIS_URL")
    if not value:
        pytest.fail("REDIS_URL is not set for integration tests.", pytrace=False)
    return value


async def test_redis_client_connects_and_pings() -> None:
    client = build_redis_client(Settings(_env_file=None, redis_url=_redis_url()))
    try:
        assert await client.ping() is True
    finally:
        await client.aclose()


async def test_redis_readiness_probe_reports_healthy() -> None:
    try:
        assert await check_redis_connection() is True
    finally:
        # The probe uses a process-wide client; dispose it so a later test with
        # a different event loop does not reuse its pooled connection.
        await close_redis_client()


async def test_database_readiness_probe_reports_healthy() -> None:
    try:
        assert await check_database_connection() is True
    finally:
        await dispose_engine()
