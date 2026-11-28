"""Lead use cases: CRUD, assignment, stages, archiving and visibility rules.

Representatives may only see and change leads assigned to them. Managers and
above see the whole organization. Tenant isolation itself is enforced by
PostgreSQL RLS; these rules add business-level least privilege on top.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import (
    CRMNotFoundError,
    CRMRelationshipError,
    LeadArchivedError,
    LeadAssignmentError,
    PermissionDeniedError,
)
from app.core.permissions import OrganizationRole
from app.db.models.lead import Lead, LeadPriority, LeadSource, LeadStage
from app.db.models.organization_membership import MembershipStatus, OrganizationMembership
from app.db.tenant import set_tenant_context
from app.db.transaction import atomic
from app.repositories.company_repository import CompanyRepository
from app.repositories.contact_repository import ContactRepository
from app.repositories.lead_repository import LeadRecord, LeadRepository
from app.repositories.membership_repository import MembershipRepository


class LeadService:
    def __init__(self, session: AsyncSession, actor: OrganizationMembership) -> None:
        self._session = session
        self._actor = actor
        self._leads = LeadRepository(session)
        self._contacts = ContactRepository(session)
        self._companies = CompanyRepository(session)
        self._memberships = MembershipRepository(session)

    @property
    def _representative_scope(self) -> UUID | None:
        if self._actor.role is OrganizationRole.REPRESENTATIVE:
            return self._actor.id
        return None

    def _ensure_can_change(self, lead: Lead) -> None:
        if lead.archived_at is not None:
            raise LeadArchivedError()
        if (
            self._actor.role is OrganizationRole.REPRESENTATIVE
            and lead.assigned_membership_id != self._actor.id
        ):
            raise PermissionDeniedError("You can only change leads assigned to you.")

    async def _validate_contact(self, contact_id: UUID) -> None:
        if await self._contacts.get_by_id(contact_id) is None:
            raise CRMRelationshipError("The selected contact does not belong to this organization.")

    async def _validate_company(self, company_id: UUID | None) -> None:
        if company_id is None:
            return
        if await self._companies.get_by_id(company_id) is None:
            raise CRMRelationshipError("The selected company does not belong to this organization.")

    async def _validate_assignee(self, membership_id: UUID | None) -> None:
        if membership_id is None:
            return
        membership = await self._memberships.get_by_id(membership_id)
        if (
            membership is None
            or membership.organization_id != self._actor.organization_id
            or membership.status is not MembershipStatus.ACTIVE
        ):
            raise LeadAssignmentError()

    async def list(
        self,
        *,
        organization_id: UUID,
        search: str | None,
        stage: LeadStage | None,
        include_archived: bool,
        limit: int,
        offset: int,
    ) -> tuple[list[LeadRecord], int]:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            return await self._leads.list(
                organization_id=organization_id,
                assigned_membership_id=self._representative_scope,
                stage=stage,
                search=search,
                include_archived=include_archived,
                limit=limit,
                offset=offset,
            )

    async def get(self, *, organization_id: UUID, lead_id: UUID) -> LeadRecord:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            record = await self._leads.get_record(lead_id)
            if record is None:
                raise CRMNotFoundError()
            if (
                self._actor.role is OrganizationRole.REPRESENTATIVE
                and record.lead.assigned_membership_id != self._actor.id
            ):
                raise PermissionDeniedError("You can only view leads assigned to you.")
            return record

    async def create(
        self,
        *,
        organization_id: UUID,
        contact_id: UUID,
        company_id: UUID | None,
        title: str,
        source: LeadSource,
        priority: LeadPriority,
        stage: LeadStage,
        assigned_membership_id: UUID | None,
        estimated_value: Decimal | None,
    ) -> Lead:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            await self._validate_contact(contact_id)
            await self._validate_company(company_id)

            if self._actor.role is OrganizationRole.REPRESENTATIVE:
                assigned_membership_id = self._actor.id
            else:
                await self._validate_assignee(assigned_membership_id)

            return await self._leads.create(
                organization_id=organization_id,
                contact_id=contact_id,
                company_id=company_id,
                title=title.strip(),
                source=source,
                priority=priority,
                stage=stage,
                assigned_membership_id=assigned_membership_id,
                estimated_value=estimated_value,
            )

    async def update(
        self,
        *,
        organization_id: UUID,
        lead_id: UUID,
        title: str | None,
        contact_id: UUID | None,
        company_id: UUID | None,
        source: LeadSource | None,
        priority: LeadPriority | None,
        estimated_value: Decimal | None,
    ) -> Lead:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            lead = await self._get_for_change(lead_id)
            if contact_id is not None:
                await self._validate_contact(contact_id)
            if company_id is not None:
                await self._validate_company(company_id)
            return await self._leads.update(
                lead,
                title=title.strip() if title is not None else None,
                contact_id=contact_id,
                company_id=company_id,
                source=source,
                priority=priority,
                estimated_value=estimated_value,
            )

    async def set_stage(self, *, organization_id: UUID, lead_id: UUID, stage: LeadStage) -> Lead:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            lead = await self._get_for_change(lead_id)
            return await self._leads.update(lead, stage=stage)

    async def assign(
        self, *, organization_id: UUID, lead_id: UUID, membership_id: UUID | None
    ) -> Lead:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            lead = await self._get_for_change(lead_id)
            await self._validate_assignee(membership_id)
            return await self._leads.set_assignee(lead, membership_id)

    async def archive(self, *, organization_id: UUID, lead_id: UUID) -> Lead:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            lead = await self._get_for_change(lead_id)
            return await self._leads.archive(lead, when=datetime.now(UTC))

    async def delete(self, *, organization_id: UUID, lead_id: UUID) -> None:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            lead = await self._leads.get_by_id(lead_id)
            if lead is None:
                raise CRMNotFoundError()
            await self._leads.delete(lead)

    async def _get_for_change(self, lead_id: UUID) -> Lead:
        lead = await self._leads.get_by_id(lead_id)
        if lead is None:
            raise CRMNotFoundError()
        self._ensure_can_change(lead)
        return lead
