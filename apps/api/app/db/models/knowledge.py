"""Knowledge base (RAG) models for Phase 9.

Two tenant-owned tables:

* ``knowledge_documents`` — one row per uploaded company document with the
  original file metadata and processing status.
* ``knowledge_chunks`` — each extracted semantic chunk plus its embedding
  vector, used for similarity search.

Both use PostgreSQL row-level security: tenant isolation is enforced by the
database itself through the transaction-local ``app.current_tenant_id`` setting
that the organization dependency establishes.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.base import TimestampMixin


class DocumentStatus(StrEnum):
    """Lifecycle of an uploaded knowledge document."""

    UPLOADED = "uploaded"
    PROCESSING = "processing"
    READY = "ready"
    ERROR = "error"
    DELETED = "deleted"


# pgvector needs a fixed dimensionality on the column. This mirrors the
# default embedding_dimensions setting; the migration creates the column with
# the same value. Changing it requires a coordinated migration + model update.
EMBEDDING_DIMENSIONS = 384


class KnowledgeDocument(TimestampMixin, Base):
    """A company document uploaded to the tenant knowledge base."""

    __tablename__ = "knowledge_documents"
    __table_args__ = (
        CheckConstraint(
            "status IN ('uploaded', 'processing', 'ready', 'error', 'deleted')",
            name="knowledge_document_status_check",
        ),
        CheckConstraint("size_bytes > 0", name="knowledge_document_size_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Original name is kept for display; storage uses a generated object key.
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    object_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    content_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[DocumentStatus] = mapped_column(
        SAEnum(
            DocumentStatus,
            name="knowledge_document_status",
            native_enum=False,
            values_callable=lambda values: [item.value for item in values],
            validate_strings=True,
            length=20,
        ),
        nullable=False,
        server_default=text("'uploaded'"),
    )
    # Short human note for the ERROR state (e.g. extraction failure).
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    # How many chunks were produced (0 while not processed).
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    # Human-readable metadata. Stored as JSON text; read and written by the service.
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class KnowledgeChunk(Base):
    """A single semantic chunk of an uploaded document plus its embedding."""

    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        CheckConstraint("chunk_index >= 0", name="knowledge_chunk_index_nonnegative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # Source metadata denormalized for light retrieval responses.
    source_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    source_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # float32 description field; pgvector indexes and searches this column.
    embedding: Mapped[list[float]] = mapped_column(
        Vector(EMBEDDING_DIMENSIONS),
        nullable=False,
    )
