"""Supported languages, script detection, and multilingual normalization for Voice AI."""

from dataclasses import dataclass
from typing import Dict, Optional

from app.voice.exceptions import UnsupportedLanguageError


@dataclass(frozen=True)
class LanguageSpec:
    """Metadata describing a supported conversation language."""

    code: str
    name: str
    native_label: str
    bcp47: str
    deepgram_code: str
    whisper_code: str
    response_instruction: str


SUPPORTED_LANGUAGES: Dict[str, LanguageSpec] = {
    "en": LanguageSpec(
        code="en",
        name="English",
        native_label="English",
        bcp47="en-US",
        deepgram_code="en",
        whisper_code="en",
        response_instruction="Respond naturally and concisely in clear professional English.",
    ),
    "hi": LanguageSpec(
        code="hi",
        name="Hindi",
        native_label="हिन्दी (Hindi)",
        bcp47="hi-IN",
        deepgram_code="hi",
        whisper_code="hi",
        response_instruction=(
            "Respond naturally, politely, and concisely in Hindi (Devanagari script), "
            "keeping CRM/product names clear while keeping tool argument values in structured format."
        ),
    ),
    "pa": LanguageSpec(
        code="pa",
        name="Punjabi",
        native_label="ਪੰਜਾਬੀ (Punjabi)",
        bcp47="pa-IN",
        deepgram_code="pa",
        whisper_code="pa",
        response_instruction=(
            "Respond naturally, politely, and concisely in Punjabi (Gurmukhi script), "
            "keeping CRM/product names clear while keeping tool argument values in structured format."
        ),
    ),
}

_LANGUAGE_ALIASES: Dict[str, str] = {
    "auto": "auto",
    "en": "en",
    "en-us": "en",
    "en-gb": "en",
    "en-in": "en",
    "english": "en",
    "hi": "hi",
    "hi-in": "hi",
    "hindi": "hi",
    "pa": "pa",
    "pa-in": "pa",
    "pa-guru": "pa",
    "pan": "pa",
    "punjabi": "pa",
    "panjabi": "pa",
}


def normalize_language_code(raw: Optional[str], *, allow_auto: bool = True) -> str:
    """Validate and normalize a language input or raise UnsupportedLanguageError."""
    if raw is None:
        return "auto" if allow_auto else "en"
    cleaned = raw.strip().lower().replace("_", "-")
    if not cleaned:
        return "auto" if allow_auto else "en"

    mapped = _LANGUAGE_ALIASES.get(cleaned)
    if mapped is None and "-" in cleaned:
        prefix = cleaned.split("-", 1)[0]
        mapped = _LANGUAGE_ALIASES.get(prefix)

    if mapped is None:
        raise UnsupportedLanguageError(
            f"Unsupported language '{raw}'. Supported languages: English (en), Hindi (hi), Punjabi (pa)."
        )
    if mapped == "auto" and not allow_auto:
        raise UnsupportedLanguageError(
            "Explicit language must be one of: en (English), hi (Hindi), pa (Punjabi)."
        )
    return mapped


def normalize_detected_language(raw: Optional[str]) -> Optional[str]:
    """Map an external STT provider language tag to supported code or None if outside scope."""
    if not raw:
        return None
    cleaned = raw.strip().lower().replace("_", "-")
    mapped = _LANGUAGE_ALIASES.get(cleaned)
    if mapped and mapped != "auto":
        return mapped
    if "-" in cleaned:
        prefix = cleaned.split("-", 1)[0]
        mapped = _LANGUAGE_ALIASES.get(prefix)
        if mapped and mapped != "auto":
            return mapped
    return None


def detect_language_from_text(text: str) -> Optional[str]:
    """Lightweight Unicode script heuristic for Devanagari (hi), Gurmukhi (pa), and Latin (en)."""
    devanagari = 0
    gurmukhi = 0
    latin = 0
    for ch in text:
        code_point = ord(ch)
        if 0x0900 <= code_point <= 0x097F:
            devanagari += 1
        elif 0x0A00 <= code_point <= 0x0A7F:
            gurmukhi += 1
        elif ("a" <= ch <= "z") or ("A" <= ch <= "Z"):
            latin += 1

    if gurmukhi > 0 and gurmukhi >= devanagari:
        return "pa"
    if devanagari > 0:
        return "hi"
    if latin > 0:
        return "en"
    return None


def get_language_spec(code: str) -> LanguageSpec:
    """Return LanguageSpec for a validated supported language code."""
    normalized = normalize_language_code(code, allow_auto=False)
    return SUPPORTED_LANGUAGES[normalized]
