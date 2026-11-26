"""User ORM model for employees and administrators within a tenant."""

import uuid
from typing import TYPE_CHECKING, List

from sqlalchemy import (
    Boolean,
    Enum as SAEnum,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import UserRole

if TYPE_CHECKING:
    from app.models.appointment import Appointment
    from app.models.audit_log import AuditLog
    from app.models.tenant import Tenant


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Organization staff member or administrator scoped to a single tenant."""

    __tablename__ = "users"
    __table_args__ = (
        # Scope email uniqueness to each tenant organization.
        UniqueConstraint("tenant_id", "email", name="uq_users_tenant_email"),
        # Supports composite tenant-isolated foreign keys from child tables.
        UniqueConstraint("tenant_id", "id", name="uq_users_tenant_id"),
        Index("ix_users_tenant_role", "tenant_id", "role"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    # Only salted cryptographic password hashes are ever persisted; never plaintext.
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        SAEnum(UserRole, name="user_role_enum", native_enum=False, length=32),
        nullable=False,
        default=UserRole.SALES_AGENT,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    tenant: Mapped["Tenant"] = relationship(
        back_populates="users",
        overlaps="appointments,audit_logs",
    )
    assigned_appointments: Mapped[List["Appointment"]] = relationship(
        back_populates="assigned_user",
        passive_deletes=True,
        overlaps="appointments,tenant,customer",
    )
    audit_logs: Mapped[List["AuditLog"]] = relationship(
        back_populates="user",
        passive_deletes=True,
        overlaps="audit_logs,tenant",
    )
