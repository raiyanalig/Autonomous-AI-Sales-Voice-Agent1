"""Organization context and permission dependencies."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.auth import AuthContext, get_auth_context
from app.core.permissions import Permission
from app.core.rbac import has_permission
from app.db.models.organization import Organization, OrganizationStatus
from app.db.models.organization_membership import OrganizationMembership
from app.db.session import get_db_session
from app.db.tenant import set_tenant_context
from app.db.transaction import ensure_transaction
from app.services.membership_service import MembershipService


@dataclass(frozen=True)
class OrganizationContext:
    """The verified tenant, the caller's membership, and the identity."""

    organization: Organization
    membership: OrganizationMembership
    auth: AuthContext


async def get_organization_context(
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationContext:
    """Establish the tenant only from a verified membership.

    A client-supplied organization ID (or a JWT claim) is never trusted by
    itself: the membership is re-read from PostgreSQL on every request, and the
    tenant context is set transaction-locally before any tenant query.
    """
    organization_id = auth.claims.organization_id
    if organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Select an organization to continue.",
        )

    await ensure_transaction(session)
    membership_service = MembershipService(session)
    membership = await membership_service.require_active_membership(
        user_id=auth.user.id, organization_id=organization_id
    )

    await set_tenant_context(session, organization_id)
    organization = await membership_service.get_organization_or_raise(organization_id)
    if organization.status is not OrganizationStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This organization is not active.",
        )

    return OrganizationContext(
        organization=organization,
        membership=membership,
        auth=auth,
    )


def require_permission(permission: Permission):
    """Return a dependency that requires one permission in the active tenant."""

    async def dependency(
        context: OrganizationContext = Depends(get_organization_context),
    ) -> OrganizationContext:
        if not has_permission(context.membership.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return context

    return dependency
