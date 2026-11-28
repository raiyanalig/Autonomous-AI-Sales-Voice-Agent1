"""Fixtures for tests that require real PostgreSQL and Redis.

These tests are marked ``integration`` and are excluded from the unit run:
    uv run pytest -m "not integration"

They fail (rather than skip silently) when the environment is not configured.
"""

import os
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, insert
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.db.models.organization import Organization
from app.db.models.organization_setting import OrganizationSetting
from app.main import app


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        pytest.fail(
            f"{name} is not set. Export DATABASE_URL, MIGRATION_DATABASE_URL and "
            "REDIS_URL before running integration tests (see "
            "docs/development/database-and-migrations.md).",
            pytrace=False,
        )
    return value


@pytest.fixture(name="app_engine")
async def app_engine_fixture() -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(_required("DATABASE_URL"), poolclass=NullPool)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.fixture(name="admin_engine")
async def admin_engine_fixture() -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(_required("MIGRATION_DATABASE_URL"), poolclass=NullPool)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.fixture(name="app_session_factory")
async def app_session_factory_fixture(
    app_engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(app_engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture(name="api_client")
def api_client_fixture() -> Iterator[TestClient]:
    """TestClient with application lifespan.

    Entering the context runs startup/shutdown, so each test gets a fresh
    database pool and Redis client bound to that test's event loop. This avoids
    reusing asyncpg connections across loops.
    """
    with TestClient(app) as client:
        yield client


@dataclass(frozen=True)
class TenantPair:
    """Two isolated tenants seeded through the migration role."""

    organization_a: UUID
    organization_b: UUID
    slug_a: str
    slug_b: str


@pytest.fixture(name="tenants")
async def tenants_fixture(admin_engine: AsyncEngine) -> AsyncIterator[TenantPair]:
    organization_a, organization_b = uuid4(), uuid4()
    suffix = uuid4().hex[:8]
    slug_a = f"test-tenant-a-{suffix}"
    slug_b = f"test-tenant-b-{suffix}"

    async with admin_engine.begin() as connection:
        await connection.execute(
            insert(Organization),
            [
                {
                    "id": organization_a,
                    "name": "Tenant A",
                    "slug": slug_a,
                    "status": "active",
                },
                {
                    "id": organization_b,
                    "name": "Tenant B",
                    "slug": slug_b,
                    "status": "active",
                },
            ],
        )
        await connection.execute(
            insert(OrganizationSetting),
            [
                {
                    "organization_id": organization_a,
                    "key": "theme",
                    "value": {"color": "blue", "tenant": "a"},
                },
                {
                    "organization_id": organization_b,
                    "key": "theme",
                    "value": {"color": "green", "tenant": "b"},
                },
                {
                    "organization_id": organization_b,
                    "key": "api_credentials",
                    "value": {"note": "tenant-b-only"},
                },
            ],
        )

    try:
        yield TenantPair(
            organization_a=organization_a,
            organization_b=organization_b,
            slug_a=slug_a,
            slug_b=slug_b,
        )
    finally:
        async with admin_engine.begin() as connection:
            await connection.execute(
                delete(Organization).where(Organization.id.in_([organization_a, organization_b]))
            )
