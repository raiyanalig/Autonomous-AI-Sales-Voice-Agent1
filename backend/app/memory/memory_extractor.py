"""LLM-backed structured customer memory extraction service."""

import uuid
from typing import List, Optional

from pydantic import ValidationError

from app.ai.base import LLMProvider
from app.ai.exceptions import LLMResponseError
from app.ai.provider import get_llm_provider
from app.ai.schemas import LLMGenerationConfig
from app.core.config import Settings, settings
from app.core.logging import logger
from app.memory.prompts import MEMORY_EXTRACTION_SYSTEM_PROMPT
from app.memory.schemas import ExtractedMemoryCandidate, MemoryExtractionEnvelope
from app.models.enums import MessageRole
from app.models.message import Message


class MemoryExtractor:
    """Extracts structured business facts from conversation transcripts via LLMProvider."""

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

    def _format_transcript(self, messages: List[Message]) -> tuple[str, List[Message]]:
        """Format conversation turns and index USER messages for traceability."""
        lines: List[str] = []
        customer_messages: List[Message] = []

        for msg in messages:
            if msg.role == MessageRole.USER:
                idx = len(customer_messages)
                customer_messages.append(msg)
                lines.append(f"[{idx}] Customer: {msg.content}")
            elif msg.role == MessageRole.ASSISTANT:
                lines.append(f"Assistant: {msg.content}")

        return "\n".join(lines), customer_messages

    def extract_from_messages(
        self,
        *,
        conversation_id: uuid.UUID,
        messages: List[Message],
    ) -> tuple[List[ExtractedMemoryCandidate], List[Message]]:
        """Run structured extraction on conversation messages.

        Returns:
            (candidate_memories, customer_messages)
        """
        transcript, customer_messages = self._format_transcript(messages)
        if not customer_messages:
            return [], []

        provider = self._resolve_provider()
        config = LLMGenerationConfig(
            model=self._settings.LLM_MODEL,
            temperature=0.1,
            max_output_tokens=self._settings.LLM_MAX_OUTPUT_TOKENS,
            timeout_seconds=self._settings.LLM_TIMEOUT_SECONDS,
        )

        raw_json = provider.generate_structured_json(
            system_prompt=MEMORY_EXTRACTION_SYSTEM_PROMPT,
            user_prompt=(
                "Extract verifiable customer business memories from this transcript:\n\n"
                f"{transcript}"
            ),
            response_schema=MemoryExtractionEnvelope,
            config=config,
        )

        try:
            envelope = MemoryExtractionEnvelope.model_validate_json(raw_json)
        except ValidationError as exc:
            logger.warning(
                "Malformed memory extraction output | conv=%s | provider=%s",
                conversation_id,
                provider.provider_name,
            )
            raise LLMResponseError(
                "Memory extraction returned malformed structured output.",
                provider=provider.provider_name,
                conversation_id=str(conversation_id),
            ) from exc

        logger.info(
            "Memory extraction completed | conv=%s | provider=%s | candidates=%d",
            conversation_id,
            provider.provider_name,
            len(envelope.memories),
        )
        return envelope.memories, customer_messages
