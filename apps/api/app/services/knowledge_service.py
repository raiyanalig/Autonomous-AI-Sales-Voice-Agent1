"""Knowledge base use cases (Phase 9): ingest, list, delete and retrieve.

Ingestion pipeline for one uploaded document:

    save bytes -> create document row (uploaded)
    -> extract text -> clean -> chunk -> embed -> store chunks -> ready

Any failure during processing marks the document ``error`` instead of failing
the request. Retrieval embeds the query and runs a cosine search over the
tenant's chunks (RLS keeps it isolated to one organization).
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import ServiceError
from app.db.models.knowledge import DocumentStatus, KnowledgeDocument
from app.db.transaction import atomic
from app.repositories.knowledge_repository import KnowledgeRepository, RetrievedChunk
from app.services.document_ingestion import (
    DocumentExtractionError,
    allowed_content_type,
    chunk_text,
    clean_text,
    extension_for,
    extract_text,
    normalize_filename,
)
from app.services.document_storage import LocalDocumentStorage
from app.services.embeddings import EmbeddingError, EmbeddingProvider, build_embedding_provider

logger = logging.getLogger("salespilot.knowledge")


class KnowledgeError(ServiceError):
    status_code = 400
    default_message = "The knowledge base request could not be processed."


class DocumentNotFoundError(KnowledgeError):
    status_code = 404
    default_message = "The document was not found in this organization."


class KnowledgeBaseService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        settings: Settings | None = None,
        embedding_provider: EmbeddingProvider | None = None,
        storage: LocalDocumentStorage | None = None,
    ) -> None:
        self._session = session
        self._settings = settings or get_settings()
        # Providers are injectable for tests; production uses the configured ones.
        self._embeddings = embedding_provider or build_embedding_provider(
            provider=self._settings.embeddings_provider,
            model=self._settings.embedding_model,
            dimensions=self._settings.embedding_dimensions,
        )
        self._storage = storage or LocalDocumentStorage(self._settings.knowledge_storage_dir)
        self._repo = KnowledgeRepository(session)

    # ------------------------------------------------------------- retrieval
    async def retrieve(
        self,
        query: str,
        *,
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        """Semantic search over the current organization's chunks."""
        query = (query or "").strip()
        if not query:
            return []
        k = top_k or self._settings.retrieval_top_k
        k = max(1, min(k, self._settings.retrieval_top_k))
        query_vector = await asyncio.to_thread(self._embeddings.embed_one, query)
        return await self._repo.search(
            query_vector,
            top_k=k,
            min_score=self._settings.retrieval_min_score,
        )

    # ---------------------------------------------------------------- upload
    async def upload(
        self,
        *,
        organization_id: UUID,
        filename: str,
        content_type: str,
        content: bytes,
    ) -> KnowledgeDocument:
        """Store and process an uploaded document, returning the final row."""
        if not allowed_content_type(content_type):
            raise KnowledgeError("Unsupported file type. Allowed: PDF, DOCX, TXT.")
        if len(content) > self._settings.knowledge_max_upload_bytes:
            raise KnowledgeError("The file exceeds the maximum upload size for this server.")

        normalized = normalize_filename(content_type, filename)
        if not normalized:
            raise KnowledgeError("The document needs a file name.")

        async with atomic(self._session):
            document = await self._repo.create_document(
                organization_id=organization_id,
                filename=normalized,
                object_key=self._new_object_key(content_type),
                content_type=content_type,
                size_bytes=len(content),
            )
            await self._storage.save(organization_id, document.object_key, content)
            await self._repo.update_status(document.id, status=DocumentStatus.PROCESSING)
            try:
                chunks = await asyncio.to_thread(
                    self._extract_and_chunk, content, content_type, normalized
                )
                if chunks:
                    vectors = await asyncio.to_thread(self._embeddings.embed, chunks)
                    rows = [
                        {
                            "id": uuid.uuid4(),
                            "organization_id": organization_id,
                            "document_id": document.id,
                            "chunk_index": index,
                            "content": text,
                            "source_filename": normalized,
                            "embedding": vector,
                        }
                        for index, (text, vector) in enumerate(zip(chunks, vectors, strict=True))
                    ]
                    await self._repo.insert_chunks(rows)
                await self._repo.update_status(
                    document.id,
                    status=DocumentStatus.READY,
                    chunk_count=len(chunks),
                    metadata_json=json.dumps(
                        {"chars": sum(len(c) for c in chunks), "page_count": None}
                    ),
                )
            except (DocumentExtractionError, EmbeddingError) as exc:
                logger.warning(
                    "voice.knowledge.document_failed",
                    extra={"error": str(exc.message), "filename": normalized},
                )
                await self._repo.update_status(
                    document.id, status=DocumentStatus.ERROR, error_message=str(exc.message)
                )
            await self._session.refresh(document)
            return document

    def _new_object_key(self, content_type: str) -> str:
        return f"{uuid.uuid4().hex}.{extension_for(content_type)}"

    def _extract_and_chunk(self, content: bytes, content_type: str, filename: str) -> list[str]:
        extracted = extract_text(content, content_type)
        cleaned = clean_text(extracted.text)
        return chunk_text(
            cleaned,
            chunk_size=self._settings.knowledge_chunk_size,
            chunk_overlap=self._settings.knowledge_chunk_overlap,
        )

    # ---------------------------------------------------------------- listing
    async def list_documents(self) -> list[KnowledgeDocument]:
        return await self._repo.list_documents()

    async def get_document(self, document_id: UUID) -> KnowledgeDocument:
        document = await self._repo.get_document(document_id)
        if document is None or document.status is DocumentStatus.DELETED:
            raise DocumentNotFoundError()
        return document

    # --------------------------------------------------------------- deletion
    async def delete_document(self, document_id: UUID) -> None:
        async with atomic(self._session):
            document = await self.get_document(document_id)
            if document.status is DocumentStatus.DELETED:
                raise DocumentNotFoundError()
            await self._repo.mark_deleted(document.id)
            await self._repo.delete_chunks_for_document(document.id)
            await self._storage.delete(document.organization_id, document.object_key)
