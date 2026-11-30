"""Request/response contracts for the knowledge base API (Phase 9)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeDocumentOut(BaseModel):
    """A document in the tenant knowledge base with its processing status."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    content_type: str
    size_bytes: int
    status: str
    chunk_count: int
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class KnowledgeDocumentList(BaseModel):
    items: list[KnowledgeDocumentOut]
    total: int


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=50)


class RetrievedSource(BaseModel):
    document_id: UUID
    source_filename: str
    source_page: int | None = None
    content: str
    score: float


class KnowledgeSearchResponse(BaseModel):
    query: str
    items: list[RetrievedSource]
    total: int
