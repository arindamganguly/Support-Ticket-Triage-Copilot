from datetime import datetime
from pydantic import BaseModel, Field


class SupportedLanguageItem(BaseModel):
    """Supported language entry exposed to clients from centralized backend config."""

    code: str
    name: str
    native_name: str


class SupportedLanguagesResponse(BaseModel):
    """Configured languages supported for detection, translation, and reply drafting."""

    languages: list[SupportedLanguageItem]
    translation_provider_configured: bool
    note: str


class LLMDetectionOutput(BaseModel):
    """Structured JSON output expected from LLM language detection."""

    language_code: str | None = Field(default=None, max_length=16)
    language_name: str | None = Field(default=None, max_length=64)
    uncertain: bool = False
    supported: bool = True
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    note: str | None = Field(default=None, max_length=300)


class LanguageDetectionResponse(BaseModel):
    """API response describing the detected language for a ticket."""

    ticket_id: str
    language_code: str | None = None
    language_name: str | None = None
    uncertain: bool = False
    supported: bool = True
    confidence: float | None = None
    detected_at: datetime
    provider: str
    note: str | None = None


class TranslateTicketRequest(BaseModel):
    """Request payload for on-demand ticket translation."""

    target_language: str = Field(..., min_length=2, max_length=16)
    source_language: str | None = Field(default=None, min_length=2, max_length=16)


class LLMTranslationOutput(BaseModel):
    """Structured JSON output expected from LLM ticket translation."""

    source_language: str | None = Field(default=None, max_length=16)
    source_language_name: str | None = Field(default=None, max_length=64)
    translated_text: str = Field(..., min_length=1, max_length=12000)
    uncertain: bool = False
    ambiguity_note: str | None = Field(default=None, max_length=400)


class TicketTranslationResponse(BaseModel):
    """On-demand ticket translation result without altering stored original ticket_text."""

    ticket_id: str
    source_language: str | None = None
    source_language_name: str | None = None
    target_language: str
    target_language_name: str
    translated_text: str
    uncertain: bool = False
    ambiguity_note: str | None = None
    provider: str


class LLMQueryTranslationOutput(BaseModel):
    """Structured output for cross-language search query translation."""

    english_query: str = Field(..., min_length=1, max_length=1000)
