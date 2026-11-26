"""Pydantic request and response schemas for the conversational AI chat API."""

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.ai.schemas import DetectedIntent
from app.intelligence.schemas import LeadQualificationResult, SentimentSummaryResponse
from app.memory.schemas import MemoryExtractionResult
from app.models.enums import ConversationStatus, MessageRole
from app.rag.schemas import SourceReference


class ChatRequest(BaseModel):
    """Input payload for sending a customer message to the AI sales assistant."""

    conversation_id: Optional[uuid.UUID] = Field(
        default=None,
        examples=[None],
        description="Existing active conversation UUID, or null to start a new conversation.",
    )
    customer_id: Optional[uuid.UUID] = Field(
        default=None,
        description="Optional existing customer UUID belonging to the current tenant.",
    )
    message: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        examples=["I need CRM software for my company."],
        description="Customer message text (1-4000 non-whitespace characters).",
    )
    include_structured_output: bool = Field(
        default=True,
        description="When true, requests validated structured intent & escalation output.",
    )
    end_conversation: bool = Field(
        default=False,
        description="When true, marks the conversation COMPLETED and runs checkpoint memory extraction.",
    )

    @field_validator("message")
    @classmethod
    def normalize_message(cls, value: str) -> str:
        """Trim surrounding whitespace and reject blank-only messages."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("message cannot be empty or whitespace-only.")
        return cleaned


class ChatResponse(BaseModel):
    """Structured response returned by POST /api/v1/chat."""

    conversation_id: uuid.UUID = Field(..., description="Active conversation identifier.")
    customer_id: Optional[uuid.UUID] = Field(
        default=None,
        description="Resolved customer identifier for this conversation.",
    )
    response: str = Field(..., description="AI sales assistant response text.")
    provider: str = Field(..., examples=["gemini"], description="Configured LLM provider.")
    model: str = Field(..., examples=["gemini-2.5-flash"], description="Model identifier.")
    detected_intent: DetectedIntent = Field(
        default=DetectedIntent.UNKNOWN,
        description="Validated high-level conversational intent.",
    )
    requires_human_assistance: bool = Field(
        default=False,
        description="Whether human sales specialist follow-up is recommended.",
    )
    memory_used: bool = Field(
        default=False,
        description="True when consented long-term customer memory was injected.",
    )
    sources: List[SourceReference] = Field(
        default_factory=list,
        description="Company knowledge base source chunks used to ground the answer.",
    )
    lead_qualification: Optional[LeadQualificationResult] = Field(
        default=None,
        description="Rule-based lead score and classification updated from this conversation.",
    )
    sentiment_analysis: Optional[SentimentSummaryResponse] = Field(
        default=None,
        description="Structured sentiment, urgency, and human-handoff signal.",
    )
    is_mock: bool = Field(
        default=False,
        description="True only when explicitly running in offline development mock mode.",
    )


class ConversationCompleteResponse(BaseModel):
    """Response returned when ending a conversation and triggering memory extraction."""

    conversation_id: uuid.UUID
    status: ConversationStatus
    ended_at: datetime
    memory_extraction: Optional[MemoryExtractionResult] = None


class ChatMessageItem(BaseModel):
    """Single message record returned in conversation history responses."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: MessageRole
    content: str
    created_at: datetime


class ChatHistoryResponse(BaseModel):
    """Chronological conversation transcript scoped to the current tenant."""

    conversation_id: uuid.UUID
    status: ConversationStatus
    messages: List[ChatMessageItem]
