"""Unit tests for the knowledge base service edge cases (no database)."""

from __future__ import annotations

import uuid

import pytest

from app.core.config import Settings
from app.services.document_storage import LocalDocumentStorage
from app.services.embeddings import DeterministicEmbeddingProvider
from app.services.knowledge_service import (
    DocumentNotFoundError,
    KnowledgeBaseService,
)


class _FakeSession:
    """Minimal stand-in: unused by the edge paths under test."""

    def in_transaction(self) -> bool:
        return False

    def begin(self):  # async context manager; atomic() enters it
        class _Inner:
            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):  # noqa: ANN001
                return False

        return _Inner()

    async def get(self, model, ident):  # noqa: ANN001, ANN002
        return None


def _settings(**overrides) -> Settings:
    values = {
        "knowledge_chunk_size": 100,
        "knowledge_chunk_overlap": 10,
        "embeddings_provider": "mock",
        "embedding_dimensions": 384,
        "knowledge_max_upload_bytes": 1024,
        "retrieval_top_k": 5,
        "retrieval_min_score": 0.0,
    }
    values.update(overrides)
    return Settings(**values)


def _service(**overrides) -> KnowledgeBaseService:
    return KnowledgeBaseService(
        _FakeSession(),
        settings=_settings(**overrides),
        embedding_provider=DeterministicEmbeddingProvider(dimensions=384),
        storage=LocalDocumentStorage("storage/knowledge-test"),
    )


async def test_upload_rejects_unsupported_type() -> None:
    service = _service()
    with pytest.raises(Exception) as excinfo:
        await service.upload(
            organization_id=uuid.uuid4(),
            filename="pic.png",
            content_type="image/png",
            content=b"x",
        )
    assert "Unsupported file type" in str(excinfo.value)


async def test_upload_rejects_oversized_file() -> None:
    service = _service(knowledge_max_upload_bytes=1024)
    with pytest.raises(Exception) as excinfo:
        await service.upload(
            organization_id=uuid.uuid4(),
            filename="big.txt",
            content_type="text/plain",
            content=b"x" * 2048,
        )
    assert "maximum upload size" in str(excinfo.value)


async def test_retrieve_empty_query_returns_empty() -> None:
    service = _service()
    assert await service.retrieve("   ") == []
    assert await service.retrieve("") == []


async def test_delete_missing_document_raises_not_found() -> None:
    service = _service()
    with pytest.raises(DocumentNotFoundError):
        await service.delete_document(uuid.uuid4())


async def test_get_missing_document_raises_not_found() -> None:
    service = _service()
    with pytest.raises(DocumentNotFoundError):
        await service.get_document(uuid.uuid4())
