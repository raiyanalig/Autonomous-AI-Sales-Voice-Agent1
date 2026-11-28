"""Append-only audit-event persistence."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.audit_event import AuditEvent


class AuditRepository:
    """Insert audit rows. No update or delete method exists on purpose."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(
        self,
        *,
        event_type: str,
        actor_user_id: UUID | None = None,
        organization_id: UUID | None = None,
        target_type: str | None = None,
        target_id: str | None = None,
        request_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AuditEvent:
        event = AuditEvent(
            id=uuid4(),
            actor_user_id=actor_user_id,
            organization_id=organization_id,
            event_type=event_type,
            target_type=target_type,
            target_id=target_id,
            request_id=request_id,
            event_data=metadata or {},
            # Supplying created_at avoids the ORM's INSERT ... RETURNING. Under
            # row-level security, RETURNING applies the SELECT policy, and a
            # global (NULL-organization) event is intentionally invisible to
            # tenant contexts, so RETURNING would fail the insert.
            created_at=datetime.now(UTC),
        )
        self._session.add(event)
        await self._session.flush()
        return event
