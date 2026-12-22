from dataclasses import dataclass


@dataclass(frozen=True)
class SupportedLanguage:
    """Single configured language supported for ticket detection, translation, and reply drafting."""

    code: str
    name: str
    native_name: str


SUPPORTED_LANGUAGES: tuple[SupportedLanguage, ...] = (
    SupportedLanguage(code="en", name="English", native_name="English"),
    SupportedLanguage(code="hi", name="Hindi", native_name="हिन्दी"),
    SupportedLanguage(code="bn", name="Bengali", native_name="বাংলা"),
    SupportedLanguage(code="es", name="Spanish", native_name="Español"),
    SupportedLanguage(code="fr", name="French", native_name="Français"),
    SupportedLanguage(code="de", name="German", native_name="Deutsch"),
)

SUPPORTED_LANGUAGE_BY_CODE: dict[str, SupportedLanguage] = {
    lang.code: lang for lang in SUPPORTED_LANGUAGES
}


def resolve_supported_language(code_or_name: str | None) -> SupportedLanguage | None:
    """Resolve an ISO 639-1 code or English language name against the configured registry."""
    if not code_or_name:
        return None
    cleaned = code_or_name.strip().lower()
    if cleaned in SUPPORTED_LANGUAGE_BY_CODE:
        return SUPPORTED_LANGUAGE_BY_CODE[cleaned]
    for lang in SUPPORTED_LANGUAGES:
        if lang.name.lower() == cleaned or lang.native_name.lower() == cleaned:
            return lang
    return None
