"""Organization profile and membership endpoints under ``/api/v1/organizations``."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.organization import OrganizationContext, require_permission
from app.api.deps.rate_limit import current_request_id
from app.api.v1.schemas.organizations import (
    AddMemberRequest,
    MemberResponse,
    OrganizationResponse,
    UpdateMemberRequest,
    UpdateOrganizationRequest,
)
from app.core.permissions import Permission
from app.db.session import get_db_session
from app.services.organization_management_service import OrganizationManagementService

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.get(
    "/current",
    response_model=OrganizationResponse,
    summary="Read the active organization",
)
async def get_current_organization(
    context: OrganizationContext = Depends(require_permission(Permission.ORGANIZATION_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationResponse:
    return await OrganizationManagementService(session).get_current(
        organization=context.organization,
        membership=context.membership,
    )


@router.patch(
    "/current",
    response_model=OrganizationResponse,
    summary="Update the active organization profile",
)
async def update_current_organization(
    payload: UpdateOrganizationRequest,
    context: OrganizationContext = Depends(require_permission(Permission.ORGANIZATION_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationResponse:
    return await OrganizationManagementService(session).update_current(
        organization=context.organization,
        membership=context.membership,
        name=payload.name,
        request_id=current_request_id(),
    )


@router.get(
    "/current/members",
    response_model=list[MemberResponse],
    summary="List organization members",
)
async def list_members(
    context: OrganizationContext = Depends(require_permission(Permission.MEMBERS_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> list[MemberResponse]:
    return await OrganizationManagementService(session).list_members(
        organization_id=context.organization.id
    )


@router.post(
    "/current/members",
    response_model=MemberResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add an existing registered user to the organization",
)
async def add_member(
    payload: AddMemberRequest,
    context: OrganizationContext = Depends(require_permission(Permission.MEMBERS_CREATE)),
    session: AsyncSession = Depends(get_db_session),
) -> MemberResponse:
    return await OrganizationManagementService(session).add_member(
        actor=context.membership,
        organization_id=context.organization.id,
        email=str(payload.email),
        role=payload.role,
        request_id=current_request_id(),
    )


@router.patch(
    "/current/members/{membership_id}",
    response_model=MemberResponse,
    summary="Change a member's role or status",
)
async def update_member(
    membership_id: UUID,
    payload: UpdateMemberRequest,
    context: OrganizationContext = Depends(require_permission(Permission.MEMBERS_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
) -> MemberResponse:
    return await OrganizationManagementService(session).update_member(
        actor=context.membership,
        organization_id=context.organization.id,
        membership_id=membership_id,
        role=payload.role,
        status=payload.status,
        request_id=current_request_id(),
    )


@router.delete(
    "/current/members/{membership_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a member from the organization",
)
async def remove_member(
    membership_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.MEMBERS_REMOVE)),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    await OrganizationManagementService(session).remove_member(
        actor=context.membership,
        organization_id=context.organization.id,
        membership_id=membership_id,
        request_id=current_request_id(),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/current/ownership/transfer",
    response_model=MemberResponse,
    summary="Transfer ownership to another active member",
)
async def transfer_ownership(
    membership_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.OWNERSHIP_TRANSFER)),
    session: AsyncSession = Depends(get_db_session),
) -> MemberResponse:
    return await OrganizationManagementService(session).transfer_ownership(
        actor=context.membership,
        organization_id=context.organization.id,
        membership_id=membership_id,
        request_id=current_request_id(),
    )
