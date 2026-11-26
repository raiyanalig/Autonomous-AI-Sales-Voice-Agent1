"""End-to-end Agentic AI sales orchestrator integrating memory, RAG, scoring, tools, and summaries."""

from datetime import datetime, timezone
import uuid
from typing import List, Optional

from fastapi import HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.base import LLMProvider
from app.ai.exceptions import LLMProviderError
from app.ai.provider import get_llm_provider
from app.ai.schemas import ExecutedToolTrace, LLMGenerationConfig, LLMMessage
from app.agent.tool_executor import AgentToolExecutor
from app.core.config import Settings, settings
from app.core.logging import logger
from app.intelligence.intelligence_service import ConversationIntelligenceService
from app.intelligence.schemas import LeadQualificationResult, SentimentSummaryResponse
from app.memory.memory_service import MemoryService
from app.models.conversation import Conversation
from app.models.enums import ConversationChannel, ConversationStatus, MessageRole
from app.models.message import Message
from app.rag.knowledge_service import KnowledgeService
from app.rag.schemas import SourceReference
from app.schemas.crm import CallSummaryResponse
from app.services import summary_service
from app.services.chat_service import (
    _resolve_chat_customer,
    get_conversation_for_tenant,
    load_recent_messages,
)
from app.services.customer_service import get_or_create_demo_tenant
from app.voice.languages import (
    SUPPORTED_LANGUAGES,
    detect_language_from_text,
    normalize_language_code,
)

AGENT_SYSTEM_PROMPT = """You are SalesPilot AI, an autonomous, helpful AI sales agent with CRM and scheduling tools.

Core rules:
1. Be warm, concise, honest, and transparent that you are an AI assistant.
2. Answer product, pricing, and policy questions strictly from KNOWLEDGE BASE CONTEXT when provided. If unavailable, state so clearly.
3. Use CUSTOMER CONTEXT (long-term memory) when available without asking repeatedly for known facts.
4. Use your tools to inspect/update CRM records, check appointment availability, book/reschedule appointments, and escalate to a human.
5. NEVER book an appointment until you have checked availability AND the customer has explicitly confirmed the date and time (`customer_confirmed=true`).
6. NEVER claim an appointment was booked, a CRM record was updated, or an escalation occurred unless the corresponding tool returned `success: true`.
7. When escalating to a human, explain honestly that a human follow-up request has been logged in the CRM (never claim a live phone transfer occurred).
8. Follow the Language Directive strictly: support English (en), Hindi (hi), and Punjabi (pa), switch seamlessly if the customer switches language, and preserve all customer meaning accurately.
"""


