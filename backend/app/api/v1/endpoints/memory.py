"""Versioned API endpoints for customer long-term memory, consent, and extraction."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.dependencies import get_db
from app.memory.memory_service import MemoryService, get_memory_service
from app.memory.schemas import (
    CustomerMemoryListResponse,
    MemoryDeletionResponse,
    MemoryExtractionResult,
    MemoryPreferenceResponse,
    MemoryPreferenceUpdate,
)
from app.schemas.chat import ConversationCompleteResponse
from app.schemas.common import ErrorResponse
from app.services.chat_service import complete_conversation
from app.services.customer_service import get_or_create_demo_tenant

router = APIRouter(tags=["Contextual Memory"])


def _ensure_trusted_demo_context() -> None:
    """Block unauthenticated demo tenant access in production environments."""
    if settings.ENVIRONMENT == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authentication is required in production before accessing customer memory.",
        )


@router.get(
    "/customers/{customer_id}/memory",
    response_model=CustomerMemoryListResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Customer not found for the current tenant.",
        }
    },
    summary="Retrieve active customer memories",
    description=(
        "Returns active, non-expired long-term business memories for a tenant-owned "
        "customer when memory consent is granted."
    ),
)
def get_customer_memory(
    customer_id: uuid.UUID,
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> CustomerMemoryListResponse:
    """Return active memories scoped to the current tenant and customer."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    return memory_service.get_customer_memories(
        db,
        tenant_id=demo_tenant.id,
        customer_id=customer_id,
    )


@router.patch(
    "/customers/{customer_id}/memory-preferences",
    response_model=MemoryPreferenceResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Customer not found for the current tenant.",
        }
    },
    summary="Update customer memory consent and retention preferences",
    description=(
        "Updates explicit memory opt-in/opt-out and optional retention days for a "
        "tenant-owned customer."
    ),
)
def update_customer_memory_preferences(
    customer_id: uuid.UUID,
    payload: MemoryPreferenceUpdate,
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> MemoryPreferenceResponse:
    """Update explicit memory preferences for a customer."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    return memory_service.update_memory_preferences(
        db,
        tenant_id=demo_tenant.id,
        customer_id=customer_id,
        update=payload,
    )


@router.delete(
    "/customers/{customer_id}/memory",
    response_model=MemoryDeletionResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Customer not found for the current tenant.",
        }
    },
    summary="Delete long-term customer memories",
    description=(
        "Deletes/redacts long-term customer memories per retention policy while "
        "preserving underlying conversation and message history."
    ),
)
def delete_customer_memory(
    customer_id: uuid.UUID,
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> MemoryDeletionResponse:
    """Delete long-term customer memories without removing conversation history."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    return memory_service.delete_customer_memories(
        db,
        tenant_id=demo_tenant.id,
        customer_id=customer_id,
    )


@router.post(
    "/conversations/{conversation_id}/memory/extract",
    response_model=MemoryExtractionResult,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Conversation not found for the current tenant.",
        },
        status.HTTP_409_CONFLICT: {
            "model": ErrorResponse,
            "description": "Customer memory consent is disabled or not granted.",
        },
    },
    summary="Extract and store memories from a conversation",
    description=(
        "Runs structured LLM memory extraction, validation, and versioned storage "
        "for an eligible tenant-owned conversation."
    ),
)
def extract_conversation_memories(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> MemoryExtractionResult:
    """Explicitly extract and store validated facts from a conversation."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    return memory_service.extract_and_store_from_conversation(
        db,
        tenant_id=demo_tenant.id,
        conversation_id=conversation_id,
        raise_on_consent_denied=True,
    )


@router.post(
    "/conversations/{conversation_id}/complete",
    response_model=ConversationCompleteResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Conversation not found for the current tenant.",
        }
    },
    summary="Complete a conversation and run checkpoint memory extraction",
    description=(
        "Marks an active conversation COMPLETED and triggers safe checkpoint memory "
        "extraction when customer consent is granted."
    ),
)
def complete_customer_conversation(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> ConversationCompleteResponse:
    """Complete a conversation and safely checkpoint extracted memories."""
    _ensure_trusted_demo_context()
    return complete_conversation(
        db,
        conversation_id=conversation_id,
        memory_service=memory_service,
    )
