"""Pydantic schemas for Speech-to-Text, Text-to-Speech, and Voice Agent turns."""

import uuid
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

from app.ai.schemas import ExecutedToolTrace
from app.intelligence.schemas import LeadQualificationResult, SentimentSummaryResponse
from app.models.enums import ConversationStatus
from app.rag.schemas import SourceReference
from app.schemas.crm import CallSummaryResponse


class TranscribeResponse(BaseModel):
    """Response returned by POST /api/v1/voice/transcribe."""

    text: str
    requested_language: str
    detected_language: str
    language_name: str
    provider: str
    model: str
    confidence: Optional[float] = None
    duration_seconds: Optional[float] = None
    is_mock: bool = False


class SynthesizeRequest(BaseModel):
    """Request payload for POST /api/v1/voice/synthesize."""

    text: str = Field(..., min_length=1, max_length=4000)
    language: str = Field(default="en")
    voice_id: Optional[str] = Field(default=None, max_length=128)
    stability: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    similarity_boost: Optional[float] = Field(default=None, ge=0.0, le=1.0)

    @field_validator("text")
    @classmethod
    def clean_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("text cannot be empty or whitespace-only.")
        return cleaned


class SynthesisResult(BaseModel):
    """Internal result holding synthesized audio bytes and delivery metadata."""

    audio_bytes: bytes
    content_type: str
    provider: str
    model_id: str
    voice_id: str
    language: str
    cache_hit: bool = False
    is_mock: bool = False


class LanguageOption(BaseModel):
    """Supported spoken language option exposed to UI."""

    code: str
    name: str
    native_label: str
    default_voice_id: str


class VoiceCatalogResponse(BaseModel):
    """Capabilities and supported languages reported by GET /api/v1/voice/voices."""

    stt_provider: str
    stt_configured: bool
    tts_provider: str
    tts_configured: bool
    supported_languages: List[LanguageOption]
    supported_audio_formats: List[str]


class VoiceTurnResponse(BaseModel):
    """End-to-end response from POST /api/v1/voice/turn."""

    conversation_id: uuid.UUID
    customer_id: uuid.UUID
    turn_id: Optional[str] = None
    deduplicated: bool = False
    transcript: str
    detected_language: str
    language_name: str
    response: str
    provider: str
    model: str
    stt_provider: str
    stt_is_mock: bool = False
    memory_used: bool = False
    sources: List[SourceReference] = Field(default_factory=list)
    executed_tools: List[ExecutedToolTrace] = Field(default_factory=list)
    lead_qualification: Optional[LeadQualificationResult] = None
    sentiment_analysis: Optional[SentimentSummaryResponse] = None
    escalated_to_human: bool = False
    conversation_status: ConversationStatus = ConversationStatus.ACTIVE
    call_summary: Optional[CallSummaryResponse] = None
    tts_status: str = "skipped"  # "ok" | "failed" | "skipped"
    tts_error: Optional[str] = None
    tts_provider: Optional[str] = None
    tts_cache_hit: Optional[bool] = None
    tts_is_mock: bool = False
    audio_content_type: Optional[str] = None
    audio_base64: Optional[str] = None
    is_mock: bool = False
