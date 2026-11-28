"""Company endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.organization import OrganizationContext, require_permission
from app.api.v1.schemas.crm import (
    CompanyCreate,
    CompanyResponse,
    CompanyUpdate,
    Page,
)
from app.core.permissions import Permission
from app.db.models.company import Company
from app.db.session import get_db_session
from app.services.company_service import CompanyService

router = APIRouter(prefix="/companies", tags=["companies"])


def _response(company: Company) -> CompanyResponse:
    return CompanyResponse(
        id=company.id,
        name=company.name,
        website=company.website,
        industry=company.industry,
        created_at=company.created_at,
        updated_at=company.updated_at,
    )


@router.get("", response_model=Page[CompanyResponse], summary="List companies")
async def list_companies(
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    context: OrganizationContext = Depends(require_permission(Permission.SALES_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> Page[CompanyResponse]:
    companies, total = await CompanyService(session).list(
        organization_id=context.organization.id,
        search=q,
        limit=limit,
        offset=offset,
    )
    return Page(
        items=[_response(company) for company in companies],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "",
    response_model=CompanyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a company",
)
async def create_company(
    payload: CompanyCreate,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
) -> CompanyResponse:
    company = await CompanyService(session).create(
        organization_id=context.organization.id,
        name=payload.name,
        website=payload.website,
        industry=payload.industry,
    )
    return _response(company)


@router.get("/{company_id}", response_model=CompanyResponse, summary="Get a company")
async def get_company(
    company_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> CompanyResponse:
    company = await CompanyService(session).get(
        organization_id=context.organization.id, company_id=company_id
    )
    return _response(company)


@router.patch("/{company_id}", response_model=CompanyResponse, summary="Update a company")
async def update_company(
    company_id: UUID,
    payload: CompanyUpdate,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
) -> CompanyResponse:
    company = await CompanyService(session).update(
        organization_id=context.organization.id,
        company_id=company_id,
        name=payload.name,
        website=payload.website,
        industry=payload.industry,
    )
    return _response(company)


@router.delete(
    "/{company_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a company",
)
async def delete_company(
    company_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_DELETE)),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    await CompanyService(session).delete(
        organization_id=context.organization.id, company_id=company_id
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
