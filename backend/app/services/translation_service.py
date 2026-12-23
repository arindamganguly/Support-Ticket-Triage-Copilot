import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.languages import (
    SUPPORTED_LANGUAGES,
    SupportedLanguage,
    resolve_supported_language,
)
from app.models.ticket import Ticket
from app.models.user import User
from app.prompts.multilingual import (
    build_detection_repair_prompt,
    build_language_detection_prompt,
    build_rag_query_translation_prompt,
    build_translation_prompt,
    build_translation_repair_prompt,
)
from app.schemas.multilingual import (
    LLMDetectionOutput,
    LLMQueryTranslationOutput,
    LLMTranslationOutput,
    LanguageDetectionResponse,
    TicketTranslationResponse,
)
from app.services.llm_provider import LLMProvider, LLMProviderError
from app.services.ticket_history_service import TicketAccessDeniedError, _ensure_utc
from app.services.ticket_lifecycle_service import (
    LifecycleTicketNotFoundError,
    can_user_view_ticket,
)


class LanguageValidationError(Exception):
    """Raised when an invalid or unsupported language code is requested."""


class TranslationServiceError(Exception):
    """Raised when translation cannot be completed safely by the configured provider."""


_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

# Distinctive Latin-script vocabulary markers used only as a cautious local fallback
_LATIN_MARKERS: dict[str, set[str]] = {
    "es": {
        "hola", "gracias", "por", "favor", "ayuda", "mi", "pedido", "pago",
        "cuenta", "cobro", "reembolso", "factura", "no", "esta", "está", "pero",
        "necesito", "problema", "envio", "envío", "tengo", "puede", "buenos",
    },
    "fr": {
        "bonjour", "merci", "aide", "mon", "ma", "commande", "paiement",
        "compte", "facture", "remboursement", "probleme", "problème", "mais",
        "pouvez", "vous", "est", "avec", "pour", "sil", "s'il", "besoin",
    },
    "de": {
        "hallo", "danke", "hilfe", "mein", "meine", "bestellung", "zahlung",
        "konto", "rechnung", "rückerstattung", "ruckerstattung", "nicht", "aber",
        "bitte", "ich", "habe", "und", "das", "ein", "eine", "problem",
    },
    "en": {
        "the", "my", "is", "was", "are", "please", "help", "order", "payment",
        "refund", "account", "charge", "charged", "twice", "cannot", "unable",
        "hello", "thanks", "invoice", "with", "not", "this", "have", "been",
    },
}


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class DetectedLanguageResult:
    language_code: str | None
    language_name: str | None
    uncertain: bool
    supported: bool
    confidence: float | None
    provider: str
    note: str | None = None


