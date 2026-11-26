"""Conversation ORM model tracking customer interaction sessions."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin
from app.models.enums import ConversationChannel, ConversationStatus

if TYPE_CHECKING:
    from app.models.call_summary import CallSummary
    from app.models.customer import Customer
    from app.models.message import Message
    from app.models.tenant import Tenant


class Conversation(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Multi-channel sales interaction session tied to a tenant and customer."""

    __tablename__ = "conversations"
    __table_args__ = (
        # Enforce at DB level that conversation.customer_id belongs to the same tenant_id.
        ForeignKeyConstraint(
            ["tenant_id", "customer_id"],
            ["customers.tenant_id", "customers.id"],
            ondelete="RESTRICT",
            name="fk_conversations_tenant_customer",
        ),
        UniqueConstraint("tenant_id", "id", name="uq_conversations_tenant_id"),
        Index("ix_conversations_tenant_customer", "tenant_id", "customer_id"),
        Index("ix_conversations_tenant_status", "tenant_id", "status"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )
    channel: Mapped[ConversationChannel] = mapped_column(
        SAEnum(ConversationChannel, name="conversation_channel_enum", native_enum=False, length=32),
        nullable=False,
    )
    status: Mapped[ConversationStatus] = mapped_column(
        SAEnum(ConversationStatus, name="conversation_status_enum", native_enum=False, length=32),
        nullable=False,
        default=ConversationStatus.ACTIVE,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    ended_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    escalated_to_human: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    escalation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    escalated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    language: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)

    tenant: Mapped["Tenant"] = relationship(
        back_populates="conversations",
        overlaps="customer,messages,call_summary",
    )
    customer: Mapped["Customer"] = relationship(
        back_populates="conversations",
        overlaps="conversations,tenant",
    )
    messages: Mapped[List["Message"]] = relationship(
        back_populates="conversation",
        passive_deletes=True,
        overlaps="messages,tenant",
    )
    call_summary: Mapped[Optional["CallSummary"]] = relationship(
        back_populates="conversation",
        uselist=False,
        passive_deletes=True,
        overlaps="call_summaries,tenant",
    )
