"""Conversational AI chat endpoints backed by PostgreSQL and the configured LLM."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.ai.llm_service import LLMService, get_llm_service
from app.database.dependencies import get_db
from app.intelligence.intelligence_service import (
    ConversationIntelligenceService,
    get_intelligence_service,
)
from app.memory.memory_service import MemoryService, get_memory_service
from app.rag.knowledge_service import KnowledgeService, get_knowledge_service
from app.schemas.chat import ChatHistoryResponse, ChatRequest, ChatResponse
from app.schemas.common import ErrorResponse
from app.services.chat_service import get_conversation_history, process_chat_turn

router = APIRouter(prefix="/chat", tags=["Conversational AI"])


@router.post(
    "",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Conversation not found for the current tenant.",
        },
        status.HTTP_409_CONFLICT: {
            "model": ErrorResponse,
            "description": "Conversation is already completed or closed.",
        },
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "model": ErrorResponse,
            "description": "Invalid chat request payload.",
        },
        status.HTTP_429_TOO_MANY_REQUESTS: {
            "model": ErrorResponse,
            "description": "Upstream LLM rate limit exceeded.",
        },
        status.HTTP_502_BAD_GATEWAY: {
            "model": ErrorResponse,
            "description": "Upstream LLM provider error or malformed response.",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "LLM credentials or database connection not configured.",
        },
        status.HTTP_504_GATEWAY_TIMEOUT: {
            "model": ErrorResponse,
            "description": "Upstream LLM request timed out.",
        },
    },
    summary="Send a message to the SalesPilot AI assistant",
    description=(
        "Creates a new conversation or continues an existing active conversation, "
        "persisting user and assistant messages in PostgreSQL and calling the configured LLM."
    ),
)
def chat_with_sales_agent(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    llm_service: LLMService = Depends(get_llm_service),
    memory_service: MemoryService = Depends(get_memory_service),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service),
    intelligence_service: ConversationIntelligenceService = Depends(get_intelligence_service),
) -> ChatResponse:
    """Process a customer message and return the AI sales assistant response."""
    return process_chat_turn(
        db,
        llm_service=llm_service,
        payload=payload,
        memory_service=memory_service,
        knowledge_service=knowledge_service,
        intelligence_service=intelligence_service,
    )


@router.get(
    "/{conversation_id}/messages",
    response_model=ChatHistoryResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Conversation not found for the current tenant.",
        }
    },
    summary="Retrieve conversation message history",
    description="Returns chronological persisted messages for a tenant-owned conversation.",
)
def get_chat_messages(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ChatHistoryResponse:
    """Retrieve persisted messages for an existing conversation."""
    return get_conversation_history(db, conversation_id=conversation_id)
