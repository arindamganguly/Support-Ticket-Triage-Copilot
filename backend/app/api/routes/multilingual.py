from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.languages import SUPPORTED_LANGUAGES
from app.core.permissions import require_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.multilingual import (
    LanguageDetectionResponse,
    SupportedLanguageItem,
    SupportedLanguagesResponse,
    TicketTranslationResponse,
    TranslateTicketRequest,
)
from app.services.llm_provider import LLMProvider, create_llm_provider
from app.services.ticket_history_service import TicketAccessDeniedError
from app.services.ticket_lifecycle_service import LifecycleTicketNotFoundError
from app.services.translation_service import (
    LanguageValidationError,
    TranslationServiceError,
    detect_and_persist_ticket_language,
    translate_ticket_for_user,
)

router = APIRouter(tags=["multilingual"])

_DB_UNAVAILABLE_DETAIL = (
    "Database unavailable. Confirm PostgreSQL is running and migrations are applied."
)


def get_multilingual_llm_provider(
    settings: Settings = Depends(get_settings),
) -> LLMProvider | None:
    """Dependency providing the configured LLM provider for detection & translation."""
    return create_llm_provider(settings)


@router.get("/languages", response_model=SupportedLanguagesResponse)
def list_supported_languages(
    _current_user: User = Depends(require_active_user),
    settings: Settings = Depends(get_settings),
) -> SupportedLanguagesResponse:
    """Return centrally configured supported languages and translation provider availability."""
    return SupportedLanguagesResponse(
        languages=[
            SupportedLanguageItem(
                code=lang.code,
                name=lang.name,
                native_name=lang.native_name,
            )
            for lang in SUPPORTED_LANGUAGES
        ],
        translation_provider_configured=settings.has_valid_api_key,
        note=(
            "Full translation requires a configured external LLM provider (GEMINI_API_KEY). "
            "Without an API key, script-level detection and safe localized reply templates remain available."
        ),
    )


@router.post(
    "/tickets/{ticket_id}/detect-language",
    response_model=LanguageDetectionResponse,
)
async def detect_ticket_language_route(
    ticket_id: str,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
    llm_provider: LLMProvider | None = Depends(get_multilingual_llm_provider),
) -> LanguageDetectionResponse:
    """Detect and persist language metadata on an accessible ticket without altering ticket_text."""
    try:
        return await detect_and_persist_ticket_language(
            db,
            ticket_id=ticket_id,
            current_user=current_user,
            llm_provider=llm_provider,
        )
    except LifecycleTicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.post(
    "/tickets/{ticket_id}/translate",
    response_model=TicketTranslationResponse,
)
async def translate_ticket_route(
    ticket_id: str,
    payload: TranslateTicketRequest,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
    llm_provider: LLMProvider | None = Depends(get_multilingual_llm_provider),
) -> TicketTranslationResponse:
    """Translate an accessible ticket on demand into target_language while keeping original text intact."""
    try:
        return await translate_ticket_for_user(
            db,
            ticket_id=ticket_id,
            target_language_code=payload.target_language,
            source_language_hint=payload.source_language,
            current_user=current_user,
            llm_provider=llm_provider,
        )
    except LanguageValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LifecycleTicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except TranslationServiceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc
