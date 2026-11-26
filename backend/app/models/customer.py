"""Customer ORM model representing external prospects and accounts."""

import uuid
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.appointment import Appointment
    from app.models.conversation import Conversation
    from app.models.customer_memory import CustomerMemoryFact, CustomerMemoryPreference
    from app.models.lead import Lead
    from app.models.tenant import Tenant


class Customer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Prospect or client record owned by a specific tenant organization."""

    __tablename__ = "customers"
    __table_args__ = (
        # Prevent duplicate non-null emails within the same tenant.
        UniqueConstraint("tenant_id", "email", name="uq_customers_tenant_email"),
        # Supports composite tenant-isolated foreign keys from leads/conversations/appointments.
        UniqueConstraint("tenant_id", "id", name="uq_customers_tenant_id"),
        Index("ix_customers_tenant_created", "tenant_id", "created_at"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone_number: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    company_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    company_size: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    source: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)

    tenant: Mapped["Tenant"] = relationship(
        back_populates="customers",
        overlaps="conversations,leads,appointments",
    )
    conversations: Mapped[List["Conversation"]] = relationship(
        back_populates="customer",
        passive_deletes=True,
        overlaps="conversations,tenant",
    )
    leads: Mapped[List["Lead"]] = relationship(
        back_populates="customer",
        passive_deletes=True,
        overlaps="leads,tenant",
    )
    appointments: Mapped[List["Appointment"]] = relationship(
        back_populates="customer",
        passive_deletes=True,
        overlaps="appointments,tenant,assigned_user",
    )
    memory_facts: Mapped[List["CustomerMemoryFact"]] = relationship(
        back_populates="customer",
        passive_deletes=True,
        overlaps="tenant",
    )
    memory_preference: Mapped[Optional["CustomerMemoryPreference"]] = relationship(
        back_populates="customer",
        uselist=False,
        passive_deletes=True,
        overlaps="tenant",
    )
