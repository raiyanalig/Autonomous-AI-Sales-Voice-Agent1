"""Activity persistence. Activities are append-only in this MVP."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.activity import Activity, ActivityType
from app.db.models.lead import Lead


class ActivityRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        organization_id: UUID,
        lead_id: UUID,
        activity_type: ActivityType,
        subject: str,
        description: str | None = None,
        due_date: datetime | None = None,
    ) -> Activity:
        activity = Activity(
            id=uuid4(),
            organization_id=organization_id,
            lead_id=lead_id,
            activity_type=activity_type,
            subject=subject,
            description=description,
            due_date=due_date,
        )
        self._session.add(activity)
        await self._session.flush()
        return activity

    async def list_for_lead(self, *, lead_id: UUID, limit: int = 100) -> list[Activity]:
        result = await self._session.execute(
            select(Activity)
            .where(Activity.lead_id == lead_id)
            .order_by(Activity.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def recent(self, *, organization_id: UUID, limit: int = 5) -> list[tuple[Activity, str]]:
        result = await self._session.execute(
            select(Activity, Lead.title)
            .join(Lead, Lead.id == Activity.lead_id)
            .where(Activity.organization_id == organization_id)
            .order_by(Activity.created_at.desc())
            .limit(limit)
        )
        return [(row[0], row[1]) for row in result]
