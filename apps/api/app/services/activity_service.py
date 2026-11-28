"""Activity use cases for the lead timeline."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import CRMNotFoundError, PermissionDeniedError
from app.core.permissions import OrganizationRole
from app.db.models.activity import Activity, ActivityType
from app.db.models.organization_membership import OrganizationMembership
from app.db.tenant import set_tenant_context
from app.db.transaction import atomic
from app.repositories.activity_repository import ActivityRepository
from app.repositories.lead_repository import LeadRepository


class ActivityService:
    def __init__(self, session: AsyncSession, actor: OrganizationMembership) -> None:
        self._session = session
        self._actor = actor
        self._activities = ActivityRepository(session)
        self._leads = LeadRepository(session)

    async def _require_visible_lead(self, lead_id: UUID):
        lead = await self._leads.get_by_id(lead_id)
        if lead is None:
            raise CRMNotFoundError()
        if (
            self._actor.role is OrganizationRole.REPRESENTATIVE
            and lead.assigned_membership_id != self._actor.id
        ):
            raise PermissionDeniedError("You can only view activities on your leads.")
        return lead

    async def list(self, *, organization_id: UUID, lead_id: UUID) -> list[Activity]:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            await self._require_visible_lead(lead_id)
            return await self._activities.list_for_lead(lead_id=lead_id)

    async def create(
        self,
        *,
        organization_id: UUID,
        lead_id: UUID,
        activity_type: ActivityType,
        subject: str,
        description: str | None,
        due_date: datetime | None,
    ) -> Activity:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            await self._require_visible_lead(lead_id)
            return await self._activities.create(
                organization_id=organization_id,
                lead_id=lead_id,
                activity_type=activity_type,
                subject=subject.strip(),
                description=description.strip() if description else None,
                due_date=due_date,
            )
