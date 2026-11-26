"""Text-to-Speech providers (ElevenLabs & Dev Mock) with TTL deduplication cache."""

from collections import OrderedDict
import hashlib
import io
import math
import struct
import threading
import time
import wave
from typing import Optional, Protocol, Tuple

import httpx
from fastapi import status

from app.core.config import Settings, settings
from app.core.logging import logger
from app.voice.exceptions import TTSSynthesisError, VoiceConfigurationError
from app.voice.languages import normalize_language_code
from app.voice.schemas import SynthesisResult


class TTSAudioCache:
    """Thread-safe bounded TTL cache preventing duplicate external TTS calls."""

    def __init__(self, *, max_entries: int = 128, ttl_seconds: int = 600) -> None:
        self._max_entries = max_entries
        self._ttl_seconds = ttl_seconds
        self._store: OrderedDict[str, Tuple[float, SynthesisResult]] = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def build_key(
        *,
        provider: str,
        voice_id: str,
        model_id: str,
        language: str,
        text: str,
        stability: float,
        similarity_boost: float,
    ) -> str:
        raw = f"{provider}|{voice_id}|{model_id}|{language}|{stability:.3f}|{similarity_boost:.3f}|{text.strip()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, key: str) -> Optional[SynthesisResult]:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            expires_at, result = entry
            if now >= expires_at:
                del self._store[key]
                return None
            self._store.move_to_end(key)
            return result

    def set(self, key: str, value: SynthesisResult) -> None:
        expires_at = time.monotonic() + self._ttl_seconds
        with self._lock:
            self._store[key] = (expires_at, value)
            self._store.move_to_end(key)
            while len(self._store) > self._max_entries:
                self._store.popitem(last=False)


class TTSProvider(Protocol):
    """Protocol implemented by concrete Text-to-Speech providers."""

    provider_name: str

    def synthesize(
        self,
        *,
        text: str,
        voice_id: str,
        model_id: str,
        language: str,
        stability: float,
        similarity_boost: float,
    ) -> SynthesisResult: ...


class ElevenLabsTTSProvider:
    """ElevenLabs REST TTS integration returning audio/mpeg bytes."""

    provider_name = "elevenlabs"
    BASE_URL = "https://api.elevenlabs.io/v1/text-to-speech"

    def __init__(
        self,
        *,
        api_key: Optional[str],
        timeout_seconds: float = 30.0,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        if not api_key:
            raise VoiceConfigurationError(
                "ELEVENLABS_API_KEY is not configured. Set it in .env to enable ElevenLabs TTS.",
                stage="tts",
                provider=self.provider_name,
            )
        self._api_key = api_key
        self._timeout = timeout_seconds
        self._client = http_client

    def synthesize(
        self,
        *,
        text: str,
        voice_id: str,
        model_id: str,
        language: str,
        stability: float,
        similarity_boost: float,
    ) -> SynthesisResult:
        url = f"{self.BASE_URL}/{voice_id}"
        headers = {
            "xi-api-key": self._api_key,
            "Accept": "audio/mpeg",
            "Content-Type": "application/json",
        }
        payload = {
            "text": text,
            "model_id": model_id,
            "voice_settings": {
                "stability": stability,
                "similarity_boost": similarity_boost,
            },
        }

        try:
            if self._client is not None:
                resp = self._client.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=self._timeout,
                )
            else:
                with httpx.Client(timeout=self._timeout) as client:
                    resp = client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise TTSSynthesisError(
                "ElevenLabs speech synthesis timed out. Please retry.",
                error_code="tts_timeout",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                provider=self.provider_name,
                retryable=True,
            ) from exc
        except httpx.HTTPError as exc:
            raise TTSSynthesisError(
                "Failed to connect to ElevenLabs TTS service.",
                error_code="tts_connection_error",
                status_code=status.HTTP_502_BAD_GATEWAY,
                provider=self.provider_name,
                retryable=True,
            ) from exc

        if resp.status_code in (401, 403):
            raise VoiceConfigurationError(
                "ElevenLabs rejected authentication credentials. Verify ELEVENLABS_API_KEY.",
                stage="tts",
                provider=self.provider_name,
            )
        if resp.status_code == 429:
            raise TTSSynthesisError(
                "ElevenLabs rate limit exceeded. Please retry shortly.",
                error_code="tts_rate_limit",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                provider=self.provider_name,
                retryable=True,
            )
        if resp.status_code >= 400:
            raise TTSSynthesisError(
                f"ElevenLabs TTS failed with status {resp.status_code}.",
                error_code="tts_provider_error",
                status_code=status.HTTP_502_BAD_GATEWAY,
                provider=self.provider_name,
                retryable=resp.status_code >= 500,
            )

        audio_bytes = resp.content
        if not audio_bytes:
            raise TTSSynthesisError(
                "ElevenLabs returned an empty audio stream.",
                error_code="tts_empty_audio",
                status_code=status.HTTP_502_BAD_GATEWAY,
                provider=self.provider_name,
                retryable=True,
            )

        return SynthesisResult(
            audio_bytes=audio_bytes,
            content_type="audio/mpeg",
            provider=self.provider_name,
            model_id=model_id,
            voice_id=voice_id,
            language=language,
            cache_hit=False,
            is_mock=False,
        )


