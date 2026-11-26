"""Controlled exceptions for STT, TTS, language validation, and voice orchestration."""

from typing import Optional

from fastapi import status


class VoiceServiceError(Exception):
    """Base exception for voice pipeline failures translated to structured HTTP JSON."""

    def __init__(
        self,
        message: str,
        *,
        error_code: str = "voice_service_error",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        stage: str = "voice",
        provider: Optional[str] = None,
        retryable: bool = False,
        conversation_id: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.stage = stage
        self.provider = provider
        self.retryable = retryable
        self.conversation_id = conversation_id


class UnsupportedAudioFormatError(VoiceServiceError):
    """Raised when uploaded audio is empty, oversized, or uses an unsupported codec."""

    def __init__(self, message: str, *, status_code: int = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE) -> None:
        super().__init__(
            message,
            error_code="unsupported_audio_format",
            status_code=status_code,
            stage="stt",
            retryable=False,
        )


class UnsupportedLanguageError(VoiceServiceError):
    """Raised when an unsupported conversation or voice language is requested."""

    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            error_code="unsupported_language",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            stage="language",
            retryable=False,
        )


class VoiceConfigurationError(VoiceServiceError):
    """Raised when STT or TTS credentials/settings are missing."""

    def __init__(self, message: str, *, stage: str, provider: str) -> None:
        super().__init__(
            message,
            error_code="voice_not_configured",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            stage=stage,
            provider=provider,
            retryable=False,
        )


class STTTranscriptionError(VoiceServiceError):
    """Raised when the STT provider fails, times out, or produces an empty transcript."""

    def __init__(
        self,
        message: str,
        *,
        error_code: str = "stt_error",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        provider: Optional[str] = None,
        retryable: bool = True,
    ) -> None:
        super().__init__(
            message,
            error_code=error_code,
            status_code=status_code,
            stage="stt",
            provider=provider,
            retryable=retryable,
        )


class TTSSynthesisError(VoiceServiceError):
    """Raised when the TTS provider fails or times out during speech synthesis."""

    def __init__(
        self,
        message: str,
        *,
        error_code: str = "tts_error",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        provider: Optional[str] = None,
        retryable: bool = True,
    ) -> None:
        super().__init__(
            message,
            error_code=error_code,
            status_code=status_code,
            stage="tts",
            provider=provider,
            retryable=retryable,
        )
