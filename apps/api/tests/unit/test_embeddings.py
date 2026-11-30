"""Unit tests for the embedding providers (mock + lazy sentence-transformers)."""

from __future__ import annotations

import pytest

from app.services.embeddings import (
    DeterministicEmbeddingProvider,
    EmbeddingError,
    SentenceTransformersEmbeddingProvider,
    build_embedding_provider,
)


def _norm(vector: list[float]) -> float:
    return sum(v * v for v in vector) ** 0.5


def test_mock_provider_deterministic() -> None:
    provider = DeterministicEmbeddingProvider(dimensions=8)
    a = provider.embed_one("hello world")
    b = provider.embed_one("hello world")
    c = provider.embed_one("different text")
    assert a == b
    assert a != c


def test_mock_provider_normalized_and_dimensioned() -> None:
    provider = DeterministicEmbeddingProvider(dimensions=384)
    vector = provider.embed_one("anything")
    assert len(vector) == 384
    assert _norm(vector) == pytest.approx(1.0, abs=1e-5)


def test_build_provider_defaults_to_mock() -> None:
    provider = build_embedding_provider(provider="mock", model="x", dimensions=384)
    assert isinstance(provider, DeterministicEmbeddingProvider)


def test_build_provider_returns_sentence_transformer() -> None:
    provider = build_embedding_provider(provider="sentence_transformers", model="x", dimensions=384)
    assert isinstance(provider, SentenceTransformersEmbeddingProvider)
    # Model must NOT load at construction (startup must stay light).
    assert provider._model is None


def test_sentence_transformer_raises_when_uninstalled(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = SentenceTransformersEmbeddingProvider(model_name="x", dimensions=384)

    import sys

    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    with pytest.raises(EmbeddingError):
        provider.embed(["hello"])