def detect_text_language_deterministic(text: str) -> DetectedLanguageResult:
    """Detect script-level or basic Latin language signals without fabricating precision."""
    stripped = _URL_RE.sub(" ", _EMAIL_RE.sub(" ", text or "")).strip()
    if not stripped:
        return DetectedLanguageResult(
            language_code=None,
            language_name=None,
            uncertain=True,
            supported=False,
            confidence=None,
            provider="local_script_fallback",
            note="Language not confidently detected (no linguistic text found).",
        )

    devanagari = sum(1 for ch in stripped if "\u0900" <= ch <= "\u097F")
    bengali = sum(1 for ch in stripped if "\u0980" <= ch <= "\u09FF")
    latin = sum(1 for ch in stripped if ("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("\u00C0" <= ch <= "\u024F"))
    other_alpha = sum(1 for ch in stripped if ch.isalpha()) - (devanagari + bengali + latin)
    total_alpha = devanagari + bengali + latin + max(0, other_alpha)

    if total_alpha == 0:
        return DetectedLanguageResult(
            language_code=None,
            language_name=None,
            uncertain=True,
            supported=False,
            confidence=None,
            provider="local_script_fallback",
            note="Language not confidently detected (message contains only numbers or symbols).",
        )

    # Unsupported non-Latin scripts (e.g., Arabic, Cyrillic, CJK, Tamil, etc.)
    if other_alpha > max(devanagari, bengali, latin) and other_alpha >= 4:
        return DetectedLanguageResult(
            language_code="und",
            language_name="Unsupported Language",
            uncertain=False,
            supported=False,
            confidence=None,
            provider="local_script_fallback",
            note="Detected non-supported script; select English or another reply language manually.",
        )

    if devanagari >= 4 and devanagari >= bengali:
        mixed_latin = latin >= 8 and latin / total_alpha >= 0.3
        return DetectedLanguageResult(
            language_code="hi",
            language_name="Hindi",
            uncertain=mixed_latin,
            supported=True,
            confidence=None,
            provider="local_script_fallback",
            note="Mixed-script Devanagari/Latin text detected." if mixed_latin else None,
        )

    if bengali >= 4 and bengali > devanagari:
        mixed_latin = latin >= 8 and latin / total_alpha >= 0.3
        return DetectedLanguageResult(
            language_code="bn",
            language_name="Bengali",
            uncertain=mixed_latin,
            supported=True,
            confidence=None,
            provider="local_script_fallback",
            note="Mixed-script Bengali/Latin text detected." if mixed_latin else None,
        )

    words = re.findall(r"[A-Za-zÀ-ÿ']+", stripped.lower())
    if len(words) < 3 and total_alpha < 12:
        return DetectedLanguageResult(
            language_code=None,
            language_name=None,
            uncertain=True,
            supported=False,
            confidence=None,
            provider="local_script_fallback",
            note="Language not confidently detected because the message is very short.",
        )

    scores: dict[str, int] = {}
    for code, marker_set in _LATIN_MARKERS.items():
        scores[code] = sum(1 for w in words if w in marker_set)

    # Extra diacritic signals for European languages
    if any(ch in stripped for ch in ("¿", "¡", "ñ", "Ñ")):
        scores["es"] += 2
    if any(ch in stripped for ch in ("ß", "ä", "ö", "ü", "Ä", "Ö", "Ü")):
        scores["de"] += 2
    if any(ch in stripped for ch in ("ç", "à", "é", "è", "ê", "ù", "œ")):
        scores["fr"] += 1

    ranked = sorted(scores.items(), key=lambda item: -item[1])
    top_code, top_score = ranked[0]
    second_score = ranked[1][1]

    if top_score == 0 or (top_score == second_score):
        return DetectedLanguageResult(
            language_code=None,
            language_name=None,
            uncertain=True,
            supported=False,
            confidence=None,
            provider="local_script_fallback",
            note="Language not confidently detected (ambiguous or unsupported Latin-script text).",
        )

    resolved = resolve_supported_language(top_code)
    assert resolved is not None
    # If two supported languages both score substantially, flag uncertainty
    uncertain = second_score > 0 and (top_score - second_score) <= 1 and len(words) >= 5
    return DetectedLanguageResult(
        language_code=resolved.code,
        language_name=resolved.name,
        uncertain=uncertain,
        supported=True,
        confidence=None,
        provider="local_script_fallback",
        note="Mixed or ambiguous language markers detected." if uncertain else None,
    )


async def detect_text_language(
    text: str,
    *,
    llm_provider: LLMProvider | None,
) -> DetectedLanguageResult:
    """Detect ticket language via configured LLM, falling back safely to local script detection."""
    cleaned = (text or "").strip()
    if not cleaned:
        return DetectedLanguageResult(
            language_code=None,
            language_name=None,
            uncertain=True,
            supported=False,
            confidence=None,
            provider="local_script_fallback",
            note="Language not confidently detected (empty text).",
        )

    if llm_provider is None:
        return detect_text_language_deterministic(cleaned)

    sys_instr, user_prompt = build_language_detection_prompt(cleaned)
    try:
        raw = await llm_provider.generate_json(sys_instr, user_prompt)
        try:
            parsed = LLMDetectionOutput.model_validate(json.loads(_strip_json_fences(raw)))
        except (ValueError, json.JSONDecodeError, ValidationError) as exc:
            repair_sys, repair_user = build_detection_repair_prompt(raw, str(exc))
            repaired = await llm_provider.generate_json(repair_sys, repair_user)
            parsed = LLMDetectionOutput.model_validate(json.loads(_strip_json_fences(repaired)))
    except (LLMProviderError, ValueError, json.JSONDecodeError, ValidationError):
        return detect_text_language_deterministic(cleaned)

    resolved = resolve_supported_language(parsed.language_code) or resolve_supported_language(
        parsed.language_name
    )
    if resolved is not None:
        return DetectedLanguageResult(
            language_code=resolved.code,
            language_name=resolved.name,
            uncertain=parsed.uncertain,
            supported=True,
            confidence=parsed.confidence,
            provider=llm_provider.provider_name,
            note=parsed.note,
        )

    raw_code = parsed.language_code.strip().lower() if parsed.language_code else None
    raw_name = parsed.language_name.strip() if parsed.language_name else None
    return DetectedLanguageResult(
        language_code=raw_code,
        language_name=raw_name,
        uncertain=parsed.uncertain or not raw_code,
        supported=False,
        confidence=parsed.confidence,
        provider=llm_provider.provider_name,
        note=parsed.note or "Detected language is outside the configured supported list.",
    )


async def detect_and_persist_ticket_language(
    db: Session,
    *,
    ticket_id: str,
    current_user: User,
    llm_provider: LLMProvider | None,
) -> LanguageDetectionResponse:
    """Detect and persist language metadata on an accessible ticket without modifying ticket_text."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{ticket_id}' was not found.")

    if not can_user_view_ticket(ticket, current_user):
        raise TicketAccessDeniedError("You do not have permission to access this ticket.")

    detected = await detect_text_language(ticket.ticket_text, llm_provider=llm_provider)
    now = _utc_now()

    if not detected.uncertain and detected.language_code:
        ticket.detected_language_code = detected.language_code
        ticket.detected_language_name = detected.language_name
    else:
        # Preserve prior confident value only if missing; explicitly record uncertainty clearly on response
        if detected.language_code:
            ticket.detected_language_code = detected.language_code
            ticket.detected_language_name = detected.language_name
        else:
            ticket.detected_language_code = None
            ticket.detected_language_name = None

    ticket.language_detected_at = now
    db.commit()
    db.refresh(ticket)

    return LanguageDetectionResponse(
        ticket_id=ticket.id,
        language_code=ticket.detected_language_code,
        language_name=ticket.detected_language_name,
        uncertain=detected.uncertain,
        supported=detected.supported,
        confidence=detected.confidence,
        detected_at=_ensure_utc(now),
        provider=detected.provider,
        note=detected.note,
    )


def validate_supported_language(code: str, field_name: str = "language") -> SupportedLanguage:
    """Validate and resolve a configured language code or raise LanguageValidationError."""
    resolved = resolve_supported_language(code)
    if resolved is None:
        allowed = ", ".join(lang.code for lang in SUPPORTED_LANGUAGES)
        raise LanguageValidationError(
            f"Unsupported {field_name} '{code}'. Supported codes: {allowed}."
        )
    return resolved


async def translate_ticket_for_user(
    db: Session,
    *,
    ticket_id: str,
    target_language_code: str,
    source_language_hint: str | None,
    current_user: User,
    llm_provider: LLMProvider | None,
) -> TicketTranslationResponse:
    """Translate a ticket on-demand into target_language while leaving stored ticket_text untouched."""
    target_lang = validate_supported_language(target_language_code, "target_language")

    hint_lang: SupportedLanguage | None = None
    if source_language_hint:
        hint_lang = resolve_supported_language(source_language_hint)
        if hint_lang is None:
            raise LanguageValidationError(
                f"Unsupported source_language '{source_language_hint}'."
            )

    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{ticket_id}' was not found.")

    if not can_user_view_ticket(ticket, current_user):
        raise TicketAccessDeniedError("You do not have permission to access this ticket.")

    effective_source_code = (
        hint_lang.code if hint_lang else ticket.detected_language_code
    )
    effective_source_name = (
        hint_lang.name if hint_lang else ticket.detected_language_name
    )

    if effective_source_code == target_lang.code:
        return TicketTranslationResponse(
            ticket_id=ticket.id,
            source_language=effective_source_code,
            source_language_name=effective_source_name or target_lang.name,
            target_language=target_lang.code,
            target_language_name=target_lang.name,
            translated_text=ticket.ticket_text,
            uncertain=False,
            ambiguity_note="Ticket text is already in the selected target language.",
            provider="identity",
        )

    from app.schemas.audit import AIGenerationOutputType, AIGenerationStatus
    from app.services.ai_audit_service import (
        classify_safe_provider_error,
        complete_ai_generation,
        fail_ai_generation,
        start_ai_generation,
    )

    started_at = _utc_now()
    gen_id, started_at = start_ai_generation(
        db,
        ticket_id=ticket.id,
        initiated_by_user_id=current_user.id,
        output_type=AIGenerationOutputType.TRANSLATION,
        provider=(llm_provider.provider_name if llm_provider is not None else "unavailable"),
        model_name=(getattr(llm_provider, "_model", None) if llm_provider is not None else None),
        template_version="translation-v1",
        input_language=effective_source_code,
        output_language=target_lang.code,
        translation_applied=True,
        rag_enabled=None,
        started_at=started_at,
    )

    if llm_provider is None:
        fail_ai_generation(
            db,
            generation_id=gen_id,
            started_at=started_at,
            safe_error_code="PROVIDER_UNCONFIGURED",
            status=AIGenerationStatus.FAILED,
        )
        raise TranslationServiceError(
            "On-demand translation requires an active external LLM provider (GEMINI_API_KEY). "
            "The original customer message remains unchanged and accessible."
        )

    sys_instr, user_prompt = build_translation_prompt(
        ticket_text=ticket.ticket_text,
        target_language=target_lang,
        source_language_hint=effective_source_name or effective_source_code,
    )

    try:
        raw = await llm_provider.generate_json(sys_instr, user_prompt)
        try:
            parsed = LLMTranslationOutput.model_validate(json.loads(_strip_json_fences(raw)))
        except (ValueError, json.JSONDecodeError, ValidationError) as exc:
            repair_sys, repair_user = build_translation_repair_prompt(raw, str(exc))
            repaired = await llm_provider.generate_json(repair_sys, repair_user)
            parsed = LLMTranslationOutput.model_validate(
                json.loads(_strip_json_fences(repaired))
            )
    except asyncio.CancelledError:
        fail_ai_generation(
            db,
            generation_id=gen_id,
            started_at=started_at,
            safe_error_code="GENERATION_CANCELLED",
            status=AIGenerationStatus.CANCELLED,
        )
        raise
    except LLMProviderError as exc:
        fail_ai_generation(
            db,
            generation_id=gen_id,
            started_at=started_at,
            safe_error_code=classify_safe_provider_error(exc),
            status=AIGenerationStatus.FAILED,
        )
        raise TranslationServiceError(
            f"{exc} The original customer message remains unchanged and accessible."
        ) from exc
    except (ValueError, json.JSONDecodeError, ValidationError) as exc:
        fail_ai_generation(
            db,
            generation_id=gen_id,
            started_at=started_at,
            safe_error_code="SCHEMA_VALIDATION_ERROR",
            status=AIGenerationStatus.FAILED,
        )
        raise TranslationServiceError(
            "Translation provider returned an unreadable response. "
            "The original customer message remains unchanged and accessible."
        ) from exc

    complete_ai_generation(
        db,
        generation_id=gen_id,
        started_at=started_at,
        output_language=target_lang.code,
        translation_applied=True,
        evidence_summary=(
            f"On-demand translation from {parsed.source_language or effective_source_code or 'unknown'} "
            f"to {target_lang.code}."
        ),
    )

    return TicketTranslationResponse(
        ticket_id=ticket.id,
        source_language=parsed.source_language or effective_source_code,
        source_language_name=parsed.source_language_name or effective_source_name,
        target_language=target_lang.code,
        target_language_name=target_lang.name,
        translated_text=parsed.translated_text.strip(),
        uncertain=parsed.uncertain,
        ambiguity_note=parsed.ambiguity_note,
        provider=llm_provider.provider_name,
    )


async def translate_query_for_rag(
    *,
    ticket_text: str,
    llm_provider: LLMProvider | None,
) -> str | None:
    """Translate a non-English ticket into English keywords for Knowledge Base search when possible."""
    if llm_provider is None:
        return None
    sys_instr, user_prompt = build_rag_query_translation_prompt(ticket_text)
    try:
        raw = await llm_provider.generate_json(sys_instr, user_prompt)
        parsed = LLMQueryTranslationOutput.model_validate(json.loads(_strip_json_fences(raw)))
        cleaned = parsed.english_query.strip()
        return cleaned if len(cleaned) >= 2 else None
    except (LLMProviderError, ValueError, json.JSONDecodeError, ValidationError):
        return None
