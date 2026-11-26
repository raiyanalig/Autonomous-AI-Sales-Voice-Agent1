"""Typed exception hierarchy for external LLM provider and configuration failures."""

from typing import Optional

from fastapi import status


class LLMProviderError(RuntimeError):
    """Base exception for controlled AI provider failures."""

    error_code: str = "llm_provider_error"
    status_code: int = status.HTTP_502_BAD_GATEWAY

    def __init__(
        self,
        message: str,
        *,
        provider: Optional[str] = None,
        conversation_id: Optional[str] = None,
        retryable: bool = True,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.provider = provider
        self.conversation_id = conversation_id
        self.retryable = retryable


class LLMConfigurationError(LLMProviderError):
    """Raised when required provider credentials or settings are missing/invalid."""

    error_code = "llm_not_configured"
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE


class LLMAuthenticationError(LLMProviderError):
    """Raised when the external LLM provider rejects authentication credentials."""

    error_code = "llm_authentication_error"
    status_code = status.HTTP_502_BAD_GATEWAY

    def __init__(self, message: str, **kwargs) -> None:
        kwargs.setdefault("retryable", False)
        super().__init__(message, **kwargs)


class LLMRateLimitError(LLMProviderError):
    """Raised when the external LLM provider enforces a rate limit or quota."""

    error_code = "llm_rate_limit"
    status_code = status.HTTP_429_TOO_MANY_REQUESTS


class LLMTimeoutError(LLMProviderError):
    """Raised when an external LLM request exceeds the configured timeout."""

    error_code = "llm_timeout"
    status_code = status.HTTP_504_GATEWAY_TIMEOUT


class LLMResponseError(LLMProviderError):
    """Raised when the LLM returns an empty or malformed/unparseable response."""

    error_code = "llm_invalid_response"
    status_code = status.HTTP_502_BAD_GATEWAY
