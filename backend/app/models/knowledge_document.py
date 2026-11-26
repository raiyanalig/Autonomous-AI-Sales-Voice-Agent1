"""KnowledgeDocument ORM model for uploaded tenant RAG source files."""

import uuid
from typing import TYPE_CHECKING, List

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Enum as SAEnum,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import DocumentProcessingStatus

if TYPE_CHECKING:
    from app.models.document_chunk import DocumentChunk
    from app.models.tenant import Tenant


class KnowledgeDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Metadata and ingestion status for a tenant-owned knowledge base document."""

    __tablename__ = "knowledge_documents"
    __table_args__ = (
        CheckConstraint("file_size >= 0", name="file_size_non_negative"),
        UniqueConstraint("tenant_id", "id", name="uq_knowledge_documents_tenant_id"),
        Index("ix_knowledge_documents_tenant_status", "tenant_id", "processing_status"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    processing_status: Mapped[DocumentProcessingStatus] = mapped_column(
        SAEnum(
            DocumentProcessingStatus,
            name="document_processing_status_enum",
            native_enum=False,
            length=32,
        ),
        nullable=False,
        default=DocumentProcessingStatus.PENDING,
    )

    tenant: Mapped["Tenant"] = relationship(
        back_populates="knowledge_documents",
        overlaps="document_chunks",
    )
    # Derived chunks are safe to cascade-delete when their source document is deleted.
    chunks: Mapped[List["DocumentChunk"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
        overlaps="document_chunks,tenant",
    )
