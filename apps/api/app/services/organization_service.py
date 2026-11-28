"""Service layer: use cases and explicit transaction boundaries.

Routes (when they exist) call a service; the service opens the transaction and
sets the tenant context; repositories only build and execute statements.
"""

from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.organization import Organization
from app.db.models.organization_setting import OrganizationSetting
from app.db.tenant import set_tenant_context
from app.db.transaction import atomic
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.organization_setting_repository import (
    OrganizationSettingRepository,
)


class OrganizationService:
    """Organization use cases owned by one transaction per call."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._organizations = OrganizationRepository(session)

    async def create_organization(self, *, name: str, slug: str) -> Organization:
        organization_id = uuid4()
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            return await self._organizations.create(
                name=name,
                slug=slug,
                organization_id=organization_id,
            )

    async def get_organization(self, organization_id: UUID) -> Organization | None:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            return await self._organizations.get_by_id(organization_id)


class OrganizationSettingService:
    """Setting use cases scoped to the caller's organization."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._settings = OrganizationSettingRepository(session)

    async def set_setting(
        self, *, organization_id: UUID, key: str, value: dict[str, Any]
    ) -> OrganizationSetting:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            return await self._settings.upsert(
                organization_id=organization_id, key=key, value=value
            )

    async def get_setting(self, *, organization_id: UUID, key: str) -> OrganizationSetting | None:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            return await self._settings.get_by_key(organization_id=organization_id, key=key)

    async def list_settings(self, *, organization_id: UUID) -> list[OrganizationSetting]:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            return await self._settings.list_for_organization(organization_id)

    async def delete_setting(self, *, organization_id: UUID, key: str) -> bool:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            return await self._settings.delete(organization_id=organization_id, key=key)
