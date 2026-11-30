"""Embedding providers for the knowledge base (Phase 9).

A local, multilingual Sentence Transformers model is used when configured. It is
loaded lazily on first use so application startup never downloads or loads a
large model. A deterministic ``mock`` provider is the default so the API, tests
and the default stack run without the ``rag`` extra or any model download.

Dimension parity is enforced: every vector returned must match the configured
``embedding_dimensions`` (which must equal the pgvector column size, 384).
"""

from __future__ import annotations

import hashlib
import logging
import math
from abc import ABC, abstractmethod
from collections.abc import Sequence

from app.core.errors import ServiceError

logger = logging.getLogger("salespilot.knowledge")


class EmbeddingError(ServiceError):
    status_code = 503
    default_message = "Embedding generation is unavailable."


class EmbeddingProvider(ABC):
    """Convert text into dense vectors of a fixed, known dimensionality."""

    dimensions: int

    @abstractmethod
    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one normalized float vector per input text."""

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]

    def _check_dimensions(self, vectors: Sequence[Sequence[float]]) -> None:
        for vector in vectors:
            if len(vector) != self.dimensions:
                raise EmbeddingError(
                    f"Embedding produced {len(vector)} dimensions, expected {self.dimensions}"
                )


class SentenceTransformersEmbeddingProvider(EmbeddingProvider):
    """Local multilingual embeddings via sentence-transformers (lazy-loaded)."""

    def __init__(self, *, model_name: str, dimensions: int) -> None:
        self.model_name = model_name
        self.dimensions = dimensions
        self._model = None

    def _load(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:  # pragma: no cover - depends on optional extra
                raise EmbeddingError(
                    "Sentence Transformers is not installed. "
                    "Enable the 'rag' extra to use real embeddings."
                ) from exc
            logger.info(
                "voice.knowledge.embedding_model_loading",
                extra={"model": self.model_name},
            )
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        try:
            model = self._load()
            vectors = model.encode(
                list(texts),
                normalize_embeddings=True,
                convert_to_numpy=True,
            )
            result = [list(map(float, vector)) for vector in vectors]
        except EmbeddingError:
            raise
        except Exception as exc:
            logger.warning("voice.knowledge.embedding_failed", extra={"error": str(exc)})
            raise EmbeddingError("The embedding model could not process this text.") from exc
        self._check_dimensions(result)
        return result


class DeterministicEmbeddingProvider(EmbeddingProvider):
    """Deterministic, mock embeddings for automated tests and offline use.

    Different text yields different vectors and identical text yields identical
    vectors, so similarity ordering is stable across runs. It does not carry any
    real semantic meaning; real retrieval requires the Sentence Transformers
    provider.
    """

    def __init__(self, *, dimensions: int = 384) -> None:
        self.dimensions = dimensions

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            vector: list[float] = []
            for index in range(self.dimensions):
                seed = (digest[(index * 2) % len(digest)] << 8) | digest[
                    (index * 2 + 1) % len(digest)
                ]
                raw = (seed / 65535.0) * 2.0 - 1.0
                vector.append(raw)
            vectors.append(_normalize(vector))
        self._check_dimensions(vectors)
        return vectors


def _normalize(vector: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def build_embedding_provider(*, provider: str, model: str, dimensions: int) -> EmbeddingProvider:
    """Create the configured provider (``mock`` or ``sentence_transformers``)."""
    if provider == "sentence_transformers":
        return SentenceTransformersEmbeddingProvider(model_name=model, dimensions=dimensions)
    return DeterministicEmbeddingProvider(dimensions=dimensions)
