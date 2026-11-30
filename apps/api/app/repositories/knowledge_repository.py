"""Data access for the knowledge base (Phase 9).

Tenant scoping is enforced by PostgreSQL row-level security (the caller's org
dependency sets the transaction-local tenant id), so the repository never needs
to pass an explicit ``organization_id`` filter. The vector similarity search
uses the pgvector ``<=>`` cosine operator over the HNSW index.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import Integer, bindparam, delete, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.knowledge import (
    EMBEDDING_DIMENSIONS,
    DocumentStatus,
    KnowledgeChunk,
    KnowledgeDocument,
)


@dataclass(frozen=True)
class RetrievedChunk:
    document_id: UUID
    chunk_id: UUID
    chunk_index: int
    content: str
    source_filename: str
    source_page: int | None
    score: float


class KnowledgeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ------------------------------------------------------------- documents
    async def create_document(
        self,
        *,
        organization_id: UUID,
        filename: str,
        object_key: str,
        content_type: str,
        size_bytes: int,
    ) -> KnowledgeDocument:
        document = KnowledgeDocument(
            organization_id=organization_id,
            filename=filename,
            object_key=object_key,
            content_type=content_type,
            size_bytes=size_bytes,
            status=DocumentStatus.UPLOADED,
        )
        self._session.add(document)
        await self._session.flush()
        return document

    async def get_document(self, document_id: UUID) -> KnowledgeDocument | None:
        result = await self._session.get(KnowledgeDocument, document_id)
        return result

    async def list_documents(self) -> list[KnowledgeDocument]:
        result = await self._session.execute(
            select(KnowledgeDocument)
            .where(KnowledgeDocument.status != DocumentStatus.DELETED)
            .order_by(KnowledgeDocument.created_at.desc())
        )
        return list(result.scalars().all())

    async def update_status(
        self,
        document_id: UUID,
        *,
        status: DocumentStatus,
        error_message: str | None = None,
        chunk_count: int | None = None,
        metadata_json: str | None = None,
    ) -> None:
        values: dict[str, Any] = {"status": status}
        if error_message is not None:
            values["error_message"] = error_message
        if chunk_count is not None:
            values["chunk_count"] = chunk_count
        if metadata_json is not None:
            values["metadata_json"] = metadata_json
        if status is DocumentStatus.READY:
            values["processed_at"] = datetime.now(UTC)
        await self._session.execute(
            update(KnowledgeDocument).where(KnowledgeDocument.id == document_id).values(**values)
        )

    async def mark_deleted(self, document_id: UUID) -> None:
        await self._session.execute(
            update(KnowledgeDocument)
            .where(KnowledgeDocument.id == document_id)
            .values(status=DocumentStatus.DELETED)
        )

    async def delete_chunks_for_document(self, document_id: UUID) -> None:
        await self._session.execute(
            delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document_id)
        )

    # ---------------------------------------------------------------- chunks
    async def insert_chunks(self, chunks: list[dict[str, Any]]) -> None:
        self._session.add_all(KnowledgeChunk(**chunk) for chunk in chunks)

    async def search(
        self,
        query_vector: list[float],
        *,
        top_k: int,
        min_score: float,
    ) -> list[RetrievedChunk]:
        """Cosine-similarity search restricted to the current tenant by RLS."""
        statement = (
            text(
                """
                SELECT
                    document_id, id, chunk_index, content,
                    source_filename, source_page,
                    1 - (embedding <=> :query) AS similarity
                FROM knowledge_chunks
                ORDER BY embedding <=> :query
                LIMIT :limit
                """
            )
            # Declare the vector bind so asyncpg serializes the list as a
            # pgvector vector instead of guessing an array type.
            .bindparams(
                bindparam("query", type_=Vector(EMBEDDING_DIMENSIONS)),
                bindparam("limit", type_=Integer),
            )
        )
        result = await self._session.execute(
            statement,
            {"query": query_vector, "limit": top_k},
        )
        rows = result.all()
        return [
            RetrievedChunk(
                document_id=row.document_id,
                chunk_id=row.id,
                chunk_index=row.chunk_index,
                content=row.content,
                source_filename=row.source_filename,
                source_page=row.source_page,
                score=round(float(row.similarity), 4),
            )
            for row in rows
            if float(row.similarity) >= min_score
        ]
