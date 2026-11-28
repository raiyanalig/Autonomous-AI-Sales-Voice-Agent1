"""Contact persistence with an optional company name for responses."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.company import Company
from app.db.models.contact import Contact, PreferredLanguage


@dataclass(frozen=True)
class ContactRecord:
    contact: Contact
    company_name: str | None


class ContactRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        organization_id: UUID,
        full_name: str,
        email: str | None = None,
        phone: str | None = None,
        job_title: str | None = None,
        company_id: UUID | None = None,
        preferred_language: PreferredLanguage = PreferredLanguage.ENGLISH,
    ) -> Contact:
        contact = Contact(
            id=uuid4(),
            organization_id=organization_id,
            full_name=full_name,
            email=email,
            phone=phone,
            job_title=job_title,
            company_id=company_id,
            preferred_language=preferred_language,
        )
        self._session.add(contact)
        await self._session.flush()
        return contact

    async def get_by_id(self, contact_id: UUID) -> Contact | None:
        return await self._session.get(Contact, contact_id, populate_existing=True)

    async def get_record(self, contact_id: UUID) -> ContactRecord | None:
        result = await self._session.execute(
            select(Contact, Company.name)
            .outerjoin(Company, Company.id == Contact.company_id)
            .where(Contact.id == contact_id)
        )
        row = result.one_or_none()
        return ContactRecord(contact=row[0], company_name=row[1]) if row else None

    async def list(
        self,
        *,
        organization_id: UUID,
        search: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[ContactRecord], int]:
        filters = [Contact.organization_id == organization_id]
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    Contact.full_name.ilike(pattern),
                    Contact.email.ilike(pattern),
                    Contact.job_title.ilike(pattern),
                    Company.name.ilike(pattern),
                )
            )

        total = (
            await self._session.execute(
                select(func.count())
                .select_from(Contact)
                .outerjoin(Company, Company.id == Contact.company_id)
                .where(*filters)
            )
        ).scalar_one()

        result = await self._session.execute(
            select(Contact, Company.name)
            .outerjoin(Company, Company.id == Contact.company_id)
            .where(*filters)
            .order_by(Contact.full_name)
            .limit(limit)
            .offset(offset)
        )
        return [ContactRecord(contact=row[0], company_name=row[1]) for row in result], int(total)

    async def update(
        self,
        contact: Contact,
        *,
        full_name: str | None = None,
        email: str | None = None,
        phone: str | None = None,
        job_title: str | None = None,
        company_id: UUID | None = None,
        preferred_language: PreferredLanguage | None = None,
    ) -> Contact:
        if full_name is not None:
            contact.full_name = full_name
        if email is not None:
            contact.email = email
        if phone is not None:
            contact.phone = phone
        if job_title is not None:
            contact.job_title = job_title
        if company_id is not None:
            contact.company_id = company_id
        if preferred_language is not None:
            contact.preferred_language = preferred_language
        contact.updated_at = datetime.now(UTC)
        await self._session.flush()
        return contact

    async def delete(self, contact: Contact) -> None:
        await self._session.delete(contact)
        await self._session.flush()