def build_pcm_wav_audio(*, text: str, language: str = "en") -> bytes:
    """Generate valid playable 16kHz 16-bit mono PCM WAV audio bytes for dev mock TTS."""
    sample_rate = 16000
    word_count = max(2, len(text.split()))
    duration_seconds = min(1.8, max(0.35, word_count * 0.08))
    total_samples = int(sample_rate * duration_seconds)

    # Distinct pleasant frequency per language for audible testing
    base_freq = {"en": 440.0, "hi": 493.88, "pa": 523.25}.get(language, 440.0)
    frames = bytearray()
    for idx in range(total_samples):
        # Smooth attack/decay envelope to avoid clicks
        t = idx / sample_rate
        envelope = min(1.0, idx / 400.0) * min(1.0, (total_samples - idx) / 600.0)
        sample = int(9000 * envelope * math.sin(2.0 * math.pi * base_freq * t))
        frames.extend(struct.pack("<h", sample))

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(bytes(frames))
    return buf.getvalue()


class MockTTSProvider:
    """Explicit dev/test mock TTS provider generating valid PCM WAV audio bytes."""

    provider_name = "mock"

    def synthesize(
        self,
        *,
        text: str,
        voice_id: str,
        model_id: str,
        language: str,
        stability: float,
        similarity_boost: float,
    ) -> SynthesisResult:
        wav_bytes = build_pcm_wav_audio(text=text, language=language)
        return SynthesisResult(
            audio_bytes=wav_bytes,
            content_type="audio/wav",
            provider=self.provider_name,
            model_id="mock-tts-wav-v1",
            voice_id=voice_id,
            language=language,
            cache_hit=False,
            is_mock=True,
        )


_GLOBAL_TTS_CACHE: Optional[TTSAudioCache] = None


def get_tts_cache(active_settings: Settings) -> TTSAudioCache:
    """Return shared TTS audio cache scoped to process lifetime."""
    global _GLOBAL_TTS_CACHE
    if _GLOBAL_TTS_CACHE is None:
        _GLOBAL_TTS_CACHE = TTSAudioCache(
            max_entries=active_settings.TTS_CACHE_MAX_ENTRIES,
            ttl_seconds=active_settings.TTS_CACHE_TTL_SECONDS,
        )
    return _GLOBAL_TTS_CACHE


class TTSService:
    """High-level Text-to-Speech service with language voice selection and caching."""

    def __init__(
        self,
        *,
        provider: Optional[TTSProvider] = None,
        cache: Optional[TTSAudioCache] = None,
        active_settings: Optional[Settings] = None,
    ) -> None:
        self._settings = active_settings or settings
        self._provider = provider
        self._cache = cache if cache is not None else get_tts_cache(self._settings)

    def resolve_voice_id(self, *, language: str, requested_voice_id: Optional[str]) -> str:
        """Select requested voice, language-specific voice override, or default voice ID."""
        if requested_voice_id and requested_voice_id.strip():
            return requested_voice_id.strip()
        if language == "hi" and self._settings.ELEVENLABS_VOICE_ID_HI:
            return self._settings.ELEVENLABS_VOICE_ID_HI
        if language == "pa" and self._settings.ELEVENLABS_VOICE_ID_PA:
            return self._settings.ELEVENLABS_VOICE_ID_PA
        return self._settings.ELEVENLABS_VOICE_ID

    def _resolve_provider(self) -> TTSProvider:
        if self._provider is not None:
            return self._provider
        if self._settings.TTS_PROVIDER == "mock":
            if self._settings.ENVIRONMENT == "production":
                raise VoiceConfigurationError(
                    "Mock TTS provider cannot be used in production.",
                    stage="tts",
                    provider="mock",
                )
            return MockTTSProvider()
        return ElevenLabsTTSProvider(
            api_key=self._settings.ELEVENLABS_API_KEY,
            timeout_seconds=self._settings.TTS_TIMEOUT_SECONDS,
        )

    def synthesize_speech(
        self,
        *,
        text: str,
        language: Optional[str] = "en",
        voice_id: Optional[str] = None,
        stability: Optional[float] = None,
        similarity_boost: Optional[float] = None,
    ) -> SynthesisResult:
        """Synthesize text into playable speech audio with deduplication caching."""
        normalized_lang = normalize_language_code(language, allow_auto=False)
        cleaned_text = text.strip()
        if not cleaned_text:
            raise TTSSynthesisError(
                "Text for speech synthesis cannot be empty.",
                error_code="tts_empty_text",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                retryable=False,
            )

        provider = self._resolve_provider()
        resolved_voice = self.resolve_voice_id(
            language=normalized_lang,
            requested_voice_id=voice_id,
        )
        eff_stability = (
            stability if stability is not None else self._settings.ELEVENLABS_STABILITY
        )
        eff_similarity = (
            similarity_boost
            if similarity_boost is not None
            else self._settings.ELEVENLABS_SIMILARITY_BOOST
        )
        cache_key = self._cache.build_key(
            provider=provider.provider_name,
            voice_id=resolved_voice,
            model_id=self._settings.ELEVENLABS_MODEL_ID,
            language=normalized_lang,
            text=cleaned_text,
            stability=eff_stability,
            similarity_boost=eff_similarity,
        )

        cached = self._cache.get(cache_key)
        if cached is not None:
            logger.debug("TTS cache hit (provider=%s, lang=%s)", provider.provider_name, normalized_lang)
            return cached.model_copy(update={"cache_hit": True})

        result = provider.synthesize(
            text=cleaned_text,
            voice_id=resolved_voice,
            model_id=self._settings.ELEVENLABS_MODEL_ID,
            language=normalized_lang,
            stability=eff_stability,
            similarity_boost=eff_similarity,
        )
        self._cache.set(cache_key, result)
        return result


def get_tts_service() -> TTSService:
    """FastAPI dependency returning a TTSService configured from active settings."""
    return TTSService(active_settings=settings)
