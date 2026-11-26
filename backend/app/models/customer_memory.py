"""Long-term customer memory facts and explicit consent preference models."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import MemoryConsentStatus, MemorySourceType, MemoryStatus

if TYPE_CHECKING:
    from app.models.conversation import Conversation
    from app.models.customer import Customer
    from app.models.message import Message
    from app.models.tenant import Tenant


class CustomerMemoryPreference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Explicit per-customer consent and retention preferences for long-term memory."""

    __tablename__ = "customer_memory_preferences"
    __table_args__ = (
        CheckConstraint(
            "retention_days IS NULL OR retention_days >= 1",
            name="retention_days_positive",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "customer_id"],
            ["customers.tenant_id", "customers.id"],
            ondelete="RESTRICT",
            name="fk_customer_memory_prefs_tenant_customer",
        ),
        UniqueConstraint(
            "tenant_id",
            "customer_id",
            name="uq_customer_memory_prefs_tenant_customer",
        ),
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
    # Privacy-first default: never assume consent when status is unknown or denied.
    memory_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    consent_status: Mapped[MemoryConsentStatus] = mapped_column(
        SAEnum(
            MemoryConsentStatus,
            name="memory_consent_status_enum",
            native_enum=False,
            length=32,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=MemoryConsentStatus.UNKNOWN,
    )
    retention_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    updated_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    consented_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    opted_out_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    customer: Mapped["Customer"] = relationship(
        back_populates="memory_preference",
        overlaps="memory_facts,tenant",
    )


class CustomerMemoryFact(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Versioned, traceable structured business fact remembered for a customer."""

    __tablename__ = "customer_memory_facts"
    __table_args__ = (
        CheckConstraint(
            "confidence_score >= 0 AND confidence_score <= 1",
            name="confidence_range",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "customer_id"],
            ["customers.tenant_id", "customers.id"],
            ondelete="RESTRICT",
            name="fk_customer_memory_facts_tenant_customer",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_conversation_id"],
            ["conversations.tenant_id", "conversations.id"],
            ondelete="RESTRICT",
            name="fk_customer_memory_facts_tenant_conversation",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_message_id"],
            ["messages.tenant_id", "messages.id"],
            ondelete="RESTRICT",
            name="fk_customer_memory_facts_tenant_message",
        ),
        # Enforce at most one active fact per (tenant_id, customer_id, memory_key)
        # while allowing superseded and deleted historical versions.
        Index(
            "uq_customer_memory_active_key",
            "tenant_id",
            "customer_id",
            "memory_key",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "ix_customer_memory_tenant_customer_status",
            "tenant_id",
            "customer_id",
            "status",
        ),
        Index("ix_customer_memory_expires_at", "expires_at"),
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
    memory_key: Mapped[str] = mapped_column(String(64), nullable=False)
    memory_value: Mapped[Any] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
    )
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    source_type: Mapped[MemorySourceType] = mapped_column(
        SAEnum(
            MemorySourceType,
            name="memory_source_type_enum",
            native_enum=False,
            length=32,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
    )
    source_conversation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    source_message_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    status: Mapped[MemoryStatus] = mapped_column(
        SAEnum(
            MemoryStatus,
            name="memory_status_enum",
            native_enum=False,
            length=32,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=MemoryStatus.ACTIVE,
    )
    is_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    superseded_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("customer_memory_facts.id", ondelete="SET NULL"),
        nullable=True,
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    tenant: Mapped["Tenant"] = relationship(
        overlaps="customer,memory_facts,memory_preference,source_conversation,source_message",
    )
    customer: Mapped["Customer"] = relationship(
        back_populates="memory_facts",
        overlaps="memory_preference,source_conversation,source_message,tenant",
    )
    source_conversation: Mapped[Optional["Conversation"]] = relationship(
        viewonly=True,
    )
    source_message: Mapped[Optional["Message"]] = relationship(
        viewonly=True,
    )
