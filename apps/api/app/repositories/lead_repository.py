"""Lead persistence with joined display fields and simple filters."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.company import Company
from app.db.models.contact import Contact
from app.db.models.lead import Lead, LeadPriority, LeadSource, LeadStage
from app.db.models.organization_membership import OrganizationMembership
from app.db.models.user import User


@dataclass(frozen=True)
class LeadRecord:
    lead: Lead
    contact_name: str
    company_name: str | None
    assignee_name: str | None


class LeadRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _base_select():
        return (
            select(
                Lead,
                Contact.full_name,
                Company.name,
                User.full_name,
            )
            .join(Contact, Contact.id == Lead.contact_id)
            .outerjoin(Company, Company.id == Lead.company_id)
            .outerjoin(
                OrganizationMembership,
                OrganizationMembership.id == Lead.assigned_membership_id,
            )
            .outerjoin(User, User.id == OrganizationMembership.user_id)
        )

    @staticmethod
    def _filters(
        *,
        organization_id: UUID,
        assigned_membership_id: UUID | None,
        stage: LeadStage | None,
        search: str | None,
        include_archived: bool,
    ) -> list:
        filters = [Lead.organization_id == organization_id]
        if not include_archived:
            filters.append(Lead.archived_at.is_(None))
        if assigned_membership_id is not None:
            filters.append(Lead.assigned_membership_id == assigned_membership_id)
        if stage is not None:
            filters.append(Lead.stage == stage)
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    Lead.title.ilike(pattern),
                    Contact.full_name.ilike(pattern),
                    Company.name.ilike(pattern),
                )
            )
        return filters

    async def create(
        self,
        *,
        organization_id: UUID,
        contact_id: UUID,
        title: str,
        company_id: UUID | None = None,
        source: LeadSource = LeadSource.OTHER,
        priority: LeadPriority = LeadPriority.MEDIUM,
        stage: LeadStage = LeadStage.NEW,
        assigned_membership_id: UUID | None = None,
        estimated_value: Decimal | None = None,
    ) -> Lead:
        lead = Lead(
            id=uuid4(),
            organization_id=organization_id,
            contact_id=contact_id,
            company_id=company_id,
            title=title,
            source=source,
            priority=priority,
            stage=stage,
            assigned_membership_id=assigned_membership_id,
            estimated_value=estimated_value,
        )
        self._session.add(lead)
        await self._session.flush()
        return lead

    async def get_by_id(self, lead_id: UUID) -> Lead | None:
        return await self._session.get(Lead, lead_id, populate_existing=True)

    async def get_record(self, lead_id: UUID) -> LeadRecord | None:
        result = await self._session.execute(self._base_select().where(Lead.id == lead_id))
        row = result.one_or_none()
        return (
            LeadRecord(
                lead=row[0],
                contact_name=row[1],
                company_name=row[2],
                assignee_name=row[3],
            )
            if row
            else None
        )

    async def list(
        self,
        *,
        organization_id: UUID,
        assigned_membership_id: UUID | None,
        stage: LeadStage | None,
        search: str | None,
        include_archived: bool,
        limit: int,
        offset: int,
    ) -> tuple[list[LeadRecord], int]:
        filters = self._filters(
            organization_id=organization_id,
            assigned_membership_id=assigned_membership_id,
            stage=stage,
            search=search,
            include_archived=include_archived,
        )

        total = (
            await self._session.execute(
                select(func.count())
                .select_from(Lead)
                .join(Contact, Contact.id == Lead.contact_id)
                .outerjoin(Company, Company.id == Lead.company_id)
                .where(*filters)
            )
        ).scalar_one()

        result = await self._session.execute(
            self._base_select()
            .where(*filters)
            .order_by(Lead.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        records = [
            LeadRecord(
                lead=row[0],
                contact_name=row[1],
                company_name=row[2],
                assignee_name=row[3],
            )
            for row in result
        ]
        return records, int(total)

    async def update(
        self,
        lead: Lead,
        *,
        title: str | None = None,
        contact_id: UUID | None = None,
        company_id: UUID | None = None,
        source: LeadSource | None = None,
        priority: LeadPriority | None = None,
        stage: LeadStage | None = None,
        assigned_membership_id: UUID | None = None,
        estimated_value: Decimal | None = None,
    ) -> Lead:
        if title is not None:
            lead.title = title
        if contact_id is not None:
            lead.contact_id = contact_id
        if company_id is not None:
            lead.company_id = company_id
        if source is not None:
            lead.source = source
        if priority is not None:
            lead.priority = priority
        if stage is not None:
            lead.stage = stage
        if assigned_membership_id is not None:
            lead.assigned_membership_id = assigned_membership_id
        if estimated_value is not None:
            lead.estimated_value = estimated_value
        lead.updated_at = datetime.now(UTC)
        await self._session.flush()
        return lead

    async def set_assignee(self, lead: Lead, membership_id: UUID | None) -> Lead:
        lead.assigned_membership_id = membership_id
        lead.updated_at = datetime.now(UTC)
        await self._session.flush()
        return lead

    async def archive(self, lead: Lead, *, when: datetime | None = None) -> Lead:
        lead.archived_at = when or datetime.now(UTC)
        lead.updated_at = datetime.now(UTC)
        await self._session.flush()
        return lead

    async def delete(self, lead: Lead) -> None:
        await self._session.delete(lead)
        await self._session.flush()

    async def stage_counts(self, *, organization_id: UUID) -> list[tuple[LeadStage, int, Decimal]]:
        result = await self._session.execute(
            select(
                Lead.stage,
                func.count(Lead.id),
                func.coalesce(func.sum(Lead.estimated_value), 0),
            )
            .where(
                Lead.organization_id == organization_id,
                Lead.archived_at.is_(None),
            )
            .group_by(Lead.stage)
        )
        return [(row[0], int(row[1]), Decimal(str(row[2]))) for row in result]
