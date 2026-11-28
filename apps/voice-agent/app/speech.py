"""Local speech providers for Phase 7."""

from __future__ import annotations

import os
import wave
from abc import ABC, abstractmethod
from dataclasses import dataclass
from io import BytesIO

import numpy as np


def is_speech_pcm(pcm: np.ndarray, threshold: float = 700.0) -> bool:
    """Detect speech with a simple RMS threshold for local turn buffering."""
    if pcm.size == 0:
        return False
    rms = float(np.sqrt(np.mean(pcm.astype(np.float32) ** 2)))
    return rms > threshold


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str
    confidence: float
    latency_seconds: float


class SpeechToTextProvider(ABC):
    @abstractmethod
    def transcribe(
        self, audio: np.ndarray, sample_rate: int
    ) -> Transcript:
        """Transcribe mono float32 PCM audio."""


class TextToSpeechProvider(ABC):
    @abstractmethod
    def synthesize(self, text: str, language: str) -> bytes:
        """Return WAV audio bytes."""


class FasterWhisperProvider(SpeechToTextProvider):
    def __init__(
        self,
        *,
        model_size: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
        cache_dir: str = "/models/whisper",
    ) -> None:
        from faster_whisper import WhisperModel

        os.makedirs(cache_dir, exist_ok=True)
        self.model = WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
            download_root=cache_dir,
        )

    def transcribe(
        self, audio: np.ndarray, sample_rate: int
    ) -> Transcript:
        import time

        started = time.perf_counter()
        if audio.size < sample_rate * 0.2:
            return Transcript("", "unknown", 0.0, time.perf_counter() - started)

        segments, info = self.model.transcribe(
            audio,
            language=None,
            task="transcribe",
            beam_size=1,
            best_of=1,
            vad_filter=False,
            condition_on_previous_text=False,
        )
        text = " ".join(segment.text.strip() for segment in segments).strip()
        latency = time.perf_counter() - started
        confidence = max(0.0, min(1.0, float(getattr(info, "language_probability", 0.0))))
        detected = str(getattr(info, "language", "unknown") or "unknown")
        if detected not in {"en", "hi"}:
            detected = "unknown"
        if not text:
            detected = "unknown"
        return Transcript(text, detected, confidence, latency)


class PiperTTSProvider(TextToSpeechProvider):
    def __init__(
        self,
        *,
        english_model: str,
        hindi_model: str,
        speech_speed: float = 1.0,
    ) -> None:
        self.models = {
            "en": english_model,
            "hi": hindi_model,
        }
        self.speed = max(0.5, min(2.0, speech_speed))
        self._voices: dict[str, object] = {}

    def synthesize(self, text: str, language: str) -> bytes:
        text = text.strip()
        if not text:
            raise ValueError("Text cannot be empty")
        if language not in self.models:
            raise ValueError(f"Unsupported TTS language: {language}")
        model = self.models[language]
        if not os.path.isfile(model):
            raise FileNotFoundError(
                f"Piper model is missing: {model}. Download the licensed model files."
            )

        from piper.config import SynthesisConfig
        from piper.voice import PiperVoice

        voice = self._voices.get(language)
        if voice is None:
            voice = PiperVoice.load(model)
            self._voices[language] = voice

        output = BytesIO()
        with wave.open(output, "wb") as wav_file:
            voice.synthesize_wav(
                text,
                wav_file,
                syn_config=SynthesisConfig(length_scale=1.0 / self.speed),
            )
        return output.getvalue()
