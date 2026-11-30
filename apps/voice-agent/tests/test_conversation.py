"""Phase 8 tests: LangGraph conversation workflow with a mocked LLM.

No model downloads, no Ollama connection and no kind-of speech models are
required to run these tests.
"""

from __future__ import annotations

import asyncio

import pytest
from app.conversation import ConversationGraph
from app.llm import (
    LLMError,
    MockLLMProvider,
    OllamaLLMProvider,
    build_llm_provider,
)


def run(coro):
    """Run a coroutine to completion (sync tests avoid pytest-asyncio)."""
    return asyncio.run(coro)


class BrokenLLM:
    """A provider that always fails, to exercise the safe fallback path."""

    async def complete(self, messages: list[dict], language: str) -> str:
        raise LLMError("model unreachable")


def test_english_turn_returns_english_reply() -> None:
    llm = MockLLMProvider()
    graph = ConversationGraph(llm, language="en")
    result = run(graph.run_turn("I need a new CRM for my store.", "en", thread_id="room-a"))

    assert result["response"].startswith("Hello!")
    assert result["language"] == "en"
    # The system prompt is sent as the first message to the provider.
    assert llm.calls[-1][0][0]["role"] == "system"


def test_hindi_turn_returns_hindi_reply() -> None:
    llm = MockLLMProvider()
    graph = ConversationGraph(llm, language="en")
    result = run(graph.run_turn("मुझे एक प्रोडक्ट चाहिए", "hi", thread_id="room-hi"))

    assert result["language"] == "hi"
    # The mock replies in Hindi when the session language is Hindi.
    assert "\u0928\u092e\u0938\u094d\u0924\u0947" in result["response"]  # नमस्ते


def test_language_switches_and_is_preserved() -> None:
    llm = MockLLMProvider()
    graph = ConversationGraph(llm, language="en")

    run(graph.run_turn("Hello", "en", thread_id="room-lang"))
    switched = run(graph.run_turn("नमस्ते", "hi", thread_id="room-lang"))
    assert switched["language"] == "hi"
    # An unknown detection keeps the preserved Hindi preference.
    kept = run(graph.run_turn("aur batao", "", thread_id="room-lang"))
    assert kept["language"] == "hi"


def test_conversation_context_is_preserved_across_turns() -> None:
    llm = MockLLMProvider()
    graph = ConversationGraph(llm, language="en")

    first = run(graph.run_turn("Hi, we sell shoes.", "en", thread_id="room-ctx"))
    second = run(graph.run_turn("Budget is high.", "en", thread_id="room-ctx"))

    # Turn 1 -> [user, assistant]; turn 2 -> [user, assistant, user, assistant].
    assert len(first["messages"]) == 2
    assert len(second["messages"]) == 4
    roles = [m["role"] for m in second["messages"]]
    assert roles == ["user", "assistant", "user", "assistant"]
    # The provider saw the earlier assistant reply in the history.
    assert second["messages"][1]["content"] == first["response"]
    assert len(llm.calls) == 2


def test_sessions_are_isolated() -> None:
    llm = MockLLMProvider()
    graph = ConversationGraph(llm, language="en")

    run(graph.run_turn("First session message", "en", thread_id="room-s1"))
    run(graph.run_turn("First session message two", "en", thread_id="room-s1"))
    other = run(graph.run_turn("A separate call", "en", thread_id="room-s2"))

    # Different thread -> fresh history independent of the other session.
    assert len(other["messages"]) == 2
    assert other["messages"][0]["content"] == "A separate call"


def test_llm_failure_uses_safe_fallback() -> None:
    graph = ConversationGraph(BrokenLLM(), language="en")
    result = run(graph.run_turn("What is your pricing?", "en", thread_id="room-fail"))

    assert "representative" in result["response"]
    assert len(result["messages"]) == 2  # user + fallback assistant reply


def test_empty_transcript_returns_no_reply() -> None:
    llm = MockLLMProvider()
    graph = ConversationGraph(llm, language="en")
    result = run(graph.run_turn("   ", "en", thread_id="room-empty"))

    assert result["response"] == ""
    assert llm.calls == []  # the provider was never called


def test_long_response_is_trimmed_for_voice() -> None:
    llm = MockLLMProvider()
    graph = ConversationGraph(
        llm,
        language="en",
        system_prompt="ignored",
    )
    # Bypass the graph pre-buffer to directly exercise the validator.
    from app.conversation import MAX_RESPONSE_CHARS

    assert MAX_RESPONSE_CHARS > 0
    validated = graph._validate_response(
        {"response": "x" * (MAX_RESPONSE_CHARS + 50), "language": "en"}
    )
    assert len(validated["response"]) <= MAX_RESPONSE_CHARS + 2


def test_build_llm_provider_defaults_to_mock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OLLAMA_PROVIDER", raising=False)
    provider = build_llm_provider()
    assert isinstance(provider, MockLLMProvider)


def test_build_llm_provider_selects_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OLLAMA_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5:3b")
    provider = build_llm_provider()
    assert isinstance(provider, OllamaLLMProvider)
    assert provider._base_url == "http://127.0.0.1:11434"
    assert provider._model == "qwen2.5:3b"
