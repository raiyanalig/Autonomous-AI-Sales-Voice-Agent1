"""Voice AI endpoints: Speech-to-Text, Text-to-Speech, Voice Catalog, and Turn Orchestration."""

import base64
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.agent.agent_service import (
    AgentChatRequest,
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
from app.models.enums import ConversationChannel
from app.rag.knowledge_service import KnowledgeService, get_knowledge_service
from app.schemas.common import ErrorResponse
from app.voice.exceptions import VoiceServiceError
from app.voice.languages import SUPPORTED_LANGUAGES
from app.voice.schemas import (
    LanguageOption,
    SynthesizeRequest,
    TranscribeResponse,
    VoiceCatalogResponse,
    VoiceTurnResponse,
)
from app.voice.stt_service import SUPPORTED_AUDIO_EXTENSIONS, STTService, get_stt_service
from app.voice.tts_service import TTSService, get_tts_service

router = APIRouter(prefix="/voice", tags=["Voice AI (STT & TTS)"])


def _ensure_trusted_demo_context() -> None:
    if settings.ENVIRONMENT == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authentication is required in production before accessing voice endpoints.",
        )


@router.get(
    "/voices",
    response_model=VoiceCatalogResponse,
    status_code=status.HTTP_200_OK,
    summary="List supported spoken languages, voices, and audio formats",
)
def get_voice_capabilities() -> VoiceCatalogResponse:
    """Return active STT/TTS configuration status (never secrets) and supported languages."""
    _ensure_trusted_demo_context()
    tts_service = get_tts_service()
    stt_configured = (
        (settings.STT_PROVIDER == "deepgram" and bool(settings.DEEPGRAM_API_KEY))
        or (settings.STT_PROVIDER == "whisper" and bool(settings.OPENAI_API_KEY))
        or settings.STT_PROVIDER == "mock"
    )
    tts_configured = (
        (settings.TTS_PROVIDER == "elevenlabs" and bool(settings.ELEVENLABS_API_KEY))
        or settings.TTS_PROVIDER == "mock"
    )
    lang_options = [
        LanguageOption(
            code=spec.code,
            name=spec.name,
            native_label=spec.native_label,
            default_voice_id=tts_service.resolve_voice_id(
                language=spec.code,
                requested_voice_id=None,
            ),
        )
        for spec in SUPPORTED_LANGUAGES.values()
    ]
    return VoiceCatalogResponse(
        stt_provider=settings.STT_PROVIDER,
        stt_configured=stt_configured,
        tts_provider=settings.TTS_PROVIDER,
        tts_configured=tts_configured,
        supported_languages=lang_options,
        supported_audio_formats=sorted(SUPPORTED_AUDIO_EXTENSIONS),
    )


@router.post(
    "/transcribe",
    response_model=TranscribeResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse},
        status.HTTP_413_CONTENT_TOO_LARGE: {"model": ErrorResponse},
        status.HTTP_415_UNSUPPORTED_MEDIA_TYPE: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
        status.HTTP_429_TOO_MANY_REQUESTS: {"model": ErrorResponse},
        status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
        status.HTTP_504_GATEWAY_TIMEOUT: {"model": ErrorResponse},
    },
    summary="Transcribe customer speech audio into text",
)
async def transcribe_voice_audio(
    audio: UploadFile = File(...),
    language: str = Form("auto"),
    stt_service: STTService = Depends(get_stt_service),
) -> TranscribeResponse:
    """Validate audio upload and transcribe speech using Deepgram, Whisper, or explicit mock."""
    _ensure_trusted_demo_context()
    audio_bytes = await audio.read()
    return stt_service.transcribe_audio(
        audio_bytes=audio_bytes,
        filename=audio.filename,
        content_type=audio.content_type,
        language=language,
    )


@router.post(
    "/synthesize",
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
        status.HTTP_429_TOO_MANY_REQUESTS: {"model": ErrorResponse},
        status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
        status.HTTP_504_GATEWAY_TIMEOUT: {"model": ErrorResponse},
    },
    summary="Synthesize AI response text into playable speech audio",
)
def synthesize_voice_speech(
    payload: SynthesizeRequest,
    tts_service: TTSService = Depends(get_tts_service),
) -> Response:
    """Convert AI text into playable MP3/WAV audio using ElevenLabs (or dev mock) with caching."""
    _ensure_trusted_demo_context()
    result = tts_service.synthesize_speech(
        text=payload.text,
        language=payload.language,
        voice_id=payload.voice_id,
        stability=payload.stability,
        similarity_boost=payload.similarity_boost,
    )
    return Response(
        content=result.audio_bytes,
        media_type=result.content_type,
        headers={
            "X-TTS-Provider": result.provider,
            "X-TTS-Voice-ID": result.voice_id,
            "X-TTS-Cache": "HIT" if result.cache_hit else "MISS",
            "X-Voice-Mock": "true" if result.is_mock else "false",
        },
    )


