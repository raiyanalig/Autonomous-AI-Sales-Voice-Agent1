"""Message ORM model storing ordered turns within a conversation."""

import uuid
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Enum as SAEnum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin
from app.models.enums import MessageRole

if TYPE_CHECKING:
    from app.models.conversation import Conversation
    from app.models.tenant import Tenant


class Message(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Individual utterance or tool message in a conversation transcript."""

    __tablename__ = "messages"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "conversation_id"],
            ["conversations.tenant_id", "conversations.id"],
            ondelete="RESTRICT",
            name="fk_messages_tenant_conversation",
        ),
        UniqueConstraint("tenant_id", "id", name="uq_messages_tenant_id"),
        # Composite index optimized for chronological conversation history retrieval.
        Index(
            "ix_messages_tenant_conversation_created",
            "tenant_id",
            "conversation_id",
            "created_at",
        ),
        Index(
            "uq_messages_tenant_conv_turn_role",
            "tenant_id",
            "conversation_id",
            "client_turn_id",
            "role",
            unique=True,
            postgresql_where=text("client_turn_id IS NOT NULL"),
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )
    role: Mapped[MessageRole] = mapped_column(
        SAEnum(MessageRole, name="message_role_enum", native_enum=False, length=32),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    client_turn_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    tenant: Mapped["Tenant"] = relationship(
        back_populates="messages",
        overlaps="conversation",
    )
    conversation: Mapped["Conversation"] = relationship(
        back_populates="messages",
        overlaps="messages,tenant",
    )
