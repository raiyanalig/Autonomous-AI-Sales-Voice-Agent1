"""Phase 9 tests: RAG retrieval + durable memory wiring in the conversation graph.

These run entirely offline: the LLM is mocked and the retriever/memory are
lightweight fakes. They verify that retrieved knowledge is grounded as
untrusted context, that sources are surfaced, and that durable memory is loaded
before and saved after each turn.
"""

from __future__ import annotations

import asyncio

from app.conversation import ConversationGraph, RetrievedDoc
from app.knowledge import (
    ApiKnowledgeClient,
    InMemoryMemoryStore,
    build_knowledge_context,
    persist_call_transcript,
)
from app.llm import MockLLMProvider


def run(coro):
    return asyncio.run(coro)


class _FakeRetriever:
    def __init__(self, documents: list[RetrievedDoc]) -> None:
        self.documents = documents
        self.calls: list[str] = []

    async def __call__(self, query: str) -> list[RetrievedDoc]:
        self.calls.append(query)
        return self.documents


class _RecordingMemory:
    """Durable memory store that records what it loads and saves."""

    def __init__(self) -> None:
        self.loaded = 0
        self.saved: list[dict] = []
        self._summary = ""

    async def load(self) -> dict:
        self.loaded += 1
        return {"summary": self._summary, "facts": {}, "language": "en"}

    async def save(self, *, summary, facts, language) -> None:  # noqa: ANN002, ANN003
        self._summary = summary
        self.saved.append({"summary": summary, "facts": facts, "language": language})


def test_retrieved_sources_are_surfaced() -> None:
    retriever = _FakeRetriever(
        [RetrievedDoc(content="Full refund within 30 days.", source="policy.pdf")]
    )
    llm = MockLLMProvider()
    graph = ConversationGraph(llm, language="en", retriever=retriever)

    result = run(graph.run_turn("What is the refund policy?", "en", thread_id="room-rag"))

    assert retriever.calls == ["What is the refund policy?"]
    assert result["sources"] == [
        {"source": "policy.pdf", "content": "Full refund within 30 days."}
    ]
    # The retrieved content appeared in the provider's system messages.
    rendered = " ".join(m["content"] for m in llm.calls[-1][0])
    assert "policy.pdf" in rendered


def test_no_retrieval_without_documents() -> None:
    retriever = _FakeRetriever([])
    llm = MockLLMProvider()
    graph = ConversationGraph(llm, language="en", retriever=retriever)

    result = run(graph.run_turn("Hello", "en", thread_id="room-nodocs"))
    assert retriever.calls == ["Hello"]
    assert result["sources"] == []


def test_durable_memory_loaded_and_saved() -> None:
    memory = _RecordingMemory()
    llm = MockLLMProvider()
    graph = ConversationGraph(llm, language="en", memory=memory)

    result = run(graph.run_turn("I own a bakery store.", "en", thread_id="room-mem"))

    assert memory.loaded == 1
    assert memory.saved, "memory must be persisted after the turn"
    assert memory.saved[0]["language"] == "en"
    assert "bakery" in memory.saved[0]["summary"]
    # The customer's requirement is recorded as a durable fact.
    assert memory.saved[0]["facts"]["last_requirement"] == "I own a bakery store."
    assert result["sources"] == []


def test_retriever_failure_degrades_to_no_sources() -> None:
    async def broken(query):  # noqa: ANN001
        raise RuntimeError("search backend down")

    llm = MockLLMProvider()
    graph = ConversationGraph(llm, language="en", retriever=broken)
    result = run(graph.run_turn("Pricing?", "en", thread_id="room-fail"))
    assert result["response"]  # still replies
    assert result["sources"] == []


def test_in_memory_store_round_trips() -> None:
    store = InMemoryMemoryStore()
    run(store.save(summary="prefers email", facts={"a": 1}, language="en"))
    loaded = run(store.load())
    assert loaded["summary"] == "prefers email"
    assert loaded["facts"] == {"a": 1}
    assert loaded["language"] == "en"


def test_build_knowledge_context_defaults_offline(monkeypatch) -> None:  # noqa: ANN001
    monkeypatch.delenv("RAG_API_BASE_URL", raising=False)
    monkeypatch.delenv("RAG_API_TOKEN", raising=False)
    retriever, memory = build_knowledge_context(customer_key="room-x")
    assert retriever is None
    assert isinstance(memory, InMemoryMemoryStore)


def test_build_knowledge_context_returns_api_client(monkeypatch) -> None:  # noqa: ANN001
    monkeypatch.setenv("RAG_API_BASE_URL", "http://127.0.0.1:8000")
    monkeypatch.setenv("RAG_API_TOKEN", "some-token")
    retriever, memory = build_knowledge_context(customer_key="room-y")
    assert retriever is not None
    assert isinstance(memory, ApiKnowledgeClient)
    assert memory.customer_key == "room-y"


class _FakeAsyncClient:
    """Records POSTs without doing any network I/O."""

    def __init__(self, **kwargs) -> None:  # noqa: ANN003
        self.posts: list[tuple[str, dict]] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc) -> None:  # noqa: ANN002
        return None

    async def post(self, url, **kwargs) -> object:  # noqa: ANN003
        self.posts.append((url, kwargs))
        return type("_R", (), {"raise_for_status": lambda self: None})()


def test_persist_call_transcript_noops_without_config(monkeypatch) -> None:  # noqa: ANN001
    monkeypatch.delenv("RAG_API_BASE_URL", raising=False)
    monkeypatch.delenv("RAG_API_TOKEN", raising=False)
    monkeypatch.delenv("RAG_LEAD_ID", raising=False)
    run(persist_call_transcript("hi there", "en"))  # must not raise


def test_persist_call_transcript_posts_to_api(monkeypatch) -> None:  # noqa: ANN001
    monkeypatch.setenv("RAG_API_BASE_URL", "http://127.0.0.1:8000/")
    monkeypatch.setenv("RAG_API_TOKEN", "tok")
    monkeypatch.setenv("RAG_LEAD_ID", "lead-1")
    import app.knowledge as knowledge_mod

    fake = _FakeAsyncClient()
    monkeypatch.setattr(knowledge_mod.httpx, "AsyncClient", lambda **kw: fake)
    run(knowledge_mod.persist_call_transcript("We need this soon", "en"))

    assert len(fake.posts) == 1
    url, kwargs = fake.posts[0]
    assert url == "http://127.0.0.1:8000/api/v1/leads/lead-1/call-analysis"
    assert kwargs["json"] == {"transcript": "We need this soon", "language": "en"}
    assert kwargs["headers"]["Authorization"] == "Bearer tok"
