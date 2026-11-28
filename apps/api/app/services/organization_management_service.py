"""Organization profile and membership management use cases.

Authorization is enforced by route dependencies. This service adds the
relationship rules that cannot be expressed as a single permission: an admin
may not modify an owner, nobody may remove the last active owner, and only an
owner may grant ownership.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.schemas.organizations import MemberResponse, OrganizationResponse
from app.core.audit import AuditEventType
from app.core.errors import (
    InvalidMembershipStateError,
    LastOwnerError,
    MemberAlreadyExistsError,
    MemberNotFoundError,
    PermissionDeniedError,
    UserNotFoundError,
)
from app.core.permissions import OrganizationRole
from app.core.rbac import assignable_roles, can_manage_member
from app.core.security.emails import normalize_email
from app.db.models.organization import Organization
from app.db.models.organization_membership import MembershipStatus, OrganizationMembership
from app.db.tenant import set_tenant_context
from app.db.transaction import atomic
from app.repositories.audit_repository import AuditRepository
from app.repositories.membership_repository import MembershipRepository
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.user_repository import UserRepository


class OrganizationManagementService:
    """Profile and membership operations inside the active tenant."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._organizations = OrganizationRepository(session)
        self._memberships = MembershipRepository(session)
        self._users = UserRepository(session)
        self._audit = AuditRepository(session)

    async def get_current(
        self, *, organization: Organization, membership: OrganizationMembership
    ) -> OrganizationResponse:
        return self._to_response(organization, membership.role)

    async def update_current(
        self,
        *,
        organization: Organization,
        membership: OrganizationMembership,
        name: str | None,
        request_id: str | None,
    ) -> OrganizationResponse:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization.id)
            if name is not None and name.strip() != organization.name:
                organization = await self._organizations.update(organization, name=name.strip())
                await self._audit.add(
                    event_type=AuditEventType.ORGANIZATION_UPDATED,
                    actor_user_id=membership.user_id,
                    organization_id=organization.id,
                    target_type="organization",
                    target_id=str(organization.id),
                    request_id=request_id,
                )
        return self._to_response(organization, membership.role)

    async def list_members(self, *, organization_id: UUID) -> list[MemberResponse]:
        await set_tenant_context(self._session, organization_id)
        records = await self._memberships.list_for_organization(organization_id)
        return [self._member_response(record) for record in records]

    async def add_member(
        self,
        *,
        actor: OrganizationMembership,
        organization_id: UUID,
        email: str,
        role: OrganizationRole,
        request_id: str | None,
    ) -> MemberResponse:
        if role not in assignable_roles(actor.role):
            raise PermissionDeniedError("You cannot assign that role.")

        normalized_email = normalize_email(email)
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            user = await self._users.get_by_normalized_email(normalized_email)
            if user is None:
                raise UserNotFoundError()

            existing = await self._memberships.get(user_id=user.id, organization_id=organization_id)
            if existing is not None:
                raise MemberAlreadyExistsError()

            membership = await self._memberships.create(
                user_id=user.id,
                organization_id=organization_id,
                role=role,
            )
            await self._audit.add(
                event_type=AuditEventType.MEMBER_ADDED,
                actor_user_id=actor.user_id,
                organization_id=organization_id,
                target_type="membership",
                target_id=str(membership.id),
                request_id=request_id,
                metadata={"role": role.value, "user_id": str(user.id)},
            )

        return MemberResponse(
            membership_id=membership.id,
            user_id=user.id,
            full_name=user.full_name,
            email=user.email,
            role=membership.role,
            status=membership.status,
            created_at=membership.created_at,
            updated_at=membership.updated_at,
        )

    async def update_member(
        self,
        *,
        actor: OrganizationMembership,
        organization_id: UUID,
        membership_id: UUID,
        role: OrganizationRole | None,
        status: MembershipStatus | None,
        request_id: str | None,
    ) -> MemberResponse:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            target = await self._memberships.get_by_id(membership_id)
            if target is None or target.organization_id != organization_id:
                raise MemberNotFoundError()
            if not can_manage_member(actor.role, target.role):
                raise PermissionDeniedError("You cannot modify this member.")

            if role is not None and role != target.role:
                if role not in assignable_roles(actor.role):
                    raise PermissionDeniedError("You cannot assign that role.")
                await self._guard_last_owner(
                    organization_id=organization_id,
                    target=target,
                    removing_owner=target.role is OrganizationRole.OWNER
                    and role is not OrganizationRole.OWNER,
                )

            if status is not None and status != target.status:
                if status is MembershipStatus.SUSPENDED:
                    await self._guard_last_owner(
                        organization_id=organization_id,
                        target=target,
                        removing_owner=target.role is OrganizationRole.OWNER,
                    )
                elif target.status is MembershipStatus.SUSPENDED:
                    pass

            previous_role = target.role
            previous_status = target.status
            target = await self._memberships.update(target, role=role, status=status)
            user = await self._users.get_by_id(target.user_id)
            if user is None:
                raise MemberNotFoundError()

            if role is not None and role != previous_role:
                event_type = AuditEventType.MEMBER_ROLE_CHANGED
                metadata = {"from": previous_role.value, "to": role.value}
            elif status is MembershipStatus.SUSPENDED and previous_status is not status:
                event_type = AuditEventType.MEMBER_SUSPENDED
                metadata = {"status": status.value}
            elif status is MembershipStatus.ACTIVE and previous_status is not status:
                event_type = AuditEventType.MEMBER_REACTIVATED
                metadata = {"status": status.value}
            else:
                event_type = None
                metadata = {}

            if event_type is not None:
                await self._audit.add(
                    event_type=event_type,
                    actor_user_id=actor.user_id,
                    organization_id=organization_id,
                    target_type="membership",
                    target_id=str(target.id),
                    request_id=request_id,
                    metadata=metadata,
                )

        return MemberResponse(
            membership_id=target.id,
            user_id=user.id,
            full_name=user.full_name,
            email=user.email,
            role=target.role,
            status=target.status,
            created_at=target.created_at,
            updated_at=target.updated_at,
        )

    async def remove_member(
        self,
        *,
        actor: OrganizationMembership,
        organization_id: UUID,
        membership_id: UUID,
        request_id: str | None,
    ) -> None:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            target = await self._memberships.get_by_id(membership_id)
            if target is None or target.organization_id != organization_id:
                raise MemberNotFoundError()
            if not can_manage_member(actor.role, target.role):
                raise PermissionDeniedError("You cannot remove this member.")

            await self._guard_last_owner(
                organization_id=organization_id,
                target=target,
                removing_owner=target.role is OrganizationRole.OWNER,
            )
            await self._memberships.delete(target)
            await self._audit.add(
                event_type=AuditEventType.MEMBER_REMOVED,
                actor_user_id=actor.user_id,
                organization_id=organization_id,
                target_type="membership",
                target_id=str(target.id),
                request_id=request_id,
                metadata={"user_id": str(target.user_id), "role": target.role.value},
            )

    async def transfer_ownership(
        self,
        *,
        actor: OrganizationMembership,
        organization_id: UUID,
        membership_id: UUID,
        request_id: str | None,
    ) -> MemberResponse:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            target = await self._memberships.get_by_id(membership_id)
            if target is None or target.organization_id != organization_id:
                raise MemberNotFoundError()
            if target.status is not MembershipStatus.ACTIVE:
                raise InvalidMembershipStateError(
                    "Ownership can only be transferred to an active member."
                )
            if target.user_id == actor.user_id:
                raise InvalidMembershipStateError("You already own this organization.")
            if target.role is OrganizationRole.OWNER:
                raise InvalidMembershipStateError("That member already owns this organization.")

            target = await self._memberships.update(target, role=OrganizationRole.OWNER)
            await self._memberships.update(actor, role=OrganizationRole.ADMIN)
            user = await self._users.get_by_id(target.user_id)
            if user is None:
                raise MemberNotFoundError()

            await self._audit.add(
                event_type=AuditEventType.OWNERSHIP_TRANSFERRED,
                actor_user_id=actor.user_id,
                organization_id=organization_id,
                target_type="membership",
                target_id=str(target.id),
                request_id=request_id,
                metadata={"new_owner_user_id": str(target.user_id)},
            )

        return MemberResponse(
            membership_id=target.id,
            user_id=user.id,
            full_name=user.full_name,
            email=user.email,
            role=target.role,
            status=target.status,
            created_at=target.created_at,
            updated_at=target.updated_at,
        )

    async def _guard_last_owner(
        self,
        *,
        organization_id: UUID,
        target: OrganizationMembership,
        removing_owner: bool,
    ) -> None:
        if not removing_owner or target.status is not MembershipStatus.ACTIVE:
            return
        remaining = await self._memberships.count_active_owners(
            organization_id, exclude_user_id=target.user_id
        )
        if remaining == 0:
            raise LastOwnerError()

    @staticmethod
    def _to_response(organization: Organization, role: OrganizationRole) -> OrganizationResponse:
        return OrganizationResponse(
            id=organization.id,
            name=organization.name,
            slug=organization.slug,
            status=organization.status,
            created_at=organization.created_at,
            updated_at=organization.updated_at,
            membership_role=role,
        )

    @staticmethod
    def _member_response(record) -> MemberResponse:
        membership = record.membership
        user = record.user
        return MemberResponse(
            membership_id=membership.id,
            user_id=user.id,
            full_name=user.full_name,
            email=user.email,
            role=membership.role,
            status=membership.status,
            created_at=membership.created_at,
            updated_at=membership.updated_at,
        )
