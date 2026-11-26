"""Speech-to-Text providers (Deepgram, OpenAI Whisper, and Dev Mock) with audio validation."""

import json
from pathlib import Path
from typing import Any, Optional, Protocol

import httpx
from fastapi import status

from app.core.config import Settings, settings
from app.core.logging import logger
from app.voice.exceptions import (
    STTTranscriptionError,
    UnsupportedAudioFormatError,
    UnsupportedLanguageError,
    VoiceConfigurationError,
)
from app.voice.languages import (
    SUPPORTED_LANGUAGES,
    detect_language_from_text,
    get_language_spec,
    normalize_detected_language,
    normalize_language_code,
)
from app.voice.schemas import TranscribeResponse

SUPPORTED_AUDIO_MIME_TYPES = {
    "audio/webm": "webm",
    "video/webm": "webm",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/wave": "wav",
    "audio/vnd.wave": "wav",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/ogg": "ogg",
    "application/ogg": "ogg",
    "audio/mp4": "mp4",
    "audio/x-m4a": "m4a",
    "audio/m4a": "m4a",
    "audio/flac": "flac",
    "audio/x-flac": "flac",
}

SUPPORTED_AUDIO_EXTENSIONS = {".webm", ".wav", ".mp3", ".mpeg", ".ogg", ".mp4", ".m4a", ".flac"}


