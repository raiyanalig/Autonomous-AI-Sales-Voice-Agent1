"""CRM overview metrics for the dashboard. All numbers come from the database."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.activity import Activity
from app.db.models.company import Company
from app.db.models.contact import Contact
from app.db.models.lead import Lead, LeadStage
from app.db.tenant import set_tenant_context
from app.db.transaction import atomic
from app.repositories.activity_repository import ActivityRepository
from app.repositories.lead_repository import LeadRepository

OPEN_STAGES = (
    LeadStage.NEW,
    LeadStage.CONTACTED,
    LeadStage.QUALIFIED,
    LeadStage.DEMO_SCHEDULED,
    LeadStage.PROPOSAL,
)


@dataclass(frozen=True)
class CRMOverview:
    companies: int
    contacts: int
    leads_total: int
    leads_open: int
    leads_archived: int
    pipeline_value: Decimal
    stage_counts: list[tuple[LeadStage, int, Decimal]]
    recent_activities: list[tuple[Activity, str]]


class CRMOverviewService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._leads = LeadRepository(session)
        self._activities = ActivityRepository(session)

    async def get(self, *, organization_id: UUID) -> CRMOverview:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)

            companies = (
                await self._session.execute(
                    select(func.count())
                    .select_from(Company)
                    .where(Company.organization_id == organization_id)
                )
            ).scalar_one()
            contacts = (
                await self._session.execute(
                    select(func.count())
                    .select_from(Contact)
                    .where(Contact.organization_id == organization_id)
                )
            ).scalar_one()
            leads_total = (
                await self._session.execute(
                    select(func.count())
                    .select_from(Lead)
                    .where(
                        Lead.organization_id == organization_id,
                        Lead.archived_at.is_(None),
                    )
                )
            ).scalar_one()
            leads_archived = (
                await self._session.execute(
                    select(func.count())
                    .select_from(Lead)
                    .where(
                        Lead.organization_id == organization_id,
                        Lead.archived_at.is_not(None),
                    )
                )
            ).scalar_one()
            leads_open = (
                await self._session.execute(
                    select(func.count())
                    .select_from(Lead)
                    .where(
                        Lead.organization_id == organization_id,
                        Lead.archived_at.is_(None),
                        Lead.stage.in_(OPEN_STAGES),
                    )
                )
            ).scalar_one()
            pipeline_value = (
                await self._session.execute(
                    select(func.coalesce(func.sum(Lead.estimated_value), 0)).where(
                        Lead.organization_id == organization_id,
                        Lead.archived_at.is_(None),
                        Lead.stage.in_(OPEN_STAGES),
                    )
                )
            ).scalar_one()
            stage_counts = await self._leads.stage_counts(organization_id=organization_id)
            recent = await self._activities.recent(organization_id=organization_id, limit=5)

        return CRMOverview(
            companies=int(companies),
            contacts=int(contacts),
            leads_total=int(leads_total),
            leads_open=int(leads_open),
            leads_archived=int(leads_archived),
            pipeline_value=Decimal(str(pipeline_value)),
            stage_counts=stage_counts,
            recent_activities=recent,
        )
