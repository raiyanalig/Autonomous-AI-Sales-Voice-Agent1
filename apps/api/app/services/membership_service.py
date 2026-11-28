"""Membership queries and organization summaries.

The organization directory is intentionally narrow: a user may list only their
own memberships (via the RLS self-read policy), and organization details are
fetched one tenant at a time under transaction-local tenant context. There is no
global "read all organizations" path.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.schemas.auth import MembershipSummary
from app.core.errors import MembershipRequiredError, OrganizationNotFoundError
from app.db.models.organization import OrganizationStatus
from app.db.models.organization_membership import MembershipStatus, OrganizationMembership
from app.db.tenant import set_tenant_context, set_user_context
from app.repositories.membership_repository import MembershipRepository
from app.repositories.organization_repository import OrganizationRepository


class MembershipService:
    """Read memberships and build organization summaries."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._memberships = MembershipRepository(session)
        self._organizations = OrganizationRepository(session)

    async def list_summaries(self, user_id: UUID) -> list[MembershipSummary]:
        """Return every organization the user belongs to, with role and status.

        Must run inside a transaction. Sets the user context for the self-read
        policy, then switches tenant context per organization to read its
        non-sensitive directory fields.
        """
        await set_user_context(self._session, user_id)
        memberships = await self._memberships.list_for_user(user_id)

        summaries: list[MembershipSummary] = []
        for membership in memberships:
            await set_tenant_context(self._session, membership.organization_id)
            organization = await self._organizations.get_by_id(membership.organization_id)
            if organization is None:
                continue
            summaries.append(
                MembershipSummary(
                    organization_id=organization.id,
                    organization_name=organization.name,
                    organization_slug=organization.slug,
                    organization_status=organization.status,
                    role=membership.role,
                    status=membership.status,
                )
            )
        return summaries

    async def require_active_membership(
        self, *, user_id: UUID, organization_id: UUID
    ) -> OrganizationMembership:
        """Return the active membership or raise a client-safe error."""
        await set_user_context(self._session, user_id)
        membership = await self._memberships.get_active(
            user_id=user_id, organization_id=organization_id
        )
        if membership is None:
            raise MembershipRequiredError()
        return membership

    async def get_organization_or_raise(self, organization_id: UUID):
        """Read an organization under the current tenant context."""
        organization = await self._organizations.get_by_id(organization_id)
        if organization is None:
            raise OrganizationNotFoundError()
        return organization

    @staticmethod
    def active_organization(
        summaries: list[MembershipSummary],
    ) -> MembershipSummary | None:
        """Select the only active membership, or None when the user must choose."""
        active = [item for item in summaries if item.status is MembershipStatus.ACTIVE]
        if len(active) == 1:
            return active[0]
        return None

    @staticmethod
    def find_active(
        summaries: list[MembershipSummary], organization_id: UUID | None
    ) -> MembershipSummary | None:
        if organization_id is None:
            return None
        for item in summaries:
            if (
                item.organization_id == organization_id
                and item.status is MembershipStatus.ACTIVE
                and item.organization_status is OrganizationStatus.ACTIVE
            ):
                return item
        return None
