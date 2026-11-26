"""Conversation management and retry-safe persistence with contextual memory."""

from datetime import datetime, timezone
import uuid
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.llm_service import LLMService
from app.ai.schemas import LLMMessage
from app.core.config import settings
from app.core.logging import logger
from app.intelligence.intelligence_service import ConversationIntelligenceService
from app.intelligence.schemas import LeadQualificationResult, SentimentSummaryResponse
from app.memory.memory_service import MemoryService
from app.models.conversation import Conversation
from app.models.customer import Customer
from app.models.enums import ConversationChannel, ConversationStatus, MessageRole
from app.models.message import Message
from app.rag.knowledge_service import KnowledgeService
from app.rag.schemas import SourceReference
from app.schemas.chat import (
    ChatHistoryResponse,
    ChatMessageItem,
    ChatRequest,
    ChatResponse,
    ConversationCompleteResponse,
)
from app.services import summary_service
from app.services.customer_service import (
    get_customer_by_id_for_tenant,
    get_or_create_demo_tenant,
)

DEMO_CHAT_VISITOR_EMAIL = "web-visitor@demo-salespilot.example"
DEMO_CHAT_VISITOR_NAME = "Demo Web Visitor"


def _resolve_chat_customer(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    customer_id: Optional[uuid.UUID],
) -> Customer:
    """Resolve a customer strictly within `tenant_id`, or use the demo web visitor."""
    if customer_id is not None:
        customer = get_customer_by_id_for_tenant(
            db,
            tenant_id=tenant_id,
            customer_id=customer_id,
        )
        if customer is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Customer not found for the current tenant.",
            )
        return customer

    visitor = db.scalar(
        select(Customer).where(
            Customer.tenant_id == tenant_id,
            Customer.email == DEMO_CHAT_VISITOR_EMAIL,
        )
    )
    if visitor is None:
        visitor = Customer(
            tenant_id=tenant_id,
            full_name=DEMO_CHAT_VISITOR_NAME,
            email=DEMO_CHAT_VISITOR_EMAIL,
            source="web_chat",
        )
        db.add(visitor)
        db.commit()
        db.refresh(visitor)
    return visitor


def get_conversation_for_tenant(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    conversation_id: uuid.UUID,
) -> Optional[Conversation]:
    """Fetch a conversation strictly scoped to `tenant_id`."""
    return db.scalar(
        select(Conversation).where(
            Conversation.tenant_id == tenant_id,
            Conversation.id == conversation_id,
        )
    )


def load_recent_messages(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    conversation_id: uuid.UUID,
    limit: int,
    exclude_message_id: Optional[uuid.UUID] = None,
) -> List[Message]:
    """Load the most recent `limit` messages in chronological order."""
    stmt = select(Message).where(
        Message.tenant_id == tenant_id,
        Message.conversation_id == conversation_id,
    )
    if exclude_message_id is not None:
        stmt = stmt.where(Message.id != exclude_message_id)

    recent_desc = list(
        db.scalars(stmt.order_by(Message.created_at.desc()).limit(limit)).all()
    )
    recent_desc.reverse()
    return recent_desc


def _to_llm_history(messages: List[Message]) -> List[LLMMessage]:
    """Convert persisted ORM Message rows into normalized LLMMessage turns."""
    history: List[LLMMessage] = []
    for msg in messages:
        if msg.role == MessageRole.USER:
            history.append(LLMMessage(role="user", content=msg.content))
        elif msg.role == MessageRole.ASSISTANT:
            history.append(LLMMessage(role="assistant", content=msg.content))
    return history


