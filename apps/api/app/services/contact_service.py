"""Contact use cases, including company relationship validation."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import CRMNotFoundError, CRMRelationshipError, RecordInUseError
from app.db.models.contact import Contact, PreferredLanguage
from app.db.tenant import set_tenant_context
from app.db.transaction import atomic
from app.repositories.company_repository import CompanyRepository
from app.repositories.contact_repository import ContactRecord, ContactRepository


class ContactService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._contacts = ContactRepository(session)
        self._companies = CompanyRepository(session)

    async def _validate_company(self, company_id: UUID | None) -> None:
        if company_id is None:
            return
        company = await self._companies.get_by_id(company_id)
        if company is None:
            raise CRMRelationshipError("The selected company does not belong to this organization.")

    async def create(
        self,
        *,
        organization_id: UUID,
        full_name: str,
        email: str | None,
        phone: str | None,
        job_title: str | None,
        company_id: UUID | None,
        preferred_language: PreferredLanguage,
    ) -> Contact:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            await self._validate_company(company_id)
            return await self._contacts.create(
                organization_id=organization_id,
                full_name=full_name.strip(),
                email=email.strip() if email else None,
                phone=phone.strip() if phone else None,
                job_title=job_title.strip() if job_title else None,
                company_id=company_id,
                preferred_language=preferred_language,
            )

    async def list(
        self,
        *,
        organization_id: UUID,
        search: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[ContactRecord], int]:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            return await self._contacts.list(
                organization_id=organization_id,
                search=search,
                limit=limit,
                offset=offset,
            )

    async def get(self, *, organization_id: UUID, contact_id: UUID) -> ContactRecord:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            record = await self._contacts.get_record(contact_id)
            if record is None:
                raise CRMNotFoundError()
            return record

    async def update(
        self,
        *,
        organization_id: UUID,
        contact_id: UUID,
        full_name: str | None,
        email: str | None,
        phone: str | None,
        job_title: str | None,
        company_id: UUID | None,
        preferred_language: PreferredLanguage | None,
    ) -> Contact:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            contact = await self._contacts.get_by_id(contact_id)
            if contact is None:
                raise CRMNotFoundError()
            await self._validate_company(company_id)
            return await self._contacts.update(
                contact,
                full_name=full_name.strip() if full_name is not None else None,
                email=email.strip() if email else None,
                phone=phone.strip() if phone else None,
                job_title=job_title.strip() if job_title else None,
                company_id=company_id,
                preferred_language=preferred_language,
            )

    async def delete(self, *, organization_id: UUID, contact_id: UUID) -> None:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            contact = await self._contacts.get_by_id(contact_id)
            if contact is None:
                raise CRMNotFoundError()
            try:
                await self._contacts.delete(contact)
            except IntegrityError as exc:
                raise RecordInUseError(
                    "This contact is used by one or more leads and cannot be deleted."
                ) from exc