def validate_audio_upload(
    *,
    filename: Optional[str],
    content_type: Optional[str],
    audio_bytes: bytes,
    max_bytes: int,
) -> str:
    """Validate audio payload emptiness, byte limit, and supported audio format."""
    if not audio_bytes:
        raise UnsupportedAudioFormatError(
            "Uploaded audio file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if len(audio_bytes) > max_bytes:
        raise UnsupportedAudioFormatError(
            f"Uploaded audio exceeds maximum size of {max_bytes} bytes.",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        )

    base_mime = (content_type or "").split(";", 1)[0].strip().lower()
    ext = Path(filename or "").suffix.lower()

    if base_mime in SUPPORTED_AUDIO_MIME_TYPES:
        return base_mime
    if (not base_mime or base_mime == "application/octet-stream") and ext in SUPPORTED_AUDIO_EXTENSIONS:
        return f"audio/{ext.lstrip('.')}"

    # Fallback: inspect common audio container magic bytes when filename/MIME is generic
    if not base_mime or base_mime == "application/octet-stream":
        if len(audio_bytes) >= 12 and audio_bytes[:4] == b"RIFF" and audio_bytes[8:12] == b"WAVE":
            return "audio/wav"
        if audio_bytes[:4] == b"OggS":
            return "audio/ogg"
        if audio_bytes[:4] == b"fLaC":
            return "audio/flac"
        if audio_bytes[:3] == b"ID3" or (len(audio_bytes) >= 2 and audio_bytes[0] == 0xFF and (audio_bytes[1] & 0xE0) == 0xE0):
            return "audio/mpeg"
        if audio_bytes[:4] == b"\x1a\x45\xdf\xa3":
            return "audio/webm"

    raise UnsupportedAudioFormatError(
        f"Unsupported audio format (content_type='{base_mime or 'unknown'}', filename='{filename or ''}'). "
        f"Supported formats: {', '.join(sorted(SUPPORTED_AUDIO_EXTENSIONS))}."
    )


class STTProvider(Protocol):
    """Protocol implemented by concrete Speech-to-Text providers."""

    provider_name: str

    def transcribe(
        self,
        *,
        audio_bytes: bytes,
        mime_type: str,
        filename: str,
        requested_language: str,
    ) -> TranscribeResponse: ...


class DeepgramSTTProvider:
    """Deepgram REST prerecorded STT integration using httpx."""

    provider_name = "deepgram"
    ENDPOINT = "https://api.deepgram.com/v1/listen"

    def __init__(
        self,
        *,
        api_key: Optional[str],
        model: str = "nova-2",
        timeout_seconds: float = 30.0,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        if not api_key:
            raise VoiceConfigurationError(
                "DEEPGRAM_API_KEY is not configured. Set it in .env to enable Deepgram STT.",
                stage="stt",
                provider=self.provider_name,
            )
        self._api_key = api_key
        self._model = model
        self._timeout = timeout_seconds
        self._client = http_client

    def transcribe(
        self,
        *,
        audio_bytes: bytes,
        mime_type: str,
        filename: str,
        requested_language: str,
    ) -> TranscribeResponse:
        params: dict[str, Any] = {
            "model": self._model,
            "smart_format": "true",
            "punctuate": "true",
        }
        if requested_language == "auto":
            params["detect_language"] = "true"
        else:
            params["language"] = get_language_spec(requested_language).deepgram_code

        headers = {
            "Authorization": f"Token {self._api_key}",
            "Content-Type": mime_type,
        }

        try:
            if self._client is not None:
                resp = self._client.post(
                    self.ENDPOINT,
                    params=params,
                    headers=headers,
                    content=audio_bytes,
                    timeout=self._timeout,
                )
            else:
                with httpx.Client(timeout=self._timeout) as client:
                    resp = client.post(
                        self.ENDPOINT,
                        params=params,
                        headers=headers,
                        content=audio_bytes,
                    )
        except httpx.TimeoutException as exc:
            raise STTTranscriptionError(
                "Deepgram transcription timed out. Please retry.",
                error_code="stt_timeout",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                provider=self.provider_name,
                retryable=True,
            ) from exc
        except httpx.HTTPError as exc:
            raise STTTranscriptionError(
                "Failed to connect to Deepgram STT service.",
                error_code="stt_connection_error",
                status_code=status.HTTP_502_BAD_GATEWAY,
                provider=self.provider_name,
                retryable=True,
            ) from exc

        if resp.status_code in (401, 403):
            raise VoiceConfigurationError(
                "Deepgram rejected authentication credentials. Verify DEEPGRAM_API_KEY.",
                stage="stt",
                provider=self.provider_name,
            )
        if resp.status_code == 429:
            raise STTTranscriptionError(
                "Deepgram rate limit exceeded. Please retry shortly.",
                error_code="stt_rate_limit",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                provider=self.provider_name,
                retryable=True,
            )
        if resp.status_code >= 400:
            raise STTTranscriptionError(
                f"Deepgram STT failed with status {resp.status_code}.",
                error_code="stt_provider_error",
                status_code=status.HTTP_502_BAD_GATEWAY,
                provider=self.provider_name,
                retryable=resp.status_code >= 500,
            )

        try:
            payload = resp.json()
            channel = payload["results"]["channels"][0]
            alt = channel["alternatives"][0]
            transcript = (alt.get("transcript") or "").strip()
            confidence = alt.get("confidence")
            raw_detected = channel.get("detected_language")
            duration = payload.get("metadata", {}).get("duration")
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise STTTranscriptionError(
                "Deepgram returned a malformed transcription response.",
                error_code="stt_malformed_response",
                status_code=status.HTTP_502_BAD_GATEWAY,
                provider=self.provider_name,
                retryable=True,
            ) from exc

        if not transcript:
            raise STTTranscriptionError(
                "No clear speech was detected in the audio recording. Please speak clearly and try again.",
                error_code="stt_empty_transcript",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                provider=self.provider_name,
                retryable=False,
            )

        resolved_lang = self._resolve_detected_language(
            requested_language=requested_language,
            raw_detected=raw_detected,
            transcript=transcript,
        )
        spec = SUPPORTED_LANGUAGES[resolved_lang]
        return TranscribeResponse(
            text=transcript,
            requested_language=requested_language,
            detected_language=spec.code,
            language_name=spec.name,
            provider=self.provider_name,
            model=self._model,
            confidence=float(confidence) if confidence is not None else None,
            duration_seconds=float(duration) if duration is not None else None,
            is_mock=False,
        )

    @staticmethod
    def _resolve_detected_language(
        *,
        requested_language: str,
        raw_detected: Optional[str],
        transcript: str,
    ) -> str:
        if requested_language != "auto":
            return requested_language
        normalized = normalize_detected_language(raw_detected)
        if normalized is not None:
            return normalized
        if raw_detected:
            raise UnsupportedLanguageError(
                f"Detected spoken language '{raw_detected}' is outside supported languages (en, hi, pa)."
            )
        return detect_language_from_text(transcript) or "en"


class WhisperSTTProvider:
    """OpenAI Whisper STT integration using httpx multipart upload."""

    provider_name = "whisper"
    ENDPOINT = "https://api.openai.com/v1/audio/transcriptions"

    def __init__(
        self,
        *,
        api_key: Optional[str],
        model: str = "whisper-1",
        timeout_seconds: float = 30.0,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        if not api_key:
            raise VoiceConfigurationError(
                "OPENAI_API_KEY is not configured. Set it in .env to enable Whisper STT.",
                stage="stt",
                provider=self.provider_name,
            )
        self._api_key = api_key
        self._model = model
        self._timeout = timeout_seconds
        self._client = http_client

    def transcribe(
        self,
        *,
        audio_bytes: bytes,
        mime_type: str,
        filename: str,
        requested_language: str,
    ) -> TranscribeResponse:
        form_data: dict[str, str] = {
            "model": self._model,
            "response_format": "verbose_json",
        }
        if requested_language != "auto":
            form_data["language"] = get_language_spec(requested_language).whisper_code

        headers = {"Authorization": f"Bearer {self._api_key}"}
        files = {"file": (filename or "recording.webm", audio_bytes, mime_type)}

        try:
            if self._client is not None:
                resp = self._client.post(
                    self.ENDPOINT,
                    headers=headers,
                    data=form_data,
                    files=files,
                    timeout=self._timeout,
                )
            else:
                with httpx.Client(timeout=self._timeout) as client:
                    resp = client.post(
                        self.ENDPOINT,
                        headers=headers,
                        data=form_data,
                        files=files,
                    )
        except httpx.TimeoutException as exc:
            raise STTTranscriptionError(
                "Whisper transcription timed out. Please retry.",
                error_code="stt_timeout",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                provider=self.provider_name,
                retryable=True,
            ) from exc
        except httpx.HTTPError as exc:
            raise STTTranscriptionError(
                "Failed to connect to Whisper STT service.",
                error_code="stt_connection_error",
                status_code=status.HTTP_502_BAD_GATEWAY,
                provider=self.provider_name,
                retryable=True,
            ) from exc

        if resp.status_code in (401, 403):
            raise VoiceConfigurationError(
                "Whisper rejected authentication credentials. Verify OPENAI_API_KEY.",
                stage="stt",
                provider=self.provider_name,
            )
        if resp.status_code == 429:
            raise STTTranscriptionError(
                "Whisper rate limit exceeded. Please retry shortly.",
                error_code="stt_rate_limit",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                provider=self.provider_name,
                retryable=True,
            )
        if resp.status_code >= 400:
            raise STTTranscriptionError(
                f"Whisper STT failed with status {resp.status_code}.",
                error_code="stt_provider_error",
                status_code=status.HTTP_502_BAD_GATEWAY,
                provider=self.provider_name,
                retryable=resp.status_code >= 500,
            )

        try:
            payload = resp.json()
            transcript = (payload.get("text") or "").strip()
            raw_detected = payload.get("language")
            duration = payload.get("duration")
        except ValueError as exc:
            raise STTTranscriptionError(
                "Whisper returned a malformed transcription response.",
                error_code="stt_malformed_response",
                status_code=status.HTTP_502_BAD_GATEWAY,
                provider=self.provider_name,
                retryable=True,
            ) from exc

        if not transcript:
            raise STTTranscriptionError(
                "No clear speech was detected in the audio recording.",
                error_code="stt_empty_transcript",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                provider=self.provider_name,
                retryable=False,
            )

        resolved_lang = DeepgramSTTProvider._resolve_detected_language(
            requested_language=requested_language,
            raw_detected=raw_detected,
            transcript=transcript,
        )
        spec = SUPPORTED_LANGUAGES[resolved_lang]
        return TranscribeResponse(
            text=transcript,
            requested_language=requested_language,
            detected_language=spec.code,
            language_name=spec.name,
            provider=self.provider_name,
            model=self._model,
            confidence=None,
            duration_seconds=float(duration) if duration is not None else None,
            is_mock=False,
        )


class MockSTTProvider:
    """Explicit development/testing mock STT provider (forbidden in production)."""

    provider_name = "mock"
    model = "mock-stt-v1"

    _SAMPLE_TRANSCRIPTS = {
        "en": "Hello, I would like to learn about SalesPilot CRM pricing and book a product demo.",
        "hi": "नमस्ते, मुझे SalesPilot CRM की कीमत जाननी है और कल सुबह डेमो बुक करना है।",
        "pa": "ਸਤ ਸ੍ਰੀ ਅਕਾਲ, ਮੈਨੂੰ SalesPilot CRM ਦੀ ਕੀਮਤ ਬਾਰੇ ਜਾਣਕਾਰੀ ਚਾਹੀਦੀ ਹੈ ਅਤੇ ਡੈਮੋ ਬੁੱਕ ਕਰਨਾ ਹੈ।",
    }

    def transcribe(
        self,
        *,
        audio_bytes: bytes,
        mime_type: str,
        filename: str,
        requested_language: str,
    ) -> TranscribeResponse:
        # Allow deterministic test payloads prefixed with MOCK_TEXT:{lang}:{text}
        if audio_bytes.startswith(b"RIFF") and b"MOCK:" in audio_bytes:
            marker_idx = audio_bytes.find(b"MOCK:")
            raw_meta = audio_bytes[marker_idx + 5 :].decode("utf-8", errors="ignore").strip("\x00\n ")
            try:
                meta = json.loads(raw_meta)
                lang = normalize_language_code(meta.get("language") or requested_language, allow_auto=False)
                spec = SUPPORTED_LANGUAGES[lang]
                return TranscribeResponse(
                    text=str(meta["text"]).strip(),
                    requested_language=requested_language,
                    detected_language=spec.code,
                    language_name=spec.name,
                    provider=self.provider_name,
                    model=self.model,
                    confidence=0.99,
                    duration_seconds=1.5,
                    is_mock=True,
                )
            except (ValueError, KeyError):
                pass

        resolved_lang = "en" if requested_language == "auto" else requested_language
        spec = SUPPORTED_LANGUAGES[resolved_lang]
        return TranscribeResponse(
            text=self._SAMPLE_TRANSCRIPTS[resolved_lang],
            requested_language=requested_language,
            detected_language=spec.code,
            language_name=spec.name,
            provider=self.provider_name,
            model=self.model,
            confidence=0.95,
            duration_seconds=round(max(0.5, min(10.0, len(audio_bytes) / 16000.0)), 2),
            is_mock=True,
        )


class STTService:
    """High-level Speech-to-Text service handling format/language validation and provider routing."""

    def __init__(
        self,
        *,
        provider: Optional[STTProvider] = None,
        active_settings: Optional[Settings] = None,
    ) -> None:
        self._settings = active_settings or settings
        self._provider = provider

    def _resolve_provider(self) -> STTProvider:
        if self._provider is not None:
            return self._provider
        if self._settings.STT_PROVIDER == "mock":
            if self._settings.ENVIRONMENT == "production":
                raise VoiceConfigurationError(
                    "Mock STT provider cannot be used in production.",
                    stage="stt",
                    provider="mock",
                )
            return MockSTTProvider()
        if self._settings.STT_PROVIDER == "whisper":
            return WhisperSTTProvider(
                api_key=self._settings.OPENAI_API_KEY,
                model=self._settings.WHISPER_MODEL,
                timeout_seconds=self._settings.STT_TIMEOUT_SECONDS,
            )
        return DeepgramSTTProvider(
            api_key=self._settings.DEEPGRAM_API_KEY,
            model=self._settings.DEEPGRAM_MODEL,
            timeout_seconds=self._settings.STT_TIMEOUT_SECONDS,
        )

    def transcribe_audio(
        self,
        *,
        audio_bytes: bytes,
        filename: Optional[str],
        content_type: Optional[str],
        language: Optional[str] = "auto",
    ) -> TranscribeResponse:
        """Validate audio & language, then transcribe speech to text."""
        normalized_lang = normalize_language_code(language, allow_auto=True)
        mime_type = validate_audio_upload(
            filename=filename,
            content_type=content_type,
            audio_bytes=audio_bytes,
            max_bytes=self._settings.VOICE_MAX_AUDIO_BYTES,
        )
        provider = self._resolve_provider()
        logger.info(
            "Transcribing audio (provider=%s, mime=%s, bytes=%d, language=%s)",
            provider.provider_name,
            mime_type,
            len(audio_bytes),
            normalized_lang,
        )
        return provider.transcribe(
            audio_bytes=audio_bytes,
            mime_type=mime_type,
            filename=filename or "recording.webm",
            requested_language=normalized_lang,
        )


def get_stt_service() -> STTService:
    """FastAPI dependency returning an STTService configured from active settings."""
    return STTService(active_settings=settings)
