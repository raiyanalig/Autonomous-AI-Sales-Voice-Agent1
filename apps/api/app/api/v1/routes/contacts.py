"""Contact endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.organization import OrganizationContext, require_permission
from app.api.v1.schemas.crm import (
    ContactCreate,
    ContactResponse,
    ContactUpdate,
    Page,
)
from app.core.permissions import Permission
from app.db.session import get_db_session
from app.repositories.contact_repository import ContactRecord
from app.services.contact_service import ContactService

router = APIRouter(prefix="/contacts", tags=["contacts"])


def _response(record: ContactRecord) -> ContactResponse:
    contact = record.contact
    return ContactResponse(
        id=contact.id,
        full_name=contact.full_name,
        email=contact.email,
        phone=contact.phone,
        job_title=contact.job_title,
        company_id=contact.company_id,
        company_name=record.company_name,
        preferred_language=contact.preferred_language,
        created_at=contact.created_at,
        updated_at=contact.updated_at,
    )


async def _record_response(
    service: ContactService, *, organization_id: UUID, contact_id: UUID
) -> ContactResponse:
    record = await service.get(organization_id=organization_id, contact_id=contact_id)
    return _response(record)


@router.get("", response_model=Page[ContactResponse], summary="List contacts")
async def list_contacts(
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    context: OrganizationContext = Depends(require_permission(Permission.SALES_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> Page[ContactResponse]:
    records, total = await ContactService(session).list(
        organization_id=context.organization.id,
        search=q,
        limit=limit,
        offset=offset,
    )
    return Page(
        items=[_response(record) for record in records],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "",
    response_model=ContactResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a contact",
)
async def create_contact(
    payload: ContactCreate,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
) -> ContactResponse:
    contact = await ContactService(session).create(
        organization_id=context.organization.id,
        full_name=payload.full_name,
        email=str(payload.email) if payload.email else None,
        phone=payload.phone,
        job_title=payload.job_title,
        company_id=payload.company_id,
        preferred_language=payload.preferred_language,
    )
    return await _record_response(
        ContactService(session),
        organization_id=context.organization.id,
        contact_id=contact.id,
    )


@router.get("/{contact_id}", response_model=ContactResponse, summary="Get a contact")
async def get_contact(
    contact_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> ContactResponse:
    record = await ContactService(session).get(
        organization_id=context.organization.id, contact_id=contact_id
    )
    return _response(record)


@router.patch("/{contact_id}", response_model=ContactResponse, summary="Update a contact")
async def update_contact(
    contact_id: UUID,
    payload: ContactUpdate,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
) -> ContactResponse:
    contact = await ContactService(session).update(
        organization_id=context.organization.id,
        contact_id=contact_id,
        full_name=payload.full_name,
        email=str(payload.email) if payload.email else None,
        phone=payload.phone,
        job_title=payload.job_title,
        company_id=payload.company_id,
        preferred_language=payload.preferred_language,
    )
    return await _record_response(
        ContactService(session),
        organization_id=context.organization.id,
        contact_id=contact.id,
    )


@router.delete(
    "/{contact_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a contact",
)
async def delete_contact(
    contact_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_DELETE)),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    await ContactService(session).delete(
        organization_id=context.organization.id, contact_id=contact_id
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
