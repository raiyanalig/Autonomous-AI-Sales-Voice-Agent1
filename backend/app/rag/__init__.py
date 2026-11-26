"""Company Knowledge Base & RAG retrieval subsystem."""

from app.rag.embeddings import (
    EmbeddingProvider,
    GeminiEmbeddingProvider,
    MockEmbeddingProvider,
    get_embedding_provider,
)
from app.rag.knowledge_service import KnowledgeService, get_knowledge_service

__all__ = [
    "EmbeddingProvider",
    "GeminiEmbeddingProvider",
    "KnowledgeService",
    "MockEmbeddingProvider",
    "get_embedding_provider",
    "get_knowledge_service",
]
