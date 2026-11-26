"""Lead ORM model representing qualified sales opportunities."""

import uuid
from decimal import Decimal
from typing import TYPE_CHECKING, Any, List, Optional

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Enum as SAEnum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import LeadStatus

if TYPE_CHECKING:
    from app.models.customer import Customer
    from app.models.tenant import Tenant


class Lead(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Sales qualification record linked to a customer within the same tenant."""

    __tablename__ = "leads"
    __table_args__ = (
        CheckConstraint("score >= 0 AND score <= 100", name="score_range"),
        CheckConstraint("budget IS NULL OR budget >= 0", name="budget_non_negative"),
        ForeignKeyConstraint(
            ["tenant_id", "customer_id"],
            ["customers.tenant_id", "customers.id"],
            ondelete="RESTRICT",
            name="fk_leads_tenant_customer",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_conversation_id"],
            ["conversations.tenant_id", "conversations.id"],
            ondelete="RESTRICT",
            name="fk_leads_tenant_conversation",
        ),
        Index("ix_leads_tenant_status", "tenant_id", "status"),
        Index("ix_leads_tenant_customer", "tenant_id", "customer_id"),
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
    source_conversation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    status: Mapped[LeadStatus] = mapped_column(
        SAEnum(LeadStatus, name="lead_status_enum", native_enum=False, length=32),
        nullable=False,
        default=LeadStatus.COLD,
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    company_size: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    budget: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    product_interest: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    current_solution: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    purchase_timeline: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    purchase_intent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    business_requirements: Mapped[Optional[List[str]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    scoring_breakdown: Mapped[Optional[dict[str, int]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    missing_information: Mapped[Optional[List[str]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    qualification_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    tenant: Mapped["Tenant"] = relationship(
        back_populates="leads",
        overlaps="customer",
    )
    customer: Mapped["Customer"] = relationship(
        back_populates="leads",
        overlaps="leads,tenant",
    )
