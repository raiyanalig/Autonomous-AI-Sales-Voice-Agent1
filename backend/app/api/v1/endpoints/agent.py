"""Agentic AI endpoint supporting multi-step function calling and CRM orchestration."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agent.agent_service import (
    AgentChatRequest,
    AgentChatResponse,
    AgentOrchestratorService,
    get_agent_service,
)
from app.core.config import settings
from app.database.dependencies import get_db
from app.intelligence.intelligence_service import (
    ConversationIntelligenceService,
    get_intelligence_service,
)
from app.memory.memory_service import MemoryService, get_memory_service
from app.rag.knowledge_service import KnowledgeService, get_knowledge_service
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/agent", tags=["Agentic AI"])


@router.post(
    "/chat",
    response_model=AgentChatResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
        status.HTTP_429_TOO_MANY_REQUESTS: {"model": ErrorResponse},
        status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
        status.HTTP_504_GATEWAY_TIMEOUT: {"model": ErrorResponse},
    },
    summary="Chat with the autonomous tool-calling SalesPilot AI agent",
    description=(
        "Executes memory retrieval, RAG retrieval, LLM tool calling (CRM, appointment "
        "scheduling, escalation), lead scoring, sentiment analysis, and optional summary."
    ),
)
def agent_chat(
    payload: AgentChatRequest,
    db: Session = Depends(get_db),
    agent_service: AgentOrchestratorService = Depends(get_agent_service),
    memory_service: MemoryService = Depends(get_memory_service),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service),
    intelligence_service: ConversationIntelligenceService = Depends(get_intelligence_service),
) -> AgentChatResponse:
    """Process a customer message using the full Module 7 agentic workflow."""
    if settings.ENVIRONMENT == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authentication is required in production before calling /agent/chat.",
        )

    return agent_service.run_agent_turn(
        db,
        payload=payload,
        memory_service=memory_service,
        knowledge_service=knowledge_service,
        intelligence_service=intelligence_service,
    )
