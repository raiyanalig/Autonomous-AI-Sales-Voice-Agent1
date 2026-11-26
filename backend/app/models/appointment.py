"""Appointment ORM model for scheduled discovery and sales meetings."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import AppointmentStatus

if TYPE_CHECKING:
    from app.models.customer import Customer
    from app.models.tenant import Tenant
    from app.models.user import User


class Appointment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """UTC-normalized scheduled meeting with overlap and idempotency protections."""

    __tablename__ = "appointments"
    __table_args__ = (
        CheckConstraint("end_time > start_time", name="time_order"),
        ForeignKeyConstraint(
            ["tenant_id", "customer_id"],
            ["customers.tenant_id", "customers.id"],
            ondelete="RESTRICT",
            name="fk_appointments_tenant_customer",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "assigned_user_id"],
            ["users.tenant_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_appointments_tenant_assigned_user",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_conversation_id"],
            ["conversations.tenant_id", "conversations.id"],
            ondelete="RESTRICT",
            name="fk_appointments_tenant_conversation",
        ),
        Index("ix_appointments_tenant_start_time", "tenant_id", "start_time"),
        Index("ix_appointments_tenant_customer", "tenant_id", "customer_id"),
        Index(
            "uq_appointments_tenant_idempotency",
            "tenant_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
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
    assigned_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    source_conversation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    idempotency_key: Mapped[Optional[str]] = mapped_column(
        String(128),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[AppointmentStatus] = mapped_column(
        SAEnum(AppointmentStatus, name="appointment_status_enum", native_enum=False, length=32),
        nullable=False,
        default=AppointmentStatus.SCHEDULED,
    )

    tenant: Mapped["Tenant"] = relationship(
        back_populates="appointments",
        overlaps="assigned_user,customer",
    )
    customer: Mapped["Customer"] = relationship(
        back_populates="appointments",
        overlaps="appointments,assigned_user,tenant",
    )
    assigned_user: Mapped[Optional["User"]] = relationship(
        back_populates="assigned_appointments",
        overlaps="appointments,customer,tenant",
    )
