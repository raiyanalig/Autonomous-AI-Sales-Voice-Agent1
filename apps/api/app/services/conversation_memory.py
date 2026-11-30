"""Contextual conversation memory (Phase 9).

Two layers, both scoped by organization and customer:

* Short-term: recent turn messages in Redis with a TTL (ephemeral session
  context). Key names include the organization id so one customer's activity in
  one org can never collide with another org's.
* Durable: a PostgreSQL summary plus structured facts
  (``conversation_memories`` table) protected by RLS. Expired, non-retained
  rows are treated as absent so retention is honored at the storage boundary.

The redis client and Postgres session are injected so tests can use mocks.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from redis.asyncio import Redis as AsyncRedis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import get_redis_client
from app.db.models.conversation_memory import ConversationMemory
from app.db.tenant import set_tenant_context

logger = logging.getLogger("salespilot.memory")

SHORT_TERM_TTL_SECONDS = 30 * 60  # 30 minutes of live session context
SHORT_TERM_MAX_MESSAGES = 40


class MemoryKey:
    """Build namespaced, org-scoped memory keys."""

    @staticmethod
    def recent(organization_id: UUID, customer_key: str) -> str:
        return f"salespilot:mem:{organization_id}:{customer_key}:recent"


class ConversationMemoryService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        redis: AsyncRedis | None = None,
    ) -> None:
        self._session = session
        self._redis = redis

    def _client(self) -> AsyncRedis:
        if self._redis is not None:
            return self._redis
        return get_redis_client()

    # ------------------------------------------------------------ short-term
    async def add_message(
        self, organization_id: UUID, customer_key: str, role: str, content: str
    ) -> None:
        client = self._client()
        key = MemoryKey.recent(organization_id, customer_key)
        entry = {"role": role, "content": content}
        try:
            messages = await self.get_recent(organization_id, customer_key)
            messages.append(entry)
            if len(messages) > SHORT_TERM_MAX_MESSAGES:
                messages = messages[-SHORT_TERM_MAX_MESSAGES:]
            await client.set(key, json.dumps(messages), ex=SHORT_TERM_TTL_SECONDS)
        except Exception as exc:  # memory must never block the conversation
            logger.warning("voice.memory.redis_failed", extra={"error": str(exc)})

    async def get_recent(self, organization_id: UUID, customer_key: str) -> list[dict[str, str]]:
        client = self._client()
        key = MemoryKey.recent(organization_id, customer_key)
        try:
            raw = await client.get(key)
        except Exception as exc:
            logger.warning("voice.memory.redis_read_failed", extra={"error": str(exc)})
            return []
        if not raw:
            return []
        try:
            data = json.loads(raw)
            return data if isinstance(data, list) else []
        except (ValueError, TypeError):
            return []

    async def clear_recent(self, organization_id: UUID, customer_key: str) -> None:
        client = self._client()
        try:
            await client.delete(MemoryKey.recent(organization_id, customer_key))
        except Exception as exc:
            logger.warning("voice.memory.redis_clear_failed", extra={"error": str(exc)})

    # -------------------------------------------------------------- durable
    async def load_durable(self, organization_id: UUID, customer_key: str) -> dict[str, Any]:
        """Return the durable memory, ignoring expired, non-retained rows."""
        await set_tenant_context(self._session, organization_id)
        result = await self._session.execute(
            select(ConversationMemory).where(ConversationMemory.customer_key == customer_key)
        )
        record = result.scalar_one_or_none()
        if record is None or self._expired(record):
            return {"summary": "", "facts": {}, "language": "en", "present": False}
        return {
            "summary": record.summary,
            "facts": record.facts or {},
            "language": record.language,
            "present": True,
        }

    async def save_durable(
        self,
        organization_id: UUID,
        customer_key: str,
        *,
        summary: str,
        facts: dict[str, Any] | None,
        language: str,
        retain: bool,
        ttl_days: int | None = None,
    ) -> None:
        await set_tenant_context(self._session, organization_id)
        result = await self._session.execute(
            select(ConversationMemory).where(ConversationMemory.customer_key == customer_key)
        )
        record = result.scalar_one_or_none()
        expiry = None
        if retain is False and ttl_days:
            expiry = datetime.now(UTC) + timedelta(days=ttl_days)
        if record is None:
            record = ConversationMemory(
                organization_id=organization_id,
                customer_key=customer_key,
                language=language,
                summary=summary,
                facts=facts,
                expires_at=expiry,
                _retained=retain,
            )
            self._session.add(record)
        else:
            record.summary = summary or record.summary
            record.facts = facts if facts is not None else record.facts
            record.language = language or record.language
            record.expires_at = expiry
            record._retained = retain
        await self._session.flush()

    @staticmethod
    def _expired(record: ConversationMemory) -> bool:
        if record._retained:
            return False
        if record.expires_at is None:
            return False
        return record.expires_at <= datetime.now(UTC)
