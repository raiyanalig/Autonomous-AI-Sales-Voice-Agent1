"""Pydantic schemas for RAG knowledge documents, chunks, and source citations."""

import uuid
from datetime import datetime
from typing import List

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import DocumentProcessingStatus


class SourceReference(BaseModel):
    """Citation reference returned alongside RAG-grounded chat replies."""

    document_id: uuid.UUID
    filename: str
    chunk_index: int
    similarity_score: float = Field(..., ge=0.0, le=1.0)


class RetrievedChunk(BaseModel):
    """Relevant knowledge chunk retrieved via vector similarity search."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    chunk_index: int
    content: str
    similarity_score: float


class KnowledgeDocumentResponse(BaseModel):
    """Metadata representation of an uploaded tenant knowledge document."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    filename: str
    file_type: str
    file_size: int
    processing_status: DocumentProcessingStatus
    chunk_count: int = 0
    created_at: datetime
    updated_at: datetime


class KnowledgeDocumentListResponse(BaseModel):
    """List response for GET /api/v1/knowledge/documents."""

    count: int
    documents: List[KnowledgeDocumentResponse]


class KnowledgeDeleteResponse(BaseModel):
    """Confirmation response for DELETE /api/v1/knowledge/documents/{document_id}."""

    document_id: uuid.UUID
    deleted: bool = True
    message: str
