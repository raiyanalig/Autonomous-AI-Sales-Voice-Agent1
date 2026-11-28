"""Organization membership: the link between a global user and a tenant."""

from __future__ import annotations

import uuid
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.permissions import OrganizationRole
from app.db.base import Base
from app.db.models.base import TimestampMixin


class MembershipStatus(StrEnum):
    """Whether a membership may currently access the organization."""

    ACTIVE = "active"
    SUSPENDED = "suspended"


class OrganizationMembership(TimestampMixin, Base):
    """A user's role and status inside one organization."""

    __tablename__ = "organization_memberships"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "organization_id",
            name="uq_organization_memberships_user_id_organization_id",
        ),
        CheckConstraint(
            "role IN ('owner', 'admin', 'manager', 'representative')",
            name="organization_membership_role_check",
        ),
        CheckConstraint(
            "status IN ('active', 'suspended')",
            name="organization_membership_status_check",
        ),
        Index(
            "ix_organization_memberships_organization_id_status",
            "organization_id",
            "status",
        ),
        Index("ix_organization_memberships_user_id", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[OrganizationRole] = mapped_column(
        SAEnum(
            OrganizationRole,
            name="organization_role",
            native_enum=False,
            values_callable=lambda values: [item.value for item in values],
            validate_strings=True,
            length=20,
        ),
        nullable=False,
    )
    status: Mapped[MembershipStatus] = mapped_column(
        SAEnum(
            MembershipStatus,
            name="membership_status",
            native_enum=False,
            values_callable=lambda values: [item.value for item in values],
            validate_strings=True,
            length=20,
        ),
        nullable=False,
        default=MembershipStatus.ACTIVE,
        server_default=text("'active'"),
    )