def process_chat_turn(
    db: Session,
    *,
    llm_service: LLMService,
    payload: ChatRequest,
    memory_service: Optional[MemoryService] = None,
    knowledge_service: Optional[KnowledgeService] = None,
    intelligence_service: Optional[ConversationIntelligenceService] = None,
) -> ChatResponse:
    """Handle one conversational turn with memory, RAG retrieval, qualification, and sentiment."""
    # Server-resolved demo tenant context (never trust client-supplied tenant_id).
    demo_tenant = get_or_create_demo_tenant(db)
    context_limit = settings.LLM_CONTEXT_MESSAGE_LIMIT

    if payload.conversation_id is None:
        customer = _resolve_chat_customer(
            db,
            tenant_id=demo_tenant.id,
            customer_id=payload.customer_id,
        )
        conversation = Conversation(
            tenant_id=demo_tenant.id,
            customer_id=customer.id,
            channel=ConversationChannel.WEB,
            status=ConversationStatus.ACTIVE,
        )
        db.add(conversation)
        db.flush()

        user_msg = Message(
            tenant_id=demo_tenant.id,
            conversation_id=conversation.id,
            role=MessageRole.USER,
            content=payload.message,
        )
        db.add(user_msg)
        # Commit user message before calling the LLM so it is preserved if the provider fails.
        db.commit()
        db.refresh(conversation)
        llm_history: List[LLMMessage] = []
    else:
        conversation = get_conversation_for_tenant(
            db,
            tenant_id=demo_tenant.id,
            conversation_id=payload.conversation_id,
        )
        if conversation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found for the current tenant.",
            )
        if conversation.status != ConversationStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Conversation is '{conversation.status.value}' and cannot accept new messages. "
                    "Please start a new conversation."
                ),
            )

        latest_msg = db.scalar(
            select(Message)
            .where(
                Message.tenant_id == demo_tenant.id,
                Message.conversation_id == conversation.id,
            )
            .order_by(Message.created_at.desc())
            .limit(1)
        )

        # Retry safety: if the last stored turn is already this identical unanswered USER message
        # (from a prior failed LLM attempt), reuse it instead of duplicating it.
        if (
            latest_msg is not None
            and latest_msg.role == MessageRole.USER
            and latest_msg.content == payload.message
        ):
            prior_messages = load_recent_messages(
                db,
                tenant_id=demo_tenant.id,
                conversation_id=conversation.id,
                limit=context_limit,
                exclude_message_id=latest_msg.id,
            )
            llm_history = _to_llm_history(prior_messages)
        else:
            prior_messages = load_recent_messages(
                db,
                tenant_id=demo_tenant.id,
                conversation_id=conversation.id,
                limit=context_limit,
            )
            user_msg = Message(
                tenant_id=demo_tenant.id,
                conversation_id=conversation.id,
                role=MessageRole.USER,
                content=payload.message,
            )
            db.add(user_msg)
            db.commit()
            llm_history = _to_llm_history(prior_messages)

    # Retrieve long-term customer memory safely (never breaks ordinary chat on failure).
    memory_context: Optional[str] = None
    if memory_service is not None:
        try:
            memory_context = memory_service.retriever.build_customer_memory_context(
                db,
                tenant_id=demo_tenant.id,
                customer_id=conversation.customer_id,
            )
        except Exception as exc:
            logger.error(
                "Memory retrieval failed safely | conv=%s | error=%s",
                conversation.id,
                type(exc).__name__,
            )
            memory_context = None

    # Retrieve relevant company knowledge chunks via RAG safely (short-circuits if no docs).
    rag_context: Optional[str] = None
    sources: List[SourceReference] = []
    if knowledge_service is not None:
        try:
            chunks = knowledge_service.retrieve_relevant_chunks(
                db,
                tenant_id=demo_tenant.id,
                query_text=payload.message,
            )
            rag_context, sources = knowledge_service.format_rag_context(chunks)
        except Exception as exc:
            logger.error(
                "RAG retrieval failed safely | conv=%s | error=%s",
                conversation.id,
                type(exc).__name__,
            )
            rag_context = None
            sources = []

    result = llm_service.generate_sales_reply(
        conversation_id=str(conversation.id),
        history=llm_history,
        user_message=payload.message,
        structured=payload.include_structured_output,
        memory_context=memory_context,
        rag_context=rag_context,
    )

    assistant_msg = Message(
        tenant_id=demo_tenant.id,
        conversation_id=conversation.id,
        role=MessageRole.ASSISTANT,
        content=result.response_text,
    )
    db.add(assistant_msg)
    if payload.end_conversation:
        conversation.status = ConversationStatus.COMPLETED
        conversation.ended_at = datetime.now(timezone.utc)
    db.commit()

    # Single-pass Lead Qualification + Sentiment Analysis (gracefully isolated on error)
    lead_qualification: Optional[LeadQualificationResult] = None
    sentiment_analysis: Optional[SentimentSummaryResponse] = None
    if intelligence_service is not None:
        try:
            all_messages = list(
                db.scalars(
                    select(Message)
                    .where(
                        Message.tenant_id == demo_tenant.id,
                        Message.conversation_id == conversation.id,
                        Message.role.in_([MessageRole.USER, MessageRole.ASSISTANT]),
                    )
                    .order_by(Message.created_at.asc())
                ).all()
            )
            lead_qualification, sentiment_analysis = intelligence_service.analyze_and_persist(
                db,
                tenant_id=demo_tenant.id,
                customer_id=conversation.customer_id,
                conversation_id=conversation.id,
                messages=all_messages,
            )
        except Exception as exc:
            db.rollback()
            logger.warning(
                "Conversation intelligence skipped safely | conv=%s | error=%s",
                conversation.id,
                type(exc).__name__,
            )

    if payload.end_conversation and memory_service is not None:
        memory_service.safe_extract_on_conversation_end(
            db,
            tenant_id=demo_tenant.id,
            conversation_id=conversation.id,
        )

    return ChatResponse(
        conversation_id=conversation.id,
        customer_id=conversation.customer_id,
        response=result.response_text,
        provider=result.provider,
        model=result.model,
        detected_intent=result.detected_intent,
        requires_human_assistance=result.requires_human_assistance,
        memory_used=bool(memory_context),
        sources=sources,
        lead_qualification=lead_qualification,
        sentiment_analysis=sentiment_analysis,
        is_mock=result.is_mock,
    )