@router.post(
    "/turn",
    response_model=VoiceTurnResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
        status.HTTP_415_UNSUPPORTED_MEDIA_TYPE: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
        status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
        status.HTTP_504_GATEWAY_TIMEOUT: {"model": ErrorResponse},
    },
    summary="Execute one turn-based Voice AI interaction (STT -> Agent -> CRM/RAG -> TTS)",
)
async def execute_voice_turn(
    audio: UploadFile = File(...),
    conversation_id: Optional[str] = Form(default=None),
    customer_id: Optional[str] = Form(default=None),
    language: str = Form(default="auto"),
    turn_id: Optional[str] = Form(default=None),
    voice_id: Optional[str] = Form(default=None),
    end_conversation: bool = Form(default=False),
    synthesize_audio: bool = Form(default=True),
    db: Session = Depends(get_db),
    stt_service: STTService = Depends(get_stt_service),
    tts_service: TTSService = Depends(get_tts_service),
    agent_service: AgentOrchestratorService = Depends(get_agent_service),
    memory_service: MemoryService = Depends(get_memory_service),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service),
    intelligence_service: ConversationIntelligenceService = Depends(get_intelligence_service),
) -> VoiceTurnResponse:
    """Turn-based voice orchestrator separating STT, Agent/LLM, and TTS failure stages."""
    _ensure_trusted_demo_context()

    parsed_conv_id = uuid.UUID(conversation_id) if conversation_id and conversation_id.strip() else None
    parsed_cust_id = uuid.UUID(customer_id) if customer_id and customer_id.strip() else None

    # 1. STT stage (failures propagate before mutating conversation or CRM)
    audio_bytes = await audio.read()
    stt_result = stt_service.transcribe_audio(
        audio_bytes=audio_bytes,
        filename=audio.filename,
        content_type=audio.content_type,
        language=language,
    )

    # Choose language: explicit non-auto override or STT detected language
    effective_lang = stt_result.detected_language if language.strip().lower() == "auto" else language

    # 2. Agentic AI stage (Memory, RAG, Tools, CRM, Lead Qualification, Sentiment, Summary)
    agent_req = AgentChatRequest(
        conversation_id=parsed_conv_id,
        customer_id=parsed_cust_id,
        message=stt_result.text,
        end_conversation=end_conversation,
        language=effective_lang,
        turn_id=turn_id,
        channel=ConversationChannel.VOICE,
    )
    agent_res = agent_service.run_agent_turn(
        db,
        payload=agent_req,
        memory_service=memory_service,
        knowledge_service=knowledge_service,
        intelligence_service=intelligence_service,
    )

    # 3. TTS stage (gracefully isolated: if TTS fails after CRM/agent commit, preserve text & tools)
    tts_status = "skipped"
    tts_error: Optional[str] = None
    tts_provider: Optional[str] = None
    tts_cache_hit: Optional[bool] = None
    tts_is_mock = False
    audio_content_type: Optional[str] = None
    audio_b64: Optional[str] = None

    if synthesize_audio:
        try:
            synth = tts_service.synthesize_speech(
                text=agent_res.response,
                language=agent_res.language,
                voice_id=voice_id,
            )
            tts_status = "ok"
            tts_provider = synth.provider
            tts_cache_hit = synth.cache_hit
            tts_is_mock = synth.is_mock
            audio_content_type = synth.content_type
            audio_b64 = base64.b64encode(synth.audio_bytes).decode("ascii")
        except VoiceServiceError as exc:
            tts_status = "failed"
            tts_error = exc.message
            tts_provider = exc.provider

    return VoiceTurnResponse(
        conversation_id=agent_res.conversation_id,
        customer_id=agent_res.customer_id,
        turn_id=turn_id,
        deduplicated=agent_res.deduplicated,
        transcript=stt_result.text,
        detected_language=agent_res.language,
        language_name=agent_res.language_name,
        response=agent_res.response,
        provider=agent_res.provider,
        model=agent_res.model,
        stt_provider=stt_result.provider,
        stt_is_mock=stt_result.is_mock,
        memory_used=agent_res.memory_used,
        sources=agent_res.sources,
        executed_tools=agent_res.executed_tools,
        lead_qualification=agent_res.lead_qualification,
        sentiment_analysis=agent_res.sentiment_analysis,
        escalated_to_human=agent_res.escalated_to_human,
        conversation_status=agent_res.conversation_status,
        call_summary=agent_res.call_summary,
        tts_status=tts_status,
        tts_error=tts_error,
        tts_provider=tts_provider,
        tts_cache_hit=tts_cache_hit,
        tts_is_mock=tts_is_mock,
        audio_content_type=audio_content_type,
        audio_base64=audio_b64,
        is_mock=bool(agent_res.is_mock or stt_result.is_mock or tts_is_mock),
    )
