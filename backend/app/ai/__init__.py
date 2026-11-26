"""Generative AI / LLM abstraction, prompts, providers, and service layer."""

from app.ai.base import LLMProvider
from app.ai.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMProviderError,
    LLMRateLimitError,
    LLMResponseError,
    LLMTimeoutError,
)
from app.ai.llm_service import LLMService, get_llm_service
from app.ai.provider import GeminiProvider, MockLLMProvider, get_llm_provider
from app.ai.schemas import (
    DetectedIntent,
    LLMGenerationConfig,
    LLMMessage,
    LLMProviderResult,
    StructuredSalesOutput,
    TokenUsage,
)

__all__ = [
    "DetectedIntent",
    "GeminiProvider",
    "LLMAuthenticationError",
    "LLMConfigurationError",
    "LLMGenerationConfig",
    "LLMMessage",
    "LLMProvider",
    "LLMProviderError",
    "LLMProviderResult",
    "LLMRateLimitError",
    "LLMResponseError",
    "LLMService",
    "LLMTimeoutError",
    "MockLLMProvider",
    "StructuredSalesOutput",
    "TokenUsage",
    "get_llm_provider",
    "get_llm_service",
]
