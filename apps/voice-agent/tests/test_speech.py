import numpy as np
import pytest

from app.speech import (
    FasterWhisperProvider,
    PiperTTSProvider,
    Transcript,
    is_speech_pcm,
)


def test_faster_whisper_handles_empty_audio() -> None:
    provider = FasterWhisperProvider.__new__(FasterWhisperProvider)
    provider.model = object()
    transcript = provider.transcribe(np.zeros(800, dtype=np.float32), 16000)
    assert transcript == Transcript("", "unknown", 0.0, transcript.latency_seconds)


def test_piper_rejects_empty_text(tmp_path) -> None:
    provider = PiperTTSProvider(
        english_model=str(tmp_path / "missing.onnx"),
        hindi_model=str(tmp_path / "missing.onnx"),
    )
    with pytest.raises(ValueError, match="cannot be empty"):
        provider.synthesize("", "en")


def test_piper_rejects_unsupported_language(tmp_path) -> None:
    provider = PiperTTSProvider(
        english_model=str(tmp_path / "missing.onnx"),
        hindi_model=str(tmp_path / "missing.onnx"),
    )
    with pytest.raises(ValueError, match="Unsupported TTS language"):
        provider.synthesize("Hello", "fr")


def test_speech_turn_detector_rejects_silence_and_accepts_tone() -> None:
    silence = np.zeros(1600, dtype=np.int16)
    tone = np.full(1600, 2000, dtype=np.int16)
    assert is_speech_pcm(silence) is False
    assert is_speech_pcm(tone) is True
