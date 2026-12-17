"""Extensible Indian-language speech provider registry for AgriSentinel Voice AI."""

from dataclasses import dataclass
from typing import Optional

SUPPORTED_INDIAN_LANGUAGES: dict[str, str] = {
    "ta": "Tamil",
    "te": "Telugu",
    "kn": "Kannada",
    "ml": "Malayalam",
    "hi": "Hindi",
    "mr": "Marathi",
    "gu": "Gujarati",
    "bn": "Bengali",
    "pa": "Punjabi",
    "or": "Odia",
    "as": "Assamese",
    "en": "English (Indian)",
}


@dataclass(frozen=True)
class VoiceProviderStatus:
    provider: str
    configured: bool
    mode: str
    supported_languages: dict[str, str]
    notes: str


def get_voice_provider_status(
    bhashini_user_id: Optional[str] = None,
    bhashini_api_key: Optional[str] = None,
) -> VoiceProviderStatus:
    """Report active speech architecture without exposing credentials."""
    if bhashini_user_id and bhashini_api_key:
        return VoiceProviderStatus(
            provider="Bhashini ULCA (AI4Bharat ASR/TTS)",
            configured=True,
            mode="cloud_api",
            supported_languages=SUPPORTED_INDIAN_LANGUAGES,
            notes="Configured for Indian-language ASR, translation, and TTS.",
        )
    return VoiceProviderStatus(
        provider="Browser Web Speech + Grounded Text Fallback",
        configured=True,
        mode="client_fallback",
        supported_languages=SUPPORTED_INDIAN_LANGUAGES,
        notes="Bhashini credentials not set; multilingual text chat and browser speech APIs remain active.",
    )
