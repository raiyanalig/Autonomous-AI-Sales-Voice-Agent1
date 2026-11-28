"""Row-level security tests executed with the restricted runtime role."""

import uuid

import pytest
from sqlalchemy import insert, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine

from app.db.models.organization_setting import OrganizationSetting
from app.db.tenant import TenantContextError, set_tenant_context

pytestmark = pytest.mark.integration

TENANT_SETTING = "app.current_tenant_id"


async def _begin_as(connection, tenant_id: uuid.UUID):
    transaction = await connection.begin()
    await connection.execute(
        text("SELECT set_config(:name, :tenant, true)"),
        {"name": TENANT_SETTING, "tenant": str(tenant_id)},
    )
    return transaction


async def test_organization_a_sees_its_own_record(app_engine: AsyncEngine, tenants) -> None:
    async with app_engine.connect() as connection:
        transaction = await _begin_as(connection, tenants.organization_a)
        try:
            rows = (await connection.execute(text("SELECT id, slug FROM organizations"))).all()
        finally:
            await transaction.rollback()

    assert rows == [(tenants.organization_a, tenants.slug_a)]


async def test_organization_b_sees_its_own_record(app_engine: AsyncEngine, tenants) -> None:
    async with app_engine.connect() as connection:
        transaction = await _begin_as(connection, tenants.organization_b)
        try:
            rows = (await connection.execute(text("SELECT id, slug FROM organizations"))).all()
        finally:
            await transaction.rollback()

    assert rows == [(tenants.organization_b, tenants.slug_b)]


async def test_tenant_a_cannot_read_tenant_b_settings(app_engine: AsyncEngine, tenants) -> None:
    async with app_engine.connect() as connection:
        transaction = await _begin_as(connection, tenants.organization_a)
        try:
            rows = (
                await connection.execute(
                    text("SELECT organization_id, key FROM organization_settings")
                )
            ).all()
        finally:
            await transaction.rollback()

    assert rows == [(tenants.organization_a, "theme")]
    assert tenants.organization_b not in {row[0] for row in rows}


async def test_tenant_a_cannot_update_tenant_b_settings(
    app_engine: AsyncEngine, admin_engine: AsyncEngine, tenants
) -> None:
    async with app_engine.connect() as connection:
        transaction = await _begin_as(connection, tenants.organization_a)
        try:
            result = await connection.execute(
                text(
                    "UPDATE organization_settings SET value = CAST(:value AS jsonb) "
                    "WHERE organization_id = :tenant"
                ),
                {"value": '{"tampered": true}', "tenant": str(tenants.organization_b)},
            )
        finally:
            await transaction.rollback()

    assert result.rowcount == 0

    async with admin_engine.connect() as connection:
        value = (
            await connection.execute(
                text(
                    "SELECT value FROM organization_settings "
                    "WHERE organization_id = :tenant AND key = 'theme'"
                ),
                {"tenant": str(tenants.organization_b)},
            )
        ).scalar_one()
    assert value == {"color": "green", "tenant": "b"}


async def test_tenant_a_cannot_insert_a_row_for_tenant_b(app_engine: AsyncEngine, tenants) -> None:
    async with app_engine.connect() as connection:
        transaction = await connection.begin()
        try:
            await connection.execute(
                text("SELECT set_config(:name, :tenant, true)"),
                {"name": TENANT_SETTING, "tenant": str(tenants.organization_a)},
            )
            with pytest.raises(DBAPIError) as exc_info:
                await connection.execute(
                    insert(OrganizationSetting).values(
                        id=uuid.uuid4(),
                        organization_id=tenants.organization_b,
                        key="intrusion",
                        value={"x": 1},
                    )
                )
            assert "row-level security" in str(exc_info.value.orig).lower()
        finally:
            await transaction.rollback()


async def test_missing_tenant_context_returns_no_tenant_rows(
    app_engine: AsyncEngine,
) -> None:
    async with app_engine.connect() as connection:
        transaction = await connection.begin()
        try:
            organizations = (
                await connection.execute(text("SELECT count(*) FROM organizations"))
            ).scalar_one()
            settings = (
                await connection.execute(text("SELECT count(*) FROM organization_settings"))
            ).scalar_one()
        finally:
            await transaction.rollback()

    assert organizations == 0
    assert settings == 0


async def test_tenant_context_is_cleared_at_transaction_boundary(
    app_engine: AsyncEngine, tenants
) -> None:
    async with app_engine.connect() as connection:
        transaction = await _begin_as(connection, tenants.organization_a)
        await transaction.commit()

        transaction = await connection.begin()
        try:
            current = (
                await connection.execute(
                    text("SELECT current_setting('app.current_tenant_id', true)")
                )
            ).scalar()
            visible = (
                await connection.execute(text("SELECT count(*) FROM organizations"))
            ).scalar_one()
        finally:
            await transaction.rollback()

    assert current in (None, "")
    assert visible == 0


async def test_runtime_role_cannot_bypass_rls(app_engine: AsyncEngine) -> None:
    async with app_engine.connect() as connection:
        row = (
            (
                await connection.execute(
                    text(
                        "SELECT current_user AS role, "
                        "(SELECT rolsuper FROM pg_roles WHERE rolname = current_user) AS superuser, "
                        "(SELECT rolbypassrls FROM pg_roles WHERE rolname = current_user) AS bypassrls"
                    )
                )
            )
            .mappings()
            .one()
        )

    assert row["superuser"] is False
    assert row["bypassrls"] is False


async def test_runtime_and_migration_roles_are_different(
    app_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    async with app_engine.connect() as connection:
        app_role = (await connection.execute(text("SELECT current_user"))).scalar_one()
    async with admin_engine.connect() as connection:
        admin_role = (await connection.execute(text("SELECT current_user"))).scalar_one()
        owners = set(
            (
                await connection.execute(
                    text(
                        "SELECT DISTINCT tableowner FROM pg_tables "
                        "WHERE schemaname = 'public' AND tablename IN "
                        "('organizations', 'organization_settings')"
                    )
                )
            )
            .scalars()
            .all()
        )

    assert app_role != admin_role
    assert owners == {admin_role}
    assert app_role not in owners


async def test_set_tenant_context_requires_an_active_transaction(
    app_session_factory,
) -> None:
    async with app_session_factory() as session:
        with pytest.raises(TenantContextError):
            await set_tenant_context(session, uuid.uuid4())


async def test_tenant_context_helper_applies_to_queries(app_session_factory, tenants) -> None:
    async with app_session_factory() as session, session.begin():
        await set_tenant_context(session, tenants.organization_a)
        rows = (await session.execute(text("SELECT id FROM organizations"))).scalars().all()

    assert rows == [tenants.organization_a]
