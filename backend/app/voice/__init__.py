"""Voice AI module: Speech-to-Text, Text-to-Speech, and Multilingual support."""

from app.voice.exceptions import (
    STTTranscriptionError,
    TTSSynthesisError,
    UnsupportedAudioFormatError,
    UnsupportedLanguageError,
    VoiceConfigurationError,
    VoiceServiceError,
)
from app.voice.languages import (
    SUPPORTED_LANGUAGES,
    detect_language_from_text,
    get_language_spec,
    normalize_language_code,
)
from app.voice.stt_service import STTService, get_stt_service
from app.voice.tts_service import TTSService, get_tts_service

__all__ = [
    "STTService",
    "STTTranscriptionError",
    "SUPPORTED_LANGUAGES",
    "TTSService",
    "TTSSynthesisError",
    "UnsupportedAudioFormatError",
    "UnsupportedLanguageError",
    "VoiceConfigurationError",
    "VoiceServiceError",
    "detect_language_from_text",
    "get_language_spec",
    "get_stt_service",
    "get_tts_service",
    "normalize_language_code",
]
