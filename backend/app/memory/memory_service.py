"""High-level contextual memory service coordinating consent, extraction, storage, and deletion."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.exceptions import LLMProviderError
from app.core.config import Settings, settings
from app.core.logging import logger
from app.memory.memory_extractor import MemoryExtractor
from app.memory.memory_repository import MemoryRepository
from app.memory.memory_retriever import MemoryRetriever
from app.memory.memory_validator import MemoryValidationError, MemoryValidator
from app.memory.schemas import (
    CustomerMemoryListResponse,
    MemoryDeletionResponse,
    MemoryExtractionResult,
    MemoryFactResponse,
    MemoryPreferenceResponse,
    MemoryPreferenceUpdate,
)
from app.models.audit_log import AuditLog
from app.models.conversation import Conversation
from app.models.enums import MemoryConsentStatus, MessageRole
from app.models.message import Message


class MemoryService:
    """Orchestrates customer memory preferences, extraction, versioning, and privacy."""

    def __init__(
        self,
        repository: Optional[MemoryRepository] = None,
        validator: Optional[MemoryValidator] = None,
        extractor: Optional[MemoryExtractor] = None,
        retriever: Optional[MemoryRetriever] = None,
        active_settings: Optional[Settings] = None,
    ) -> None:
        self._settings = active_settings or settings
        self.repository = repository or MemoryRepository()
        self.validator = validator or MemoryValidator(
            confidence_threshold=self._settings.MEMORY_CONFIDENCE_THRESHOLD
        )
        self.extractor = extractor or MemoryExtractor(active_settings=self._settings)
        self.retriever = retriever or MemoryRetriever(
            repository=self.repository,
            validator=self.validator,
            active_settings=self._settings,
        )

    def _require_customer(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
    ):
        try:
            return self.validator.ensure_customer_and_consent(
                db,
                tenant_id=tenant_id,
                customer_id=customer_id,
            )
        except MemoryValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(exc),
            ) from exc

    def get_customer_memories(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
    ) -> CustomerMemoryListResponse:
        """Return active, non-expired memories for a tenant-owned customer."""
        _customer, pref, is_allowed = self._require_customer(
            db,
            tenant_id=tenant_id,
            customer_id=customer_id,
        )
        consent_status = (
            pref.consent_status if pref is not None else MemoryConsentStatus.UNKNOWN
        )

        # When memory is disabled/denied, do not expose or recall stored facts.
        if not is_allowed:
            return CustomerMemoryListResponse(
                customer_id=customer_id,
                memory_enabled=False,
                consent_status=consent_status,
                count=0,
                memories=[],
            )

        facts = self.repository.get_active_facts(
            db,
            tenant_id=tenant_id,
            customer_id=customer_id,
        )
        return CustomerMemoryListResponse(
            customer_id=customer_id,
            memory_enabled=True,
            consent_status=consent_status,
            count=len(facts),
            memories=[MemoryFactResponse.model_validate(f) for f in facts],
        )

    def update_memory_preferences(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
        update: MemoryPreferenceUpdate,
    ) -> MemoryPreferenceResponse:
        """Update explicit consent and retention preferences for a customer."""
        self._require_customer(db, tenant_id=tenant_id, customer_id=customer_id)

        pref = self.repository.upsert_preference(
            db,
            tenant_id=tenant_id,
            customer_id=customer_id,
            memory_enabled=update.memory_enabled,
            consent_status=update.consent_status,
            retention_days=update.retention_days,
            updated_by=update.updated_by,
        )
        db.add(
            AuditLog(
                tenant_id=tenant_id,
                user_id=None,
                action="UPDATE_MEMORY_PREFERENCE",
                entity_type="customer",
                entity_id=customer_id,
                details={
                    "memory_enabled": pref.memory_enabled,
                    "consent_status": pref.consent_status.value,
                },
            )
        )
        db.commit()
        db.refresh(pref)
        return MemoryPreferenceResponse.model_validate(pref)

    def delete_customer_memories(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
    ) -> MemoryDeletionResponse:
        """Delete long-term customer memories while preserving conversation history."""
        self._require_customer(db, tenant_id=tenant_id, customer_id=customer_id)
        deleted_count = self.repository.delete_customer_memories(
            db,
            tenant_id=tenant_id,
            customer_id=customer_id,
        )
        db.add(
            AuditLog(
                tenant_id=tenant_id,
                user_id=None,
                action="DELETE_CUSTOMER_MEMORIES",
                entity_type="customer",
                entity_id=customer_id,
                details={"deleted_count": deleted_count},
            )
        )
        db.commit()
        return MemoryDeletionResponse(
            customer_id=customer_id,
            deleted_count=deleted_count,
            conversation_history_preserved=True,
            message=(
                f"Deleted {deleted_count} long-term memory record(s). "
                "Conversation and message history remains preserved."
            ),
        )

    def extract_and_store_from_conversation(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        raise_on_consent_denied: bool = True,
    ) -> MemoryExtractionResult:
        """Extract, validate, and store memories from a tenant-owned conversation."""
        conversation = db.scalar(
            select(Conversation).where(
                Conversation.tenant_id == tenant_id,
                Conversation.id == conversation_id,
            )
        )
        if conversation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found for the current tenant.",
            )

        if not self._settings.MEMORY_EXTRACTION_ENABLED:
            return MemoryExtractionResult(
                conversation_id=conversation.id,
                customer_id=conversation.customer_id,
                status="skipped_disabled",
                detail="Memory extraction is disabled by configuration.",
            )

        _customer, pref, is_allowed = self._require_customer(
            db,
            tenant_id=tenant_id,
            customer_id=conversation.customer_id,
        )
        if not is_allowed:
            if raise_on_consent_denied:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Customer memory is disabled or explicit consent has not been granted.",
                )
            return MemoryExtractionResult(
                conversation_id=conversation.id,
                customer_id=conversation.customer_id,
                status="skipped_consent",
                detail="Customer memory consent is not granted.",
            )

        messages = list(
            db.scalars(
                select(Message)
                .where(
                    Message.tenant_id == tenant_id,
                    Message.conversation_id == conversation.id,
                    Message.role.in_([MessageRole.USER, MessageRole.ASSISTANT]),
                )
                .order_by(Message.created_at.asc())
            ).all()
        )

        candidates, customer_messages = self.extractor.extract_from_messages(
            conversation_id=conversation.id,
            messages=messages,
        )
        valid_facts, rejected_reasons = self.validator.validate_candidates(
            candidates=candidates,
            conversation_id=conversation.id,
            customer_messages=customer_messages,
        )

        retention_days = (
            pref.retention_days
            if pref is not None and pref.retention_days is not None
            else self._settings.MEMORY_DEFAULT_RETENTION_DAYS
        )
        expires_at = datetime.now(timezone.utc) + timedelta(days=retention_days)

        saved_models = []
        superseded_count = 0
        for fact in valid_facts:
            stored, did_supersede = self.repository.upsert_fact(
                db,
                tenant_id=tenant_id,
                customer_id=conversation.customer_id,
                fact=fact,
                expires_at=expires_at,
            )
            saved_models.append(stored)
            if did_supersede:
                superseded_count += 1

        if saved_models:
            db.add(
                AuditLog(
                    tenant_id=tenant_id,
                    user_id=None,
                    action="EXTRACT_CUSTOMER_MEMORY",
                    entity_type="customer",
                    entity_id=conversation.customer_id,
                    details={
                        "conversation_id": str(conversation.id),
                        "saved_count": len(saved_models),
                        "superseded_count": superseded_count,
                        "keys": [m.memory_key for m in saved_models],
                    },
                )
            )

        db.commit()
        for model in saved_models:
            db.refresh(model)

        return MemoryExtractionResult(
            conversation_id=conversation.id,
            customer_id=conversation.customer_id,
            status="completed",
            saved_count=len(saved_models),
            superseded_count=superseded_count,
            rejected_count=len(rejected_reasons),
            memories=[MemoryFactResponse.model_validate(m) for m in saved_models],
            detail=(
                f"Rejected {len(rejected_reasons)} candidate(s) due to validation rules."
                if rejected_reasons
                else None
            ),
        )

    def safe_extract_on_conversation_end(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
    ) -> MemoryExtractionResult:
        """Checkpoint extraction that never breaks ordinary chat on LLM failure."""
        try:
            return self.extract_and_store_from_conversation(
                db,
                tenant_id=tenant_id,
                conversation_id=conversation_id,
                raise_on_consent_denied=False,
            )
        except (LLMProviderError, Exception) as exc:
            db.rollback()
            logger.error(
                "Checkpoint memory extraction failed safely | conv=%s | error=%s",
                conversation_id,
                type(exc).__name__,
            )
            return MemoryExtractionResult(
                conversation_id=conversation_id,
                customer_id=uuid.UUID(int=0),
                status="failed",
                detail="Memory extraction failed safely without interrupting conversation.",
            )


def get_memory_service() -> MemoryService:
    """FastAPI dependency factory returning a configured MemoryService."""
    return MemoryService()
