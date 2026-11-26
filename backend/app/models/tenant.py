"""Tenant ORM model representing registered SaaS organizations."""

from typing import TYPE_CHECKING, List

from sqlalchemy import Boolean, Enum as SAEnum, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import SubscriptionStatus

if TYPE_CHECKING:
    from app.models.appointment import Appointment
    from app.models.audit_log import AuditLog
    from app.models.call_summary import CallSummary
    from app.models.conversation import Conversation
    from app.models.customer import Customer
    from app.models.document_chunk import DocumentChunk
    from app.models.knowledge_document import KnowledgeDocument
    from app.models.lead import Lead
    from app.models.message import Message
    from app.models.user import User


class Tenant(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Top-level organization record isolating all tenant-owned business data."""

    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    subscription_status: Mapped[SubscriptionStatus] = mapped_column(
        SAEnum(SubscriptionStatus, name="subscription_status_enum", native_enum=False, length=32),
        nullable=False,
        default=SubscriptionStatus.TRIAL,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Deletion rule: passive_deletes=True + RESTRICT FKs ensure deleting a tenant
    # never silently destroys historical business, CRM, or audit records.
    users: Mapped[List["User"]] = relationship(
        back_populates="tenant",
        passive_deletes=True,
    )
    customers: Mapped[List["Customer"]] = relationship(
        back_populates="tenant",
        passive_deletes=True,
    )
    conversations: Mapped[List["Conversation"]] = relationship(
        back_populates="tenant",
        passive_deletes=True,
        overlaps="conversations,customer",
    )
    messages: Mapped[List["Message"]] = relationship(
        back_populates="tenant",
        passive_deletes=True,
        overlaps="conversation,messages",
    )
    leads: Mapped[List["Lead"]] = relationship(
        back_populates="tenant",
        passive_deletes=True,
        overlaps="customer,leads",
    )
    appointments: Mapped[List["Appointment"]] = relationship(
        back_populates="tenant",
        passive_deletes=True,
        overlaps="appointments,assigned_user,customer",
    )
    call_summaries: Mapped[List["CallSummary"]] = relationship(
        back_populates="tenant",
        passive_deletes=True,
        overlaps="call_summary,conversation",
    )
    knowledge_documents: Mapped[List["KnowledgeDocument"]] = relationship(
        back_populates="tenant",
        passive_deletes=True,
    )
    document_chunks: Mapped[List["DocumentChunk"]] = relationship(
        back_populates="tenant",
        passive_deletes=True,
        overlaps="chunks,document",
    )
    audit_logs: Mapped[List["AuditLog"]] = relationship(
        back_populates="tenant",
        passive_deletes=True,
        overlaps="audit_logs,user",
    )
