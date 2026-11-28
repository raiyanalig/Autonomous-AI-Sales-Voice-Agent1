"""Membership persistence.

Reads and writes are governed by row-level security. The tenant policy scopes
rows to ``app.current_tenant_id``; a permissive self-read policy additionally
lets a user see only their own membership rows across organizations.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import OrganizationRole
from app.db.models.organization_membership import MembershipStatus, OrganizationMembership
from app.db.models.user import User


@dataclass(frozen=True)
class MemberRecord:
    """A membership joined with the global user identity."""

    membership: OrganizationMembership
    user: User


class MembershipRepository:
    """Membership statements. Never commits."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        user_id: UUID,
        organization_id: UUID,
        role: OrganizationRole,
        status: MembershipStatus = MembershipStatus.ACTIVE,
        membership_id: UUID | None = None,
    ) -> OrganizationMembership:
        membership = OrganizationMembership(
            id=membership_id or uuid4(),
            user_id=user_id,
            organization_id=organization_id,
            role=role,
            status=status,
        )
        self._session.add(membership)
        await self._session.flush()
        return membership

    async def get_by_id(self, membership_id: UUID) -> OrganizationMembership | None:
        return await self._session.get(
            OrganizationMembership, membership_id, populate_existing=True
        )

    async def get(
        self,
        *,
        user_id: UUID,
        organization_id: UUID,
        for_update: bool = False,
    ) -> OrganizationMembership | None:
        statement = select(OrganizationMembership).where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.organization_id == organization_id,
        )
        if for_update:
            statement = statement.with_for_update()
        result = await self._session.execute(statement.execution_options(populate_existing=True))
        return result.scalar_one_or_none()

    async def get_active(
        self, *, user_id: UUID, organization_id: UUID
    ) -> OrganizationMembership | None:
        membership = await self.get(user_id=user_id, organization_id=organization_id)
        if membership is None or membership.status is not MembershipStatus.ACTIVE:
            return None
        return membership

    async def list_for_user(self, user_id: UUID) -> list[OrganizationMembership]:
        result = await self._session.execute(
            select(OrganizationMembership)
            .where(OrganizationMembership.user_id == user_id)
            .order_by(OrganizationMembership.created_at)
            .execution_options(populate_existing=True)
        )
        return list(result.scalars().all())

    async def list_for_organization(
        self, organization_id: UUID, *, include_suspended: bool = True
    ) -> list[MemberRecord]:
        statement = (
            select(OrganizationMembership, User)
            .join(User, User.id == OrganizationMembership.user_id)
            .where(OrganizationMembership.organization_id == organization_id)
            .order_by(OrganizationMembership.created_at)
            .execution_options(populate_existing=True)
        )
        if not include_suspended:
            statement = statement.where(OrganizationMembership.status == MembershipStatus.ACTIVE)
        result = await self._session.execute(statement)
        return [MemberRecord(membership=membership, user=user) for membership, user in result.all()]

    async def count_active_owners(
        self, organization_id: UUID, *, exclude_user_id: UUID | None = None
    ) -> int:
        statement = select(func.count(OrganizationMembership.id)).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.role == OrganizationRole.OWNER,
            OrganizationMembership.status == MembershipStatus.ACTIVE,
        )
        if exclude_user_id is not None:
            statement = statement.where(OrganizationMembership.user_id != exclude_user_id)
        result = await self._session.execute(statement)
        return int(result.scalar_one())

    async def update(
        self,
        membership: OrganizationMembership,
        *,
        role: OrganizationRole | None = None,
        status: MembershipStatus | None = None,
    ) -> OrganizationMembership:
        if role is not None:
            membership.role = role
        if status is not None:
            membership.status = status
        # Set explicitly: a server-side `onupdate` value would leave the
        # attribute expired, and reading it after commit would trigger a lazy
        # load outside the async greenlet context.
        membership.updated_at = datetime.now(UTC)
        await self._session.flush()
        return membership

    async def delete(self, membership: OrganizationMembership) -> None:
        await self._session.execute(
            delete(OrganizationMembership).where(OrganizationMembership.id == membership.id)
        )
        await self._session.flush()