def complete_conversation(
    db: Session,
    *,
    conversation_id: uuid.UUID,
    memory_service: Optional[MemoryService] = None,
) -> ConversationCompleteResponse:
    """Mark an active conversation as COMPLETED and trigger safe checkpoint extraction."""
    demo_tenant = get_or_create_demo_tenant(db)
    conversation = get_conversation_for_tenant(
        db,
        tenant_id=demo_tenant.id,
        conversation_id=conversation_id,
    )
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found for the current tenant.",
        )

    if conversation.status != ConversationStatus.COMPLETED:
        conversation.status = ConversationStatus.COMPLETED
        conversation.ended_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(conversation)

    extraction_result = None
    if memory_service is not None:
        extraction_result = memory_service.safe_extract_on_conversation_end(
            db,
            tenant_id=demo_tenant.id,
            conversation_id=conversation.id,
        )

    try:
        summary_service.generate_and_store_call_summary(
            db,
            tenant_id=demo_tenant.id,
            conversation_id=conversation.id,
        )
    except Exception as exc:
        logger.warning(
            "Call summary generation skipped on completion | conv=%s | err=%s",
            conversation.id,
            type(exc).__name__,
        )

    return ConversationCompleteResponse(
        conversation_id=conversation.id,
        status=conversation.status,
        ended_at=conversation.ended_at or datetime.now(timezone.utc),
        memory_extraction=extraction_result,
    )


def get_conversation_history(
    db: Session,
    *,
    conversation_id: uuid.UUID,
) -> ChatHistoryResponse:
    """Return full chronological messages for a tenant-owned conversation."""
    demo_tenant = get_or_create_demo_tenant(db)
    conversation = get_conversation_for_tenant(
        db,
        tenant_id=demo_tenant.id,
        conversation_id=conversation_id,
    )
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found for the current tenant.",
        )

    messages = list(
        db.scalars(
            select(Message)
            .where(
                Message.tenant_id == demo_tenant.id,
                Message.conversation_id == conversation.id,
            )
            .order_by(Message.created_at.asc())
        ).all()
    )

    return ChatHistoryResponse(
        conversation_id=conversation.id,
        status=conversation.status,
        messages=[ChatMessageItem.model_validate(m) for m in messages],
    )
