"""Organization persistence.

Repositories execute statements and flush, but never commit: the caller owns
the transaction boundary (see the service layer).
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.organization import Organization, OrganizationStatus


class OrganizationRepository:
    """Tenant-scoped access to organizations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        name: str,
        slug: str,
        status: OrganizationStatus = OrganizationStatus.ACTIVE,
        organization_id: UUID | None = None,
    ) -> Organization:
        organization = Organization(
            id=organization_id or uuid4(),
            name=name,
            slug=slug,
            status=status,
        )
        self._session.add(organization)
        await self._session.flush()
        return organization

    async def get_by_id(self, organization_id: UUID) -> Organization | None:
        return await self._session.get(Organization, organization_id, populate_existing=True)

    async def get_by_slug(self, slug: str) -> Organization | None:
        result = await self._session.execute(
            select(Organization)
            .where(Organization.slug == slug)
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def update(
        self,
        organization: Organization,
        *,
        name: str | None = None,
        status: OrganizationStatus | None = None,
    ) -> Organization:
        """Update mutable fields. The slug is immutable by design."""
        if name is not None:
            organization.name = name
        if status is not None:
            organization.status = status
        # Explicit timestamp: a server-side onupdate value would leave the
        # attribute expired and unreadable after commit in async code.
        organization.updated_at = datetime.now(UTC)
        await self._session.flush()
        return organization

    async def list_organizations(self, *, limit: int = 50, offset: int = 0) -> list[Organization]:
        """List organizations visible under the current tenant context.

        Row-level security restricts this to the caller's organization; the
        method deliberately does not filter in application code.
        """
        result = await self._session.execute(
            select(Organization)
            .order_by(Organization.created_at)
            .limit(limit)
            .offset(offset)
            .execution_options(populate_existing=True)
        )
        return list(result.scalars().all())
