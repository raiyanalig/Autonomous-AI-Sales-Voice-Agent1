"""HTTP bridge from the voice agent to the API's RAG and memory services.

The agent talks to the FastAPI backend over HTTP (``httpx``) to retrieve
company knowledge and persist durable memory. Tenant isolation is enforced
entirely by the backend (PostgreSQL RLS + the bearer token's membership), so
this client cannot bypass organization boundaries.

When the API is not configured the agent falls back to no retrieval and an
in-memory store, preserving the Phase 8 offline/mock behaviour.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.conversation import MemoryStore, RetrievedDoc

logger = logging.getLogger("salespilot.knowledge.server")

_DEFAULT_TIMEOUT = 10.0
_MAX_RETRIEVED = 4


@dataclass
class ApiKnowledgeClient:
    """Retriever + memory store backed by the SalesPilot API."""

    base_url: str
    token: str
    customer_key: str
    top_k: int = _MAX_RETRIEVED

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
        }

    # ------------------------------------------------------------------ RAG
    async def retrieve(self, query: str) -> list[RetrievedDoc]:
        try:
            async with httpx.AsyncClient(timeout=_DEFAULT_TIMEOUT) as client:
                response = await client.post(
                    f"{self.base_url}/api/v1/knowledge/search",
                    headers=self._headers(),
                    json={"query": query, "top_k": self.top_k},
                )
                response.raise_for_status()
                payload = response.json()
        except Exception as exc:  # retrieval must never break the conversation
            logger.warning("voice.knowledge.retrieve_failed", extra={"error": str(exc)})
            return []
        documents = payload.get("items", []) if isinstance(payload, dict) else []
        return [
            RetrievedDoc(
                content=item.get("content", ""),
                source=item.get("source_filename", "company document"),
            )
            for item in documents
        ]

    # ---------------------------------------------------------------- memory
    async def load(self) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=_DEFAULT_TIMEOUT) as client:
                response = await client.get(
                    f"{self.base_url}/api/v1/conversation/memory/{self.customer_key}",
                    headers=self._headers(),
                )
                response.raise_for_status()
                return response.json()
        except Exception as exc:
            logger.warning("voice.memory.load_failed", extra={"error": str(exc)})
            return {"summary": "", "facts": {}, "language": "en", "present": False}

    async def save(
        self, *, summary: str, facts: dict[str, Any], language: str
    ) -> None:
        try:
            async with httpx.AsyncClient(timeout=_DEFAULT_TIMEOUT) as client:
                await client.post(
                    f"{self.base_url}/api/v1/conversation/memory/{self.customer_key}",
                    headers=self._headers(),
                    json={"summary": summary, "facts": facts, "language": language},
                )
        except Exception as exc:
            logger.warning("voice.memory.save_failed", extra={"error": str(exc)})


@dataclass
class InMemoryMemoryStore(MemoryStore):
    """Offline store used when the API is not configured (Phase 8 fallback)."""

    _summary: str = ""
    _facts: dict[str, Any] = field(default_factory=dict)
    _language: str = "en"

    async def load(self) -> dict[str, Any]:
        return {"summary": self._summary, "facts": self._facts, "language": self._language}

    async def save(
        self, *, summary: str, facts: dict[str, Any], language: str
    ) -> None:
        self._summary = summary
        self._facts = facts
        self._language = language


async def persist_call_transcript(transcript: str, language: str) -> None:
    """Best-effort durable persistence of a room transcript to the API.

    Lives beside the RAG/memory bridge and uses the same configuration so a
    single HTTP client + token talks to the backend. Requires
    ``RAG_API_BASE_URL``, ``RAG_API_TOKEN`` and ``RAG_LEAD_ID`` (the lead the
    call belongs to). Runs at the end of a call so the full conversation is
    stored in Postgres via ``/call-analysis``, not lost when the transient
    voice worker restarts.

    Never raises: a failed persistence only logs a warning, so it can never
    break an in-flight conversation.
    """
    base_url = os.getenv("RAG_API_BASE_URL", "").strip()
    token = os.getenv("RAG_API_TOKEN", "").strip()
    lead_id = os.getenv("RAG_LEAD_ID", "").strip()
    if not (base_url and token and lead_id):
        return
    text = (transcript or "").strip()
    if not text:
        return
    try:
        async with httpx.AsyncClient(timeout=_DEFAULT_TIMEOUT) as client:
            response = await client.post(
                f"{base_url.rstrip('/')}/api/v1/leads/{lead_id}/call-analysis",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/json",
                },
                json={"transcript": text, "language": language or "en"},
            )
            response.raise_for_status()
    except Exception as exc:  # persistence must never break the call
        logger.warning("voice.transcript.persist_failed", extra={"error": str(exc)})


def build_knowledge_context(customer_key: str | None = None) -> tuple[callable | None, object]:
    """Return ``(retriever, memory_store)`` wired from environment variables.

    If ``RAG_API_BASE_URL`` and ``RAG_API_TOKEN`` are set, an API-backed client
    is returned. Otherwise ``(None, InMemoryMemoryStore)`` preserves Phase 8.
    """
    base_url = os.getenv("RAG_API_BASE_URL", "").strip()
    token = os.getenv("RAG_API_TOKEN", "").strip()
    if base_url and token:
        client = ApiKnowledgeClient(
            base_url=base_url.rstrip("/"),
            token=token,
            customer_key=customer_key or os.getenv("RAG_CUSTOMER_KEY", "unknown-customer"),
        )
        return client.retrieve, client
    return None, InMemoryMemoryStore()
