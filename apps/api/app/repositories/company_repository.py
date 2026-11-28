"""Company persistence. Never commits; callers own the transaction."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.company import Company


class CompanyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        organization_id: UUID,
        name: str,
        website: str | None = None,
        industry: str | None = None,
    ) -> Company:
        company = Company(
            id=uuid4(),
            organization_id=organization_id,
            name=name,
            website=website,
            industry=industry,
        )
        self._session.add(company)
        await self._session.flush()
        return company

    async def get_by_id(self, company_id: UUID) -> Company | None:
        return await self._session.get(Company, company_id, populate_existing=True)

    async def list(
        self,
        *,
        organization_id: UUID,
        search: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Company], int]:
        filters = [Company.organization_id == organization_id]
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(or_(Company.name.ilike(pattern), Company.industry.ilike(pattern)))

        total = (
            await self._session.execute(select(func.count()).select_from(Company).where(*filters))
        ).scalar_one()
        result = await self._session.execute(
            select(Company)
            .where(*filters)
            .order_by(Company.name, Company.created_at)
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all()), int(total)

    async def update(
        self,
        company: Company,
        *,
        name: str | None = None,
        website: str | None = None,
        industry: str | None = None,
    ) -> Company:
        if name is not None:
            company.name = name
        if website is not None:
            company.website = website
        if industry is not None:
            company.industry = industry
        company.updated_at = datetime.now(UTC)
        await self._session.flush()
        return company

    async def delete(self, company: Company) -> None:
        await self._session.delete(company)
        await self._session.flush()
