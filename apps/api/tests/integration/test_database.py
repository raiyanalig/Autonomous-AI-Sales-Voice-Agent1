"""Integration tests for schema, constraints, JSONB and migrations."""

import uuid

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import insert, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from app.db.models.organization import Organization
from app.db.models.organization_setting import OrganizationSetting
from app.db.tenant import set_tenant_context
from app.repositories.organization_setting_repository import (
    OrganizationSettingRepository,
)

pytestmark = pytest.mark.integration


async def test_database_connectivity(app_engine: AsyncEngine) -> None:
    async with app_engine.connect() as connection:
        assert (await connection.execute(text("SELECT 1"))).scalar_one() == 1


async def test_pgvector_extension_is_installed(admin_engine: AsyncEngine) -> None:
    async with admin_engine.connect() as connection:
        version = (
            await connection.execute(
                text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            )
        ).scalar_one_or_none()

    assert version is not None
    assert version.startswith("0.")


async def test_database_is_at_alembic_head(admin_engine: AsyncEngine) -> None:
    config = Config("alembic.ini")
    head = ScriptDirectory.from_config(config).get_current_head()

    async with admin_engine.connect() as connection:
        current = (
            await connection.execute(text("SELECT version_num FROM alembic_version"))
        ).scalar_one()

    assert current == head


async def test_jsonb_round_trip_through_repository(app_session_factory, tenants) -> None:
    payload = {"nested": {"list": [1, 2, 3]}, "enabled": True}

    async with app_session_factory() as session:
        async with session.begin():
            await set_tenant_context(session, tenants.organization_a)
            repository = OrganizationSettingRepository(session)
            await repository.upsert(
                organization_id=tenants.organization_a,
                key="preferences",
                value=payload,
            )

        async with session.begin():
            await set_tenant_context(session, tenants.organization_a)
            stored = await repository.get_by_key(
                organization_id=tenants.organization_a, key="preferences"
            )

    assert stored is not None
    assert stored.value == payload


async def test_foreign_key_is_enforced(admin_engine: AsyncEngine) -> None:
    async with admin_engine.connect() as connection:
        transaction = await connection.begin()
        try:
            with pytest.raises(IntegrityError):
                await connection.execute(
                    insert(OrganizationSetting).values(
                        id=uuid.uuid4(),
                        organization_id=uuid.uuid4(),
                        key="orphan",
                        value={"x": 1},
                    )
                )
        finally:
            await transaction.rollback()


async def test_unique_organization_slug_is_enforced(admin_engine: AsyncEngine, tenants) -> None:
    async with admin_engine.connect() as connection:
        transaction = await connection.begin()
        try:
            with pytest.raises(IntegrityError):
                await connection.execute(
                    insert(Organization).values(
                        id=uuid.uuid4(),
                        name="Duplicate",
                        slug=tenants.slug_a,
                        status="active",
                    )
                )
        finally:
            await transaction.rollback()


async def test_unique_setting_key_per_organization(admin_engine: AsyncEngine, tenants) -> None:
    async with admin_engine.connect() as connection:
        transaction = await connection.begin()
        try:
            with pytest.raises(IntegrityError):
                await connection.execute(
                    insert(OrganizationSetting).values(
                        id=uuid.uuid4(),
                        organization_id=tenants.organization_b,
                        key="theme",
                        value={"duplicate": True},
                    )
                )
        finally:
            await transaction.rollback()


async def test_runtime_role_cannot_modify_alembic_bookkeeping(
    app_engine: AsyncEngine,
) -> None:
    """The restricted role must not be able to rewrite the migration version."""
    async with app_engine.connect() as connection:
        transaction = await connection.begin()
        try:
            with pytest.raises(DBAPIError):
                await connection.execute(
                    text("UPDATE alembic_version SET version_num = version_num")
                )
        finally:
            await transaction.rollback()


async def test_organization_status_check_constraint(
    admin_engine: AsyncEngine,
) -> None:
    async with admin_engine.connect() as connection:
        transaction = await connection.begin()
        try:
            with pytest.raises(IntegrityError):
                # Raw SQL bypasses SQLAlchemy's client-side enum validation so
                # the database check constraint is what rejects the value.
                await connection.execute(
                    text(
                        "INSERT INTO organizations (id, name, slug, status) "
                        "VALUES (:id, :name, :slug, 'bogus')"
                    ),
                    {
                        "id": uuid.uuid4(),
                        "name": "Bad status",
                        "slug": f"bad-status-{uuid.uuid4().hex[:8]}",
                    },
                )
        finally:
            await transaction.rollback()
