"""LLM provider abstraction and the SalesPilot assistant system prompt.

Phase 8 adds local model intelligence with no paid provider and no RAG yet.
This module keeps the model behind a small ``LLMProvider`` interface so a
mock (used by tests and offline development) and Ollama live side by side.

The heavy model SDK (``langchain_ollama``) is imported lazily so that mock
mode and the test suite never need Ollama or a downloaded model.
"""

from __future__ import annotations

import asyncio
import logging
import os
from abc import ABC, abstractmethod

logger = logging.getLogger("salespilot.llm")

# Languages the conversation layer understands for voice.
SUPPORTED_LANGUAGES = {"en", "hi"}

# Concise, voice-friendly fallback when the model cannot be reached.
FALLBACK_RESPONSES: dict[str, str] = {
    "en": (
        "I'm sorry, I could not reach my assistant model just now. "
        "A representative can help with that."
    ),
    "hi": (
        "माफ़ कीजिए, मुझे अभी अपने सहायक मॉडल तक पहुँच नहीं हो सकी। "
        "एक प्रतिनिधि इसमें मदद कर सकता है।"
    ),
}


class LLMError(Exception):
    """Raised when the model cannot produce a response (timeout, outage, etc.)."""


class LLMProvider(ABC):
    """Asynchronously turn a message history into a model response string."""

    @abstractmethod
    async def complete(self, messages: list[dict], language: str) -> str:
        """Return the assistant reply for ``messages``.

        ``messages`` is a list of ``{"role": ..., "content": ...}`` dicts where
        role is one of ``system``, ``user`` or ``assistant``.
        """


class OllamaLLMProvider(LLMProvider):
    """Local Ollama-backed provider using langchain-ollama's ChatOllama."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_seconds: float = 30.0,
        temperature: float = 0.6,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = max(1.0, timeout_seconds)
        self._temperature = temperature
        self._llm = None

    def _chat(self):
        # Lazy create so importing this module never touches langchain.
        if self._llm is None:
            from langchain_ollama import ChatOllama

            self._llm = ChatOllama(
                base_url=self._base_url,
                model=self._model,
                temperature=self._temperature,
                timeout=self._timeout,
            )
        return self._llm

    async def complete(self, messages: list[dict], language: str) -> str:
        converted = [_to_langchain_message(message) for message in messages]
        try:
            # Basic streaming: consume tokens as they arrive and join them,
            # so a slow model still reports progress and the call is bounded
            # by a timeout.
            chunks: list[str] = []
            async for chunk in self._chat().astream(converted):
                content = chunk.content
                if content:
                    chunks.append(str(content))
            text = "".join(chunks).strip()
            if not text:
                raise LLMError("Model returned an empty response")
            return text
        except TimeoutError as exc:  # pragma: no cover - depends on runtime
            raise LLMError(f"Ollama timed out after {self._timeout}s") from exc
        except LLMError:
            raise
        except Exception as exc:
            logger.warning("voice.llm.ollama_failed", extra={"error": str(exc)})
            raise LLMError(f"Ollama request failed: {exc}") from exc


class MockLLMProvider(LLMProvider):
    """Deterministic provider for automated tests and offline development.

    Responds in the requested language and records every call so tests can
    assert conversation context and session isolation.
    """

    def __init__(
        self,
        *,
        base_url: str = "",
        model: str = "mock",
        timeout_seconds: float = 1.0,
        temperature: float = 0.0,
    ) -> None:
        self.base_url = base_url
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.temperature = temperature
        self.calls: list[tuple[list[dict], str]] = []

    async def complete(self, messages: list[dict], language: str) -> str:
        # Simulate a little async latency so timeouts are exercised realistically.
        await asyncio.sleep(0)
        self.calls.append((messages, language))
        if language == "hi":
            return "नमस्ते! मैं सुना, क्या आप अपनी ज़रूरत के बारे में बता सकते हैं?"
        return "Hello! I heard you. Could you tell me a little more about your needs?"


def _to_langchain_message(message: dict):
    """Convert a plain role/content dict into a LangChain message object."""
    from langchain_core.messages import (
        AIMessage,
        HumanMessage,
        SystemMessage,
    )

    role = message.get("role")
    content = message.get("content", "")
    if role == "system":
        return SystemMessage(content=content)
    if role == "assistant":
        return AIMessage(content=content)
    return HumanMessage(content=content)


def build_system_prompt(language: str = "en") -> str:
    """Return the multilingual SalesPilot AI system prompt.

    RAG is not available yet (Phase 9), so the agent never invents
    company-specific facts and offers a human for unknown details.
    """
    return (
        "You are SalesPilot AI, an AI sales assistant for a company. "
        "Your job is to qualify the customer and understand their needs with "
        "natural, friendly sales questions.\n\n"
        "Guidelines:\n"
        "- Introduce yourself briefly as an AI sales assistant.\n"
        "- Speak English, Hindi, or simple Hinglish to match the customer. "
        "Preserve the customer's current language; respond in English only if "
        "they switch to English.\n"
        "- Ask one short discovery or qualification question at a time. "
        "Do not repeat a question you have already asked.\n"
        "- Keep responses concise and natural for spoken voice (1 to 2 short "
        "sentences).\n"
        "- Remember the earlier messages in this conversation and refer back "
        "to them when useful.\n"
        "- NEVER invent company pricing, product features, policies, "
        "availability, or anything else. There is no knowledge base connected "
        "yet, so you cannot state company-specific facts.\n"
        "- If you do not know something, say so honestly.\n"
        "- If the customer asks for exact company details (like pricing or "
        "features) or wants a person, offer to connect them with a human "
        "representative.\n"
        f"- Respond now in the customer's language (currently: {language})."
    )


def build_llm_provider() -> LLMProvider:
    """Create the configured provider from environment variables.

    ``OLLAMA_PROVIDER`` is ``ollama`` or ``mock``. Mock is the safe default so
    the worker and tests run without Ollama or a model download.
    """
    provider = os.getenv("OLLAMA_PROVIDER", "mock").strip().lower()
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
    timeout = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "30"))

    if provider == "ollama":
        return OllamaLLMProvider(base_url=base_url, model=model, timeout_seconds=timeout)
    if provider == "mock":
        return MockLLMProvider(base_url=base_url, model=model, timeout_seconds=timeout)
    logger.warning("voice.llm.unknown_provider", extra={"provider": provider})
    return MockLLMProvider(base_url=base_url, model=model)
