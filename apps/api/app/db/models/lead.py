"""CRM lead model and the single default sales pipeline."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.base import TimestampMixin


class LeadSource(StrEnum):
    WEBSITE = "website"
    REFERRAL = "referral"
    OUTBOUND = "outbound"
    EVENT = "event"
    OTHER = "other"


class LeadPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class LeadStage(StrEnum):
    NEW = "new"
    CONTACTED = "contacted"
    QUALIFIED = "qualified"
    DEMO_SCHEDULED = "demo_scheduled"
    PROPOSAL = "proposal"
    WON = "won"
    LOST = "lost"


# One fixed pipeline for the MVP. A future phase may make stages configurable.
DEFAULT_PIPELINE_STAGES: tuple[LeadStage, ...] = (
    LeadStage.NEW,
    LeadStage.CONTACTED,
    LeadStage.QUALIFIED,
    LeadStage.DEMO_SCHEDULED,
    LeadStage.PROPOSAL,
    LeadStage.WON,
    LeadStage.LOST,
)

STAGE_LABELS: dict[LeadStage, str] = {
    LeadStage.NEW: "New",
    LeadStage.CONTACTED: "Contacted",
    LeadStage.QUALIFIED: "Qualified",
    LeadStage.DEMO_SCHEDULED: "Demo Scheduled",
    LeadStage.PROPOSAL: "Proposal",
    LeadStage.WON: "Won",
    LeadStage.LOST: "Lost",
}


class Lead(TimestampMixin, Base):
    """A sales opportunity belonging to one organization."""

    __tablename__ = "leads"
    __table_args__ = (
        Index("ix_leads_organization_id_stage", "organization_id", "stage"),
        Index("ix_leads_organization_id_archived_at", "organization_id", "archived_at"),
        Index("ix_leads_contact_id", "contact_id"),
        Index("ix_leads_company_id", "company_id"),
        Index("ix_leads_assigned_membership_id", "assigned_membership_id"),
        CheckConstraint(
            "estimated_value IS NULL OR estimated_value >= 0",
            name="lead_estimated_value_non_negative",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    contact_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("contacts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    source: Mapped[LeadSource] = mapped_column(
        SAEnum(
            LeadSource,
            name="lead_source",
            native_enum=False,
            values_callable=lambda values: [item.value for item in values],
            validate_strings=True,
            length=20,
        ),
        nullable=False,
        default=LeadSource.OTHER,
        server_default="other",
    )
    priority: Mapped[LeadPriority] = mapped_column(
        SAEnum(
            LeadPriority,
            name="lead_priority",
            native_enum=False,
            values_callable=lambda values: [item.value for item in values],
            validate_strings=True,
            length=10,
        ),
        nullable=False,
        default=LeadPriority.MEDIUM,
        server_default="medium",
    )
    stage: Mapped[LeadStage] = mapped_column(
        SAEnum(
            LeadStage,
            name="lead_stage",
            native_enum=False,
            values_callable=lambda values: [item.value for item in values],
            validate_strings=True,
            length=20,
        ),
        nullable=False,
        default=LeadStage.NEW,
        server_default="new",
    )
    assigned_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organization_memberships.id", ondelete="SET NULL"),
        nullable=True,
    )
    estimated_value: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
