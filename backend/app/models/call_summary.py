"""CallSummary ORM model storing conversation summaries and sentiment analysis."""

import uuid
from typing import TYPE_CHECKING, Any, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.conversation import Conversation
    from app.models.tenant import Tenant


class CallSummary(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured summary and sentiment analysis for a conversation session."""

    __tablename__ = "call_summaries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "conversation_id"],
            ["conversations.tenant_id", "conversations.id"],
            ondelete="RESTRICT",
            name="fk_call_summaries_tenant_conversation",
        ),
        UniqueConstraint(
            "tenant_id",
            "conversation_id",
            name="uq_call_summaries_tenant_conversation",
        ),
        Index("ix_call_summaries_tenant_created", "tenant_id", "created_at"),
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
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    customer_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    company_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    product_interest: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    budget_info: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    purchase_intention: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    lead_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    appointment_status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    sentiment: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    frustration: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    urgency: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    buying_interest: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    objections: Mapped[Optional[List[str]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    human_handoff_required: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    key_requirements: Mapped[Optional[Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    recommended_action: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    tenant: Mapped["Tenant"] = relationship(
        back_populates="call_summaries",
        overlaps="conversation",
    )
    conversation: Mapped["Conversation"] = relationship(
        back_populates="call_summary",
        overlaps="call_summaries,tenant",
    )
