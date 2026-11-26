"""High-level LLM orchestration service with structured observability logging."""

from typing import List, Optional

from app.ai.base import LLMProvider
from app.ai.exceptions import LLMProviderError
from app.ai.prompts import build_sales_system_prompt
from app.ai.provider import get_llm_provider
from app.ai.schemas import LLMGenerationConfig, LLMMessage, LLMProviderResult
from app.core.config import Settings, settings
from app.core.logging import logger


class LLMService:
    """Coordinates prompt building, generation config, provider calls, and safe logging."""

    def __init__(
        self,
        provider: Optional[LLMProvider] = None,
        active_settings: Optional[Settings] = None,
    ) -> None:
        self._settings = active_settings or settings
        self._provider = provider

    def _resolve_provider(self) -> LLMProvider:
        if self._provider is not None:
            return self._provider
        return get_llm_provider(self._settings)

    def generate_sales_reply(
        self,
        *,
        conversation_id: str,
        history: List[LLMMessage],
        user_message: str,
        structured: bool = True,
        memory_context: Optional[str] = None,
        rag_context: Optional[str] = None,
    ) -> LLMProviderResult:
        """Generate an AI sales reply and log safe observability metrics."""
        generation_config = LLMGenerationConfig(
            model=self._settings.LLM_MODEL,
            temperature=self._settings.LLM_TEMPERATURE,
            max_output_tokens=self._settings.LLM_MAX_OUTPUT_TOKENS,
            timeout_seconds=self._settings.LLM_TIMEOUT_SECONDS,
        )
        system_prompt = build_sales_system_prompt(
            self._settings.DEMO_COMPANY_KNOWLEDGE,
            memory_context=memory_context,
            rag_context=rag_context,
        )
        provider_name = self._settings.LLM_PROVIDER

        try:
            provider = self._resolve_provider()
            provider_name = provider.provider_name
            result = provider.generate_reply(
                system_prompt=system_prompt,
                history=history,
                user_message=user_message,
                config=generation_config,
                structured=structured,
            )
        except LLMProviderError as exc:
            exc.conversation_id = exc.conversation_id or conversation_id
            logger.error(
                "LLM generation failed | conv=%s | provider=%s | model=%s | error=%s",
                conversation_id,
                exc.provider or provider_name,
                generation_config.model,
                exc.error_code,
            )
            raise

        usage_summary = (
            f"tokens(prompt={result.usage.prompt_tokens}, "
            f"completion={result.usage.completion_tokens}, "
            f"total={result.usage.total_tokens})"
            if result.usage is not None
            else "tokens=unavailable"
        )
        # Safe observability log: never logs API keys or full private conversation text.
        logger.info(
            "LLM generation succeeded | conv=%s | provider=%s | model=%s | "
            "duration_ms=%.2f | intent=%s | human_assist=%s | %s",
            conversation_id,
            result.provider,
            result.model,
            result.duration_ms,
            result.detected_intent,
            result.requires_human_assistance,
            usage_summary,
        )
        return result


def get_llm_service() -> LLMService:
    """FastAPI dependency factory returning an LLMService configured from settings."""
    return LLMService()
