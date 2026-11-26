"""Embedding provider abstraction with Gemini and offline dev-mock implementations."""

from abc import ABC, abstractmethod
import hashlib
import math
import re
from typing import List, Optional

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.ai.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMProviderError,
    LLMRateLimitError,
    LLMResponseError,
    LLMTimeoutError,
)
from app.core.config import Settings, settings


class EmbeddingProvider(ABC):
    """Abstract interface for generating dense text embedding vectors."""

    model_name: str
    dimensions: int

    @abstractmethod
    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate embedding vectors for a batch of document chunks."""

    def embed_query(self, query: str) -> List[float]:
        """Generate an embedding vector for a search query."""
        vectors = self.embed_texts([query])
        return vectors[0]


class GeminiEmbeddingProvider(EmbeddingProvider):
    """Embedding provider backed by the official `google-genai` SDK."""

    def __init__(
        self,
        *,
        api_key: Optional[str],
        model_name: str,
        dimensions: int,
        timeout_seconds: float,
    ) -> None:
        if not api_key:
            raise LLMConfigurationError(
                "GEMINI_API_KEY is required to generate document embeddings.",
                provider="gemini",
                retryable=False,
            )
        self._api_key = api_key
        self.model_name = model_name
        self.dimensions = dimensions
        self._timeout_ms = int(timeout_seconds * 1000)

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Call Gemini embed_content for each text or batch and validate vector lengths."""
        if not texts:
            return []

        config = types.EmbedContentConfig(
            output_dimensionality=self.dimensions,
            http_options=types.HttpOptions(timeout=self._timeout_ms),
        )
        try:
            client = genai.Client(api_key=self._api_key)
            response = client.models.embed_content(
                model=self.model_name,
                contents=texts,
                config=config,
            )
        except genai_errors.APIError as exc:
            code = getattr(exc, "code", None)
            if code in (401, 403):
                raise LLMAuthenticationError(
                    "Embedding provider rejected credentials.",
                    provider="gemini",
                ) from exc
            if code == 429:
                raise LLMRateLimitError(
                    "Embedding rate limit exceeded. Please retry shortly.",
                    provider="gemini",
                ) from exc
            if code in (408, 504):
                raise LLMTimeoutError(
                    "Embedding request timed out.",
                    provider="gemini",
                ) from exc
            raise LLMProviderError(
                "Embedding API failed.",
                provider="gemini",
            ) from exc
        except (TimeoutError, httpx.TimeoutException) as exc:
            raise LLMTimeoutError(
                "Embedding request timed out.",
                provider="gemini",
            ) from exc
        except Exception as exc:
            raise LLMProviderError(
                "Unable to reach embedding provider.",
                provider="gemini",
            ) from exc

        embeddings = getattr(response, "embeddings", None) or []
        if len(embeddings) != len(texts):
            raise LLMResponseError(
                "Embedding provider returned an unexpected vector count.",
                provider="gemini",
            )

        vectors: List[List[float]] = []
        for item in embeddings:
            values = list(getattr(item, "values", None) or [])
            if not values:
                raise LLMResponseError(
                    "Embedding provider returned an empty vector.",
                    provider="gemini",
                )
            vectors.append([float(v) for v in values])
        return vectors


class MockEmbeddingProvider(EmbeddingProvider):
    """Deterministic feature-hashed vector embedder for offline `mock` mode only."""

    model_name = "mock-feature-hash-embedder"

    def __init__(self, dimensions: int = 768) -> None:
        self.dimensions = dimensions

    def _embed_single(self, text: str) -> List[float]:
        vec = [0.0] * self.dimensions
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        features = list(tokens)
        # Add character trigrams so partial word stems still align cleanly
        for tok in tokens:
            if len(tok) >= 4:
                features.extend(tok[i : i + 3] for i in range(len(tok) - 2))

        for feat in features:
            digest = hashlib.sha256(feat.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self.dimensions
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        return [self._embed_single(t) for t in texts]


def get_embedding_provider(active_settings: Optional[Settings] = None) -> EmbeddingProvider:
    """Instantiate the configured embedding provider."""
    cfg = active_settings or settings
    if cfg.LLM_PROVIDER.lower() == "mock":
        if cfg.ENVIRONMENT == "production":
            raise LLMConfigurationError(
                "Mock embedding provider cannot be used in production.",
                provider="mock",
                retryable=False,
            )
        return MockEmbeddingProvider(dimensions=cfg.EMBEDDING_DIMENSIONS)

    return GeminiEmbeddingProvider(
        api_key=cfg.GEMINI_API_KEY,
        model_name=cfg.EMBEDDING_MODEL,
        dimensions=cfg.EMBEDDING_DIMENSIONS,
        timeout_seconds=cfg.LLM_TIMEOUT_SECONDS,
    )
