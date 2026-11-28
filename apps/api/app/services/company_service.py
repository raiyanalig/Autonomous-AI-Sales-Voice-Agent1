"""Company use cases, scoped to the active organization."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import CRMNotFoundError
from app.db.models.company import Company
from app.db.tenant import set_tenant_context
from app.db.transaction import atomic
from app.repositories.company_repository import CompanyRepository


class CompanyService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._companies = CompanyRepository(session)

    async def create(
        self,
        *,
        organization_id: UUID,
        name: str,
        website: str | None,
        industry: str | None,
    ) -> Company:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            return await self._companies.create(
                organization_id=organization_id,
                name=name.strip(),
                website=website.strip() if website else None,
                industry=industry.strip() if industry else None,
            )

    async def list(
        self,
        *,
        organization_id: UUID,
        search: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Company], int]:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            return await self._companies.list(
                organization_id=organization_id,
                search=search,
                limit=limit,
                offset=offset,
            )

    async def get(self, *, organization_id: UUID, company_id: UUID) -> Company:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            company = await self._companies.get_by_id(company_id)
            if company is None:
                raise CRMNotFoundError()
            return company

    async def update(
        self,
        *,
        organization_id: UUID,
        company_id: UUID,
        name: str | None,
        website: str | None,
        industry: str | None,
    ) -> Company:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            company = await self._companies.get_by_id(company_id)
            if company is None:
                raise CRMNotFoundError()
            return await self._companies.update(
                company,
                name=name.strip() if name is not None else None,
                website=website.strip() if website else None,
                industry=industry.strip() if industry else None,
            )

    async def delete(self, *, organization_id: UUID, company_id: UUID) -> None:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            company = await self._companies.get_by_id(company_id)
            if company is None:
                raise CRMNotFoundError()
            await self._companies.delete(company)
