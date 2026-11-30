"""Durable conversation memory endpoints (Phase 9).

Store and load per-customer memory scoped to the active organization. The
service handles both Redis short-term context and PostgreSQL durable summaries;
this route exposes the durable layer for the voice agent and the UI.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps.organization import OrganizationContext, require_permission
from app.api.v1.schemas.memory import MemoryLoadResponse, MemorySaveRequest
from app.core.permissions import Permission
from app.db.session import get_db_session
from app.services.conversation_memory import ConversationMemoryService

router = APIRouter(prefix="/conversation/memory", tags=["conversation-memory"])


@router.get(
    "/{customer_key}",
    response_model=MemoryLoadResponse,
    summary="Load durable memory for a customer",
)
async def load_memory(
    customer_key: str,
    context: OrganizationContext = Depends(require_permission(Permission.KNOWLEDGE_READ)),
    session=Depends(get_db_session),
) -> MemoryLoadResponse:
    memory = await ConversationMemoryService(session).load_durable(
        context.organization.id, customer_key
    )
    return MemoryLoadResponse(**memory)


@router.post(
    "/{customer_key}",
    status_code=204,
    summary="Persist durable memory for a customer",
)
async def save_memory(
    customer_key: str,
    request: MemorySaveRequest | None = None,
    context: OrganizationContext = Depends(require_permission(Permission.KNOWLEDGE_MANAGE)),
    session=Depends(get_db_session),
) -> None:
    service = ConversationMemoryService(session)
    payload = request or MemorySaveRequest()
    await service.save_durable(
        context.organization.id,
        customer_key,
        summary=payload.summary,
        facts=payload.facts,
        language=payload.language,
        retain=payload.retain,
        ttl_days=payload.ttl_days,
    )
