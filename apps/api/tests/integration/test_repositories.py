"""Integration tests for repositories and the service transaction boundary."""

import uuid

import pytest
from sqlalchemy import delete, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from app.db.models.organization import Organization, OrganizationStatus
from app.db.tenant import set_tenant_context
from app.repositories.organization_repository import OrganizationRepository
from app.services.organization_service import (
    OrganizationService,
    OrganizationSettingService,
)

pytestmark = pytest.mark.integration


async def test_organization_service_creates_and_reads(
    app_session_factory, admin_engine: AsyncEngine
) -> None:
    created_id = None
    try:
        async with app_session_factory() as session:
            service = OrganizationService(session)
            created = await service.create_organization(
                name="Service Test Org",
                slug=f"service-test-{uuid.uuid4().hex[:8]}",
            )
            created_id = created.id
            fetched = await service.get_organization(created.id)

        assert fetched is not None
        assert fetched.id == created_id
        assert fetched.name == "Service Test Org"
    finally:
        if created_id is not None:
            async with admin_engine.begin() as connection:
                await connection.execute(delete(Organization).where(Organization.id == created_id))


async def test_repository_updates_and_lists_within_tenant(
    app_session_factory, admin_engine: AsyncEngine, tenants
) -> None:
    async with app_session_factory() as session, session.begin():
        await set_tenant_context(session, tenants.organization_a)
        repository = OrganizationRepository(session)

        listed = await repository.list_organizations()
        by_slug = await repository.get_by_slug(tenants.slug_a)
        updated = await repository.update(
            by_slug,
            name="Tenant A Renamed",
            status=OrganizationStatus.SUSPENDED,
        )

        assert [organization.id for organization in listed] == [tenants.organization_a]
        assert by_slug is not None
        assert updated.name == "Tenant A Renamed"
        assert updated.status == OrganizationStatus.SUSPENDED

    async with admin_engine.connect() as connection:
        stored_name, stored_status = (
            await connection.execute(
                text("SELECT name, status FROM organizations WHERE id = :tenant"),
                {"tenant": str(tenants.organization_a)},
            )
        ).one()

    assert stored_name == "Tenant A Renamed"
    assert stored_status == "suspended"


async def test_repository_returns_none_for_missing_records(app_session_factory, tenants) -> None:
    async with app_session_factory() as session, session.begin():
        await set_tenant_context(session, tenants.organization_a)
        repository = OrganizationRepository(session)

        assert await repository.get_by_id(uuid.uuid4()) is None
        assert await repository.get_by_slug("missing-slug") is None


async def test_duplicate_slug_raises_integrity_error(app_session_factory, tenants) -> None:
    async with app_session_factory() as session:
        service = OrganizationService(session)
        with pytest.raises(IntegrityError):
            await service.create_organization(
                name="Duplicate Slug",
                slug=tenants.slug_a,
            )


async def test_setting_service_upsert_get_list_delete(app_session_factory, tenants) -> None:
    async with app_session_factory() as session:
        service = OrganizationSettingService(session)

        created = await service.set_setting(
            organization_id=tenants.organization_a,
            key="booking",
            value={"window": "09:00"},
        )
        updated = await service.set_setting(
            organization_id=tenants.organization_a,
            key="booking",
            value={"window": "10:00"},
        )
        fetched = await service.get_setting(organization_id=tenants.organization_a, key="booking")
        listed = await service.list_settings(organization_id=tenants.organization_a)

        assert created.id == updated.id
        assert fetched is not None
        assert fetched.value == {"window": "10:00"}
        assert {setting.key for setting in listed} == {"theme", "booking"}

        deleted = await service.delete_setting(
            organization_id=tenants.organization_a, key="booking"
        )
        missing = await service.get_setting(organization_id=tenants.organization_a, key="booking")

    assert deleted is True
    assert missing is None


async def test_setting_delete_returns_false_for_unknown_key(app_session_factory, tenants) -> None:
    async with app_session_factory() as session:
        service = OrganizationSettingService(session)
        assert (
            await service.delete_setting(organization_id=tenants.organization_a, key="not-present")
            is False
        )
