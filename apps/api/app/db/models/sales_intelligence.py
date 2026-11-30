"""Sales intelligence models (Phase 10).

Three tenant-owned concerns are persisted:

* ``lead_scores`` — a snapshot of a lead's explainable score and qualification
  (0-100, Hot/Warm/Cold) plus the contributing factors and BANT-style signals.
  Every recomputation inserts a new row, so the full history of score changes
  is preserved. The "current" score is simply the most recent row.
* ``call_analyses`` — structured analysis of one call transcript: summary,
  sentiment, intent, objections, buying signals, action items and next steps.
  The raw transcript is stored alongside so results always have their source.

Both tables carry the transaction-local tenant predicate used by the rest of
the schema, enforcing row-level security at the database.
"""

from __future__ import annotations

import uuid
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.base import TimestampMixin


class LeadClassification(StrEnum):
    """Qualification bucket for a lead."""

    HOT = "hot"
    WARM = "warm"
    COLD = "cold"


class CallSentiment(StrEnum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"


class CallIntent(StrEnum):
    PURCHASE = "purchase"
    INFORMATION = "information"
    OBJECTION = "objection"
    SUPPORT = "support"
    OTHER = "other"


def _enum_col(enum, name: str, length: int = 16):
    return SAEnum(
        enum,
        name=name,
        native_enum=False,
        values_callable=lambda values: [item.value for item in values],
        validate_strings=True,
        length=length,
    )


class LeadScore(TimestampMixin, Base):
    """One explainable scoring snapshot for a lead."""

    __tablename__ = "lead_scores"
    __table_args__ = (
        Index("ix_lead_scores_lead_id_created_at", "lead_id", "created_at"),
        Index("ix_lead_scores_organization_id", "organization_id"),
        CheckConstraint("score >= 0 AND score <= 100", name="lead_score_range"),
        CheckConstraint(
            "classification IN ('hot', 'warm', 'cold')", name="lead_classification_check"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    lead_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("leads.id", ondelete="CASCADE"),
        nullable=False,
    )
    language: Mapped[str] = mapped_column(String(16), nullable=False, server_default="en")
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    classification: Mapped[LeadClassification] = mapped_column(
        _enum_col(LeadClassification, "lead_classification"),
        nullable=False,
    )
    explanation: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    # BANT-style signals (budget/needs/authority/urgency/timeline) with
    # availability flags so unavailable signals surface as "unknown".
    signals: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # List of {"label", "points", "reason", "available"} contributing factors.
    factors: Mapped[list | None] = mapped_column(JSONB, nullable=True)


class CallAnalysis(TimestampMixin, Base):
    """Structured intelligence for a single call transcript."""

    __tablename__ = "call_analyses"
    __table_args__ = (
        Index("ix_call_analyses_lead_id_created_at", "lead_id", "created_at"),
        Index("ix_call_analyses_organization_id", "organization_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    lead_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("leads.id", ondelete="CASCADE"),
        nullable=False,
    )
    # The CRM call activity this analysis belongs to, when known.
    activity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("activities.id", ondelete="SET NULL"),
        nullable=True,
    )
    language: Mapped[str] = mapped_column(String(16), nullable=False, server_default="en")
    transcript: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    sentiment: Mapped[CallSentiment] = mapped_column(
        _enum_col(CallSentiment, "call_sentiment"), nullable=False
    )
    intent: Mapped[CallIntent] = mapped_column(_enum_col(CallIntent, "call_intent"), nullable=False)
    objections: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    buying_signals: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    action_items: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    next_steps: Mapped[list | None] = mapped_column(JSONB, nullable=True)
