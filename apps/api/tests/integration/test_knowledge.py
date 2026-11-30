"""Integration tests for Phase 9 knowledge base: vector search + tenant RLS.

Uses the deterministic mock embedding provider (no model download) and writes
uploaded files to a temporary directory. Retrieval proves the pgvector cosine
search and row-level security work against real PostgreSQL, and exercises the
durable conversation-memory store.
"""

from __future__ import annotations

import tempfile
from uuid import UUID

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.db.models.conversation_memory import ConversationMemory
from app.db.tenant import set_tenant_context
from app.services.conversation_memory import ConversationMemoryService
from app.services.document_storage import LocalDocumentStorage
from app.services.embeddings import DeterministicEmbeddingProvider
from app.services.knowledge_service import KnowledgeBaseService

pytestmark = pytest.mark.integration

# Lower the threshold so the non-semantic mock provider still exercises the
# vector-search path; the assertions are about isolation, not match quality.
_MOCK_ONLY = Settings(retrieval_min_score=-1.0, embeddings_provider="mock")


def _build_service(
    session: AsyncSession,
    storage: LocalDocumentStorage,
    embeddings: DeterministicEmbeddingProvider,
) -> KnowledgeBaseService:
    return KnowledgeBaseService(
        session,
        settings=_MOCK_ONLY,
        embedding_provider=embeddings,
        storage=storage,
    )


@pytest.fixture(name="knowledge")
async def knowledge_fixture(
    app_session_factory: async_sessionmaker[AsyncSession],
):
    """Return an upload/retrieve/delete helper bound to one tenant."""

    storage = LocalDocumentStorage(tempfile.mkdtemp(prefix="knowledge-test-"))
    embeddings = DeterministicEmbeddingProvider(dimensions=384)

    async def upload(org: UUID, filename: str, content: bytes):
        async with app_session_factory() as session, session.begin():
            await set_tenant_context(session, org)
            svc = _build_service(session, storage, embeddings)
            return await svc.upload(
                organization_id=org,
                filename=filename,
                content_type="text/plain",
                content=content,
            )

    async def retrieve(org: UUID, query: str):
        async with app_session_factory() as session, session.begin():
            await set_tenant_context(session, org)
            svc = _build_service(session, storage, embeddings)
            return await svc.retrieve(query)

    async def delete(org: UUID, document_id: UUID):
        async with app_session_factory() as session, session.begin():
            await set_tenant_context(session, org)
            svc = _build_service(session, storage, embeddings)
            await svc.delete_document(document_id)

    return {"upload": upload, "retrieve": retrieve, "delete": delete}


async def test_upload_stores_chunks_and_reaches_ready(knowledge, tenants) -> None:
    body = (
        b"SalesPilot Pro plan costs 49 dollars per month and includes unlimited "
        b"calls. The Enterprise plan is custom priced with dedicated onboarding."
    )
    doc = await knowledge["upload"](tenants.organization_a, "pricing.txt", body)
    assert doc.status.value == "ready"
    assert doc.chunk_count > 0


async def test_retrieval_is_isolated_by_tenant(knowledge, tenants) -> None:
    await knowledge["upload"](
        tenants.organization_a, "support.txt", b"Enterprise support is included with the Pro plan."
    )
    hits_a = await knowledge["retrieve"](tenants.organization_a, "pro plan support")
    hits_b = await knowledge["retrieve"](tenants.organization_b, "pro plan support")
    assert len(hits_a) > 0, "owner tenant must retrieve its own chunks"
    assert len(hits_b) == 0, "a different tenant must not see org A knowledge"


async def test_delete_removes_document_and_chunks(knowledge, tenants) -> None:
    doc = await knowledge["upload"](tenants.organization_a, "d.txt", b"some text here")
    await knowledge["delete"](tenants.organization_a, doc.id)
    hits = await knowledge["retrieve"](tenants.organization_a, "some text")
    assert len(hits) == 0, "deleting a document must remove its chunks"


async def test_durable_memory_round_trip(
    app_session_factory: async_sessionmaker[AsyncSession],
    tenants,
) -> None:
    org = tenants.organization_a
    async with app_session_factory() as session, session.begin():
        service = ConversationMemoryService(session)
        await service.save_durable(
            org,
            "customer-1",
            summary="Prefers email",
            facts={"plan": "pro"},
            language="en",
            retain=False,
            ttl_days=7,
        )
    async with app_session_factory() as session, session.begin():
        service = ConversationMemoryService(session)
        loaded = await service.load_durable(org, "customer-1")
    assert loaded["present"] is True
    assert loaded["summary"] == "Prefers email"
    assert loaded["facts"] == {"plan": "pro"}
    assert loaded["language"] == "en"

    # Cleanup so the retained/non-retained row does not leak into later runs.
    async with app_session_factory() as session, session.begin():
        await session.execute(
            ConversationMemory.__table__.delete().where(
                ConversationMemory.customer_key == "customer-1"
            )
        )
