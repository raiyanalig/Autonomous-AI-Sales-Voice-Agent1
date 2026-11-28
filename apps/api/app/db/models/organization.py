"""Organization model: the tenant boundary for all future tenant-owned data."""

import uuid
from enum import StrEnum

from sqlalchemy import CheckConstraint, String, text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.base import TimestampMixin


class OrganizationStatus(StrEnum):
    """Lifecycle state of a customer organization."""

    ACTIVE = "active"
    SUSPENDED = "suspended"


class Organization(TimestampMixin, Base):
    """A customer organization and its tenant boundary."""

    __tablename__ = "organizations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'suspended')",
            name="organization_status_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    status: Mapped[OrganizationStatus] = mapped_column(
        SAEnum(
            OrganizationStatus,
            name="organization_status",
            native_enum=False,
            values_callable=lambda values: [item.value for item in values],
            validate_strings=True,
            length=20,
        ),
        nullable=False,
        server_default=text("'active'"),
    )
