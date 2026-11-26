"""Service functions for application health and readiness reporting."""

from app.core.config import settings
from app.core.logging import logger
from app.database.session import check_database_connection
from app.schemas.common import DependencyStatus
from app.schemas.health import HealthResponse, ReadinessResponse


def get_health_status() -> HealthResponse:
    """Build the liveness health payload (Module 1 & 2 compatible)."""
    logger.debug("Liveness health status requested for %s", settings.APP_NAME)
    return HealthResponse(
        status="healthy",
        application=settings.APP_NAME,
    )


def get_readiness_status() -> ReadinessResponse:
    """Report application readiness including live PostgreSQL status when configured."""
    logger.debug("Readiness status requested for %s", settings.APP_NAME)

    db_status, db_detail = check_database_connection()

    if settings.LLM_PROVIDER == "gemini" and settings.GEMINI_API_KEY:
        ai_status = "configured"
        ai_detail = f"Gemini provider configured with model '{settings.LLM_MODEL}'."
    elif settings.LLM_PROVIDER == "mock":
        ai_status = "mock_mode"
        ai_detail = "Development mock LLM mode enabled (not a real AI provider)."
    else:
        ai_status = "not_configured"
        ai_detail = "GEMINI_API_KEY is not set; set it in .env to enable conversational AI."

    if settings.STT_PROVIDER == "mock":
        stt_status = "mock_mode"
        stt_detail = "Development mock STT enabled (not a real speech provider)."
    elif (settings.STT_PROVIDER == "deepgram" and settings.DEEPGRAM_API_KEY) or (
        settings.STT_PROVIDER == "whisper" and settings.OPENAI_API_KEY
    ):
        stt_status = "configured"
        stt_detail = f"STT provider '{settings.STT_PROVIDER}' configured."
    else:
        stt_status = "not_configured"
        stt_detail = f"STT provider '{settings.STT_PROVIDER}' API key is not set."

    if settings.TTS_PROVIDER == "mock":
        tts_status = "mock_mode"
        tts_detail = "Development mock TTS (PCM WAV tone) enabled."
    elif settings.ELEVENLABS_API_KEY:
        tts_status = "configured"
        tts_detail = f"ElevenLabs TTS configured (model '{settings.ELEVENLABS_MODEL_ID}')."
    else:
        tts_status = "not_configured"
        tts_detail = "ELEVENLABS_API_KEY is not set."

    checks = {
        "configuration": DependencyStatus(
            status="ok",
            detail="Environment settings validated at startup.",
        ),
        "database": DependencyStatus(
            status=db_status,
            detail=db_detail,
        ),
        "ai_services": DependencyStatus(
            status=ai_status,
            detail=ai_detail,
        ),
        "voice_stt": DependencyStatus(
            status=stt_status,
            detail=stt_detail,
        ),
        "voice_tts": DependencyStatus(
            status=tts_status,
            detail=tts_detail,
        ),
    }

    overall_status = "degraded" if db_status == "unavailable" else "ready"

    return ReadinessResponse(
        status=overall_status,
        application=settings.APP_NAME,
        environment=settings.ENVIRONMENT,
        api_version=settings.API_VERSION,
        checks=checks,
    )