class AgentChatRequest(BaseModel):
    """Input payload for POST /api/v1/agent/chat."""

    conversation_id: Optional[uuid.UUID] = None
    customer_id: Optional[uuid.UUID] = None
    message: str = Field(..., min_length=1, max_length=4000)
    end_conversation: bool = Field(default=False)
    language: str = Field(default="auto", max_length=32)
    turn_id: Optional[str] = Field(default=None, max_length=64)
    channel: ConversationChannel = Field(default=ConversationChannel.WEB)

    @field_validator("message")
    @classmethod
    def clean_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("message cannot be empty or whitespace-only.")
        return cleaned

    @field_validator("turn_id")
    @classmethod
    def clean_turn_id(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AgentChatResponse(BaseModel):
    """Comprehensive response returned by POST /api/v1/agent/chat."""

    conversation_id: uuid.UUID
    customer_id: uuid.UUID
    response: str
    provider: str
    model: str
    language: str = "en"
    language_name: str = "English"
    deduplicated: bool = False
    memory_used: bool = False
    sources: List[SourceReference] = Field(default_factory=list)
    executed_tools: List[ExecutedToolTrace] = Field(default_factory=list)
    lead_qualification: Optional[LeadQualificationResult] = None
    sentiment_analysis: Optional[SentimentSummaryResponse] = None
    escalated_to_human: bool = False
    conversation_status: ConversationStatus = ConversationStatus.ACTIVE
    call_summary: Optional[CallSummaryResponse] = None
    is_mock: bool = False


class AgentOrchestratorService:
    """Coordinates the full Module 7 workflow end-to-end."""

    def __init__(
        self,
        provider: Optional[LLMProvider] = None,
        active_settings: Optional[Settings] = None,
    ) -> None:
        self._settings = active_settings or settings
        self._provider = provider

    def _resolve_provider(self) -> LLMProvider:
        if self._provider is not None:
            return self._provider
        return get_llm_provider(self._settings)

    def run_agent_turn(
        self,
        db: Session,
        *,
        payload: AgentChatRequest,
        memory_service: Optional[MemoryService] = None,
        knowledge_service: Optional[KnowledgeService] = None,
        intelligence_service: Optional[ConversationIntelligenceService] = None,
    ) -> AgentChatResponse:
        """Execute full agent workflow: memory, RAG, qualification, sentiment, tools, and summary."""
        requested_lang = normalize_language_code(payload.language, allow_auto=True)
        demo_tenant = get_or_create_demo_tenant(db)
        context_limit = self._settings.LLM_CONTEXT_MESSAGE_LIMIT

        # 1. Resolve or create Conversation and persist USER message safely before LLM calls
        if payload.conversation_id is None:
            resolved_lang = (
                detect_language_from_text(payload.message) or "en"
                if requested_lang == "auto"
                else requested_lang
            )
            customer = _resolve_chat_customer(
                db,
                tenant_id=demo_tenant.id,
                customer_id=payload.customer_id,
            )
            conversation = Conversation(
                tenant_id=demo_tenant.id,
                customer_id=customer.id,
                channel=payload.channel,
                status=ConversationStatus.ACTIVE,
                language=resolved_lang,
            )
            db.add(conversation)
            db.flush()

            user_msg = Message(
                tenant_id=demo_tenant.id,
                conversation_id=conversation.id,
                role=MessageRole.USER,
                content=payload.message,
                client_turn_id=payload.turn_id,
            )
            db.add(user_msg)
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

            resolved_lang = (
                detect_language_from_text(payload.message) or conversation.language or "en"
                if requested_lang == "auto"
                else requested_lang
            )

            # Deduplicate identical retried turn_id so CRM tools/bookings never run twice
            if payload.turn_id:
                prior_assistant = db.scalar(
                    select(Message)
                    .where(
                        Message.tenant_id == demo_tenant.id,
                        Message.conversation_id == conversation.id,
                        Message.client_turn_id == payload.turn_id,
                        Message.role == MessageRole.ASSISTANT,
                    )
                    .limit(1)
                )
                if prior_assistant is not None:
                    existing_summary = None
                    try:
                        summary_model = summary_service.get_conversation_summary(
                            db,
                            tenant_id=demo_tenant.id,
                            conversation_id=conversation.id,
                        )
                        existing_summary = CallSummaryResponse.model_validate(summary_model)
                    except HTTPException:
                        existing_summary = None
                    spec = SUPPORTED_LANGUAGES[resolved_lang]
                    return AgentChatResponse(
                        conversation_id=conversation.id,
                        customer_id=conversation.customer_id,
                        response=prior_assistant.content,
                        provider=self._settings.LLM_PROVIDER,
                        model=self._settings.LLM_MODEL,
                        language=spec.code,
                        language_name=spec.name,
                        deduplicated=True,
                        memory_used=False,
                        sources=[],
                        executed_tools=[],
                        escalated_to_human=conversation.escalated_to_human,
                        conversation_status=conversation.status,
                        call_summary=existing_summary,
                        is_mock=self._settings.LLM_PROVIDER == "mock",
                    )

            if conversation.status != ConversationStatus.ACTIVE:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Conversation is '{conversation.status.value}' and cannot accept new messages."
                    ),
                )

            if conversation.language != resolved_lang:
                conversation.language = resolved_lang

            existing_user_turn = None
            if payload.turn_id:
                existing_user_turn = db.scalar(
                    select(Message)
                    .where(
                        Message.tenant_id == demo_tenant.id,
                        Message.conversation_id == conversation.id,
                        Message.client_turn_id == payload.turn_id,
                        Message.role == MessageRole.USER,
                    )
                    .limit(1)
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
            if existing_user_turn is not None:
                prior = load_recent_messages(
                    db,
                    tenant_id=demo_tenant.id,
                    conversation_id=conversation.id,
                    limit=context_limit,
                    exclude_message_id=existing_user_turn.id,
                )
                db.commit()
            elif (
                latest_msg is not None
                and latest_msg.role == MessageRole.USER
                and latest_msg.content == payload.message
            ):
                prior = load_recent_messages(
                    db,
                    tenant_id=demo_tenant.id,
                    conversation_id=conversation.id,
                    limit=context_limit,
                    exclude_message_id=latest_msg.id,
                )
                db.commit()
            else:
                prior = load_recent_messages(
                    db,
                    tenant_id=demo_tenant.id,
                    conversation_id=conversation.id,
                    limit=context_limit,
                )
                db.add(
                    Message(
                        tenant_id=demo_tenant.id,
                        conversation_id=conversation.id,
                        role=MessageRole.USER,
                        content=payload.message,
                        client_turn_id=payload.turn_id,
                    )
                )
                db.commit()
            llm_history = [
                LLMMessage(
                    role="user" if m.role == MessageRole.USER else "assistant",
                    content=m.content,
                )
                for m in prior
                if m.role in (MessageRole.USER, MessageRole.ASSISTANT)
            ]

        # 2. Customer Memory Retrieval
        memory_context: Optional[str] = None
        if memory_service is not None:
            try:
                memory_context = memory_service.retriever.build_customer_memory_context(
                    db,
                    tenant_id=demo_tenant.id,
                    customer_id=conversation.customer_id,
                )
            except Exception as exc:
                logger.warning("Agent memory retrieval skipped: %s", type(exc).__name__)

        # 3. RAG Knowledge Retrieval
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
                logger.warning("Agent RAG retrieval skipped: %s", type(exc).__name__)

        # 4. Assemble System Prompt + Language Directive
        lang_spec = SUPPORTED_LANGUAGES[resolved_lang]
        system_prompt = AGENT_SYSTEM_PROMPT
        system_prompt += (
            f"\nLanguage Directive: {lang_spec.name} ({lang_spec.code}). "
            f"{lang_spec.response_instruction}\n"
        )
        if memory_context:
            system_prompt += f"\n{memory_context}\n"
        if rag_context:
            system_prompt += f"\n{rag_context}\n"
        system_prompt += (
            f"\nTrusted Session Context: customer_id={conversation.customer_id}, "
            f"conversation_id={conversation.id}, channel={payload.channel.value}\n"
        )

        # 5. LLM Tool-Calling Loop
        tool_executor = AgentToolExecutor(
            db,
            tenant_id=demo_tenant.id,
            default_customer_id=conversation.customer_id,
            default_conversation_id=conversation.id,
        )
        gen_config = LLMGenerationConfig(
            model=self._settings.LLM_MODEL,
            temperature=self._settings.LLM_TEMPERATURE,
            max_output_tokens=self._settings.LLM_MAX_OUTPUT_TOKENS,
            timeout_seconds=self._settings.LLM_TIMEOUT_SECONDS,
        )
        try:
            provider = self._resolve_provider()
            agent_result = provider.generate_with_tools(
                system_prompt=system_prompt,
                history=llm_history,
                user_message=payload.message,
                tools=tool_executor.get_tool_definitions(),
                tool_executor=tool_executor.execute,
                config=gen_config,
                max_steps=self._settings.AGENT_MAX_TOOL_STEPS,
            )
        except LLMProviderError as exc:
            exc.conversation_id = exc.conversation_id or str(conversation.id)
            raise

        # 6. Persist Assistant Response
        db.add(
            Message(
                tenant_id=demo_tenant.id,
                conversation_id=conversation.id,
                role=MessageRole.ASSISTANT,
                content=agent_result.response_text,
                client_turn_id=payload.turn_id,
            )
        )
        db.commit()

        # 7. Lead Qualification & Sentiment Analysis (gracefully isolated)
        lead_qual: Optional[LeadQualificationResult] = None
        sentiment_res: Optional[SentimentSummaryResponse] = None
        if intelligence_service is not None:
            try:
                all_msgs = list(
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
                lead_qual, sentiment_res = intelligence_service.analyze_and_persist(
                    db,
                    tenant_id=demo_tenant.id,
                    customer_id=conversation.customer_id,
                    conversation_id=conversation.id,
                    messages=all_msgs,
                )
                # Auto-escalate if severe frustration/handoff detected and not already escalated
                db.refresh(conversation)
                if (
                    sentiment_res.human_handoff_required
                    and not conversation.escalated_to_human
                ):
                    summary_service.escalate_conversation_to_human(
                        db,
                        tenant_id=demo_tenant.id,
                        conversation_id=conversation.id,
                        reason="Automated handoff flag triggered by customer sentiment/request.",
                    )
            except Exception as exc:
                db.rollback()
                logger.warning("Agent intelligence step skipped: %s", type(exc).__name__)

        # 8. Complete Conversation, Memory Extraction & Call Summarisation if requested
        call_summary_resp: Optional[CallSummaryResponse] = None
        db.refresh(conversation)
        if payload.end_conversation:
            conversation.status = ConversationStatus.COMPLETED
            conversation.ended_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(conversation)

            if memory_service is not None:
                memory_service.safe_extract_on_conversation_end(
                    db,
                    tenant_id=demo_tenant.id,
                    conversation_id=conversation.id,
                )

            summary_model = summary_service.generate_and_store_call_summary(
                db,
                tenant_id=demo_tenant.id,
                conversation_id=conversation.id,
                llm_provider=self._provider,
            )
            call_summary_resp = CallSummaryResponse.model_validate(summary_model)

        db.refresh(conversation)
        return AgentChatResponse(
            conversation_id=conversation.id,
            customer_id=conversation.customer_id,
            response=agent_result.response_text,
            provider=agent_result.provider,
            model=agent_result.model,
            language=lang_spec.code,
            language_name=lang_spec.name,
            deduplicated=False,
            memory_used=bool(memory_context),
            sources=sources,
            executed_tools=agent_result.executed_tools,
            lead_qualification=lead_qual,
            sentiment_analysis=sentiment_res,
            escalated_to_human=conversation.escalated_to_human,
            conversation_status=conversation.status,
            call_summary=call_summary_resp,
            is_mock=agent_result.is_mock,
        )


def get_agent_service() -> AgentOrchestratorService:
    """FastAPI dependency factory for AgentOrchestratorService."""
    return AgentOrchestratorService()
