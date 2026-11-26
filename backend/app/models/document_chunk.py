"""DocumentChunk ORM model with embedding vector storage for RAG."""

import uuid
from typing import TYPE_CHECKING, Any, List, Optional

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Double,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.knowledge_document import KnowledgeDocument
    from app.models.tenant import Tenant


class DocumentChunk(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Text chunk extracted from a KnowledgeDocument along with its embedding vector."""

    __tablename__ = "document_chunks"
    __table_args__ = (
        CheckConstraint("chunk_index >= 0", name="chunk_index_non_negative"),
        ForeignKeyConstraint(
            ["tenant_id", "document_id"],
            ["knowledge_documents.tenant_id", "knowledge_documents.id"],
            ondelete="CASCADE",
            name="fk_document_chunks_tenant_document",
        ),
        UniqueConstraint(
            "tenant_id",
            "document_id",
            "chunk_index",
            name="uq_document_chunks_doc_index",
        ),
        Index("ix_document_chunks_tenant_doc", "tenant_id", "document_id"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # Python attribute named `chunk_metadata` to avoid colliding with SQLAlchemy's `Base.metadata`,
    # mapped to PostgreSQL column name `metadata`.
    chunk_metadata: Mapped[Optional[dict[str, Any]]] = mapped_column(
        "metadata",
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    # Stored as pgvector `vector(768)` when the pgvector extension is installed on PostgreSQL,
    # or `DOUBLE PRECISION[]` fallback when pgvector is unavailable on the host DB server.
    embedding: Mapped[Optional[List[float]]] = mapped_column(
        ARRAY(Double()),
        nullable=True,
    )
    embedding_model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    tenant: Mapped["Tenant"] = relationship(
        back_populates="document_chunks",
        overlaps="chunks,document",
    )
    document: Mapped["KnowledgeDocument"] = relationship(
        back_populates="chunks",
        overlaps="document_chunks,tenant",
    )
