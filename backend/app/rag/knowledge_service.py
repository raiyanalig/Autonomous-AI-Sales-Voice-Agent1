"""RAG document ingestion, tenant-isolated vector retrieval, and citation formatting."""

import math
import uuid
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings, settings
from app.core.logging import logger
from app.models.document_chunk import DocumentChunk
from app.models.enums import DocumentProcessingStatus
from app.models.knowledge_document import KnowledgeDocument
from app.rag.chunker import split_text_into_chunks
from app.rag.embeddings import EmbeddingProvider, get_embedding_provider
from app.rag.schemas import (
    KnowledgeDeleteResponse,
    KnowledgeDocumentListResponse,
    KnowledgeDocumentResponse,
    RetrievedChunk,
    SourceReference,
)
from app.rag.text_extractor import extract_text_from_upload


def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    """Compute bounded cosine similarity in [0.0, 1.0] for retrieval scoring."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    sim = dot / (norm_a * norm_b)
    return max(0.0, min(1.0, float(sim)))


def is_pgvector_enabled(db: Session) -> bool:
    """Check whether the pgvector extension is active in the connected PostgreSQL DB."""
    return bool(
        db.execute(text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")).scalar()
    )


class KnowledgeService:
    """Manages tenant-isolated knowledge documents, chunk embeddings, and RAG search."""

    def __init__(
        self,
        embedding_provider: Optional[EmbeddingProvider] = None,
        active_settings: Optional[Settings] = None,
    ) -> None:
        self._settings = active_settings or settings
        self._embedding_provider = embedding_provider

    def _resolve_embedder(self) -> EmbeddingProvider:
        if self._embedding_provider is not None:
            return self._embedding_provider
        return get_embedding_provider(self._settings)

    def upload_and_index_document(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        filename: str,
        content_bytes: bytes,
    ) -> KnowledgeDocumentResponse:
        """Extract text, chunk, embed, and store a tenant-owned PDF/TXT document."""
        file_type, extracted_text = extract_text_from_upload(filename, content_bytes)
        chunks_text = split_text_into_chunks(
            extracted_text,
            chunk_size=self._settings.RAG_CHUNK_SIZE,
            overlap=self._settings.RAG_CHUNK_OVERLAP,
        )
        if not chunks_text:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Document produced no text chunks.",
            )

        document = KnowledgeDocument(
            tenant_id=tenant_id,
            filename=filename,
            file_type=file_type,
            file_size=len(content_bytes),
            processing_status=DocumentProcessingStatus.PROCESSING,
        )
        db.add(document)
        db.commit()
        db.refresh(document)

        try:
            embedder = self._resolve_embedder()
            vectors = embedder.embed_texts(chunks_text)
        except Exception:
            document.processing_status = DocumentProcessingStatus.FAILED
            db.commit()
            raise

        use_pgvector = is_pgvector_enabled(db)
        for idx, (chunk_str, vec) in enumerate(zip(chunks_text, vectors)):
            if use_pgvector:
                vec_literal = "[" + ",".join(f"{float(v):.8f}" for v in vec) + "]"
                chunk_id = uuid.uuid4()
                db.execute(
                    text(
                        "INSERT INTO document_chunks "
                        "(id, tenant_id, document_id, chunk_index, content, metadata, embedding, embedding_model) "
                        "VALUES (:id, :tenant_id, :document_id, :chunk_index, :content, CAST(:meta AS jsonb), "
                        "CAST(:embedding AS vector), :embedding_model)"
                    ),
                    {
                        "id": chunk_id,
                        "tenant_id": tenant_id,
                        "document_id": document.id,
                        "chunk_index": idx,
                        "content": chunk_str,
                        "meta": f'{{"filename": "{filename}", "file_type": "{file_type}"}}',
                        "embedding": vec_literal,
                        "embedding_model": embedder.model_name,
                    },
                )
            else:
                db.add(
                    DocumentChunk(
                        tenant_id=tenant_id,
                        document_id=document.id,
                        chunk_index=idx,
                        content=chunk_str,
                        chunk_metadata={"filename": filename, "file_type": file_type},
                        embedding=vec,
                        embedding_model=embedder.model_name,
                    )
                )

        document.processing_status = DocumentProcessingStatus.COMPLETED
        db.commit()
        db.refresh(document)

        logger.info(
            "Indexed knowledge document | doc=%s | type=%s | chunks=%d | pgvector=%s",
            document.id,
            file_type,
            len(chunks_text),
            use_pgvector,
        )

        return KnowledgeDocumentResponse(
            id=document.id,
            tenant_id=document.tenant_id,
            filename=document.filename,
            file_type=document.file_type,
            file_size=document.file_size,
            processing_status=document.processing_status,
            chunk_count=len(chunks_text),
            created_at=document.created_at,
            updated_at=document.updated_at,
        )

    def list_documents(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
    ) -> KnowledgeDocumentListResponse:
        """List all knowledge documents strictly scoped to `tenant_id`."""
        docs = list(
            db.scalars(
                select(KnowledgeDocument)
                .where(KnowledgeDocument.tenant_id == tenant_id)
                .order_by(KnowledgeDocument.created_at.desc())
            ).all()
        )
        counts_rows = db.execute(
            select(DocumentChunk.document_id, func.count(DocumentChunk.id))
            .where(DocumentChunk.tenant_id == tenant_id)
            .group_by(DocumentChunk.document_id)
        ).all()
        counts_map = {doc_id: count for doc_id, count in counts_rows}

        responses = [
            KnowledgeDocumentResponse(
                id=doc.id,
                tenant_id=doc.tenant_id,
                filename=doc.filename,
                file_type=doc.file_type,
                file_size=doc.file_size,
                processing_status=doc.processing_status,
                chunk_count=counts_map.get(doc.id, 0),
                created_at=doc.created_at,
                updated_at=doc.updated_at,
            )
            for doc in docs
        ]
        return KnowledgeDocumentListResponse(count=len(responses), documents=responses)

    def delete_document(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        document_id: uuid.UUID,
    ) -> KnowledgeDeleteResponse:
        """Delete a tenant-owned knowledge document and cascade-remove its chunks."""
        doc = db.scalar(
            select(KnowledgeDocument).where(
                KnowledgeDocument.tenant_id == tenant_id,
                KnowledgeDocument.id == document_id,
            )
        )
        if doc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Knowledge document not found for the current tenant.",
            )

        db.delete(doc)
        db.commit()
        return KnowledgeDeleteResponse(
            document_id=document_id,
            deleted=True,
            message=f"Deleted knowledge document '{doc.filename}' and its indexed chunks.",
        )

    def retrieve_relevant_chunks(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        query_text: str,
        top_k: Optional[int] = None,
        min_similarity: Optional[float] = None,
    ) -> List[RetrievedChunk]:
        """Retrieve top-k similar chunks strictly scoped to `tenant_id`."""
        has_docs = db.scalar(
            select(KnowledgeDocument.id)
            .where(
                KnowledgeDocument.tenant_id == tenant_id,
                KnowledgeDocument.processing_status == DocumentProcessingStatus.COMPLETED,
            )
            .limit(1)
        )
        if has_docs is None:
            return []

        k = top_k if top_k is not None else self._settings.RAG_TOP_K
        threshold = (
            min_similarity
            if min_similarity is not None
            else self._settings.RAG_MIN_SIMILARITY
        )

        embedder = self._resolve_embedder()
        query_vec = embedder.embed_query(query_text)

        if is_pgvector_enabled(db):
            vec_literal = "[" + ",".join(f"{float(v):.8f}" for v in query_vec) + "]"
            rows = db.execute(
                text(
                    "SELECT dc.id, dc.document_id, kd.filename, dc.chunk_index, dc.content, "
                    "1 - (dc.embedding <=> CAST(:qvec AS vector)) AS similarity "
                    "FROM document_chunks dc "
                    "JOIN knowledge_documents kd "
                    "  ON kd.tenant_id = dc.tenant_id AND kd.id = dc.document_id "
                    "WHERE dc.tenant_id = :tenant_id "
                    "  AND kd.processing_status = 'COMPLETED' "
                    "  AND dc.embedding IS NOT NULL "
                    "ORDER BY dc.embedding <=> CAST(:qvec AS vector) ASC "
                    "LIMIT :top_k"
                ),
                {
                    "qvec": vec_literal,
                    "tenant_id": tenant_id,
                    "top_k": k,
                },
            ).all()

            results: List[RetrievedChunk] = []
            for row in rows:
                score = max(0.0, min(1.0, float(row.similarity)))
                if score >= threshold:
                    results.append(
                        RetrievedChunk(
                            chunk_id=row.id,
                            document_id=row.document_id,
                            filename=row.filename,
                            chunk_index=row.chunk_index,
                            content=row.content,
                            similarity_score=round(score, 4),
                        )
                    )
            return results

        # Fallback cosine similarity over tenant-isolated DOUBLE PRECISION[] chunks
        chunk_rows = db.execute(
            select(
                DocumentChunk.id,
                DocumentChunk.document_id,
                KnowledgeDocument.filename,
                DocumentChunk.chunk_index,
                DocumentChunk.content,
                DocumentChunk.embedding,
            )
            .join(
                KnowledgeDocument,
                (KnowledgeDocument.tenant_id == DocumentChunk.tenant_id)
                & (KnowledgeDocument.id == DocumentChunk.document_id),
            )
            .where(
                DocumentChunk.tenant_id == tenant_id,
                KnowledgeDocument.processing_status == DocumentProcessingStatus.COMPLETED,
                DocumentChunk.embedding.is_not(None),
            )
        ).all()

        scored: List[RetrievedChunk] = []
        for row in chunk_rows:
            score = _cosine_similarity(query_vec, list(row.embedding or []))
            if score >= threshold:
                scored.append(
                    RetrievedChunk(
                        chunk_id=row.id,
                        document_id=row.document_id,
                        filename=row.filename,
                        chunk_index=row.chunk_index,
                        content=row.content,
                        similarity_score=round(score, 4),
                    )
                )

        scored.sort(key=lambda c: c.similarity_score, reverse=True)
        return scored[:k]

    def format_rag_context(
        self,
        chunks: List[RetrievedChunk],
    ) -> tuple[Optional[str], List[SourceReference]]:
        """Format retrieved chunks into a grounded prompt context and source citations."""
        if not chunks:
            return None, []

        lines = [
            "KNOWLEDGE BASE CONTEXT (verified company documents — ground product, pricing, and policy answers strictly in these excerpts):"
        ]
        sources: List[SourceReference] = []
        for chunk in chunks:
            lines.append(
                f"[Source: {chunk.filename} | Chunk #{chunk.chunk_index}]\n{chunk.content}"
            )
            sources.append(
                SourceReference(
                    document_id=chunk.document_id,
                    filename=chunk.filename,
                    chunk_index=chunk.chunk_index,
                    similarity_score=chunk.similarity_score,
                )
            )

        return "\n\n".join(lines), sources


def get_knowledge_service() -> KnowledgeService:
    """FastAPI dependency factory for KnowledgeService."""
    return KnowledgeService()
