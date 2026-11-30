"""Persistent conversation memory (Phase 9).

Conversation summaries and structured customer facts are stored durably in
PostgreSQL, scoped by organization (RLS) and by the customer. Short-lived
session context lives in Redis (see ``app.services.conversation_memory``);
this table persists important information across sessions.

Retention: rows carry an expiry and a ``retained`` flag. Records that are not
``retained`` and have expired are treated as absent by the reader, so deletion
and retention requirements are honored at the storage boundary.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.base import TimestampMixin


class ConversationMemory(TimestampMixin, Base):
    """Durable per-customer memory for one organization and assistant context."""

    __tablename__ = "conversation_memories"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Stable external customer identifier supplied by the calling integration
    # (e.g. a CRM contact_id or a generated session customer id).
    customer_key: Mapped[str] = mapped_column(String(128), nullable=False)
    language: Mapped[str] = mapped_column(String(16), nullable=False, server_default="en")
    # Durable summary of previous conversations.
    summary: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    # Structured customer facts (requirements, preferences) as JSON.
    facts: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # Soft-expiry. Readers ignore rows past this time unless retained.
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    _retained: Mapped[bool] = mapped_column("retained", nullable=False, server_default="false")
