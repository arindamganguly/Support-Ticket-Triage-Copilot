from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.routes.knowledge import get_embedding_provider, get_rag_llm_provider
from app.core.config import Settings, get_settings
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.triage import TriageRequest, TriageResponse
from app.services.embedding_service import EmbeddingProvider, EmbeddingProviderError
from app.services.llm_provider import LLMProvider
from app.services.rag_service import generate_knowledge_assisted_reply
from app.services.ticket_history_service import _ensure_utc, save_triaged_ticket
from app.services.translation_service import (
    LanguageValidationError,
    detect_text_language,
    validate_supported_language,
)
from app.services.triage_service import TriageService

router = APIRouter(prefix="/triage", tags=["triage"])


def get_triage_service(settings: Settings = Depends(get_settings)) -> TriageService:
    """Dependency providing a TriageService instance."""
    return TriageService(settings=settings)


@router.post("", response_model=TriageResponse)
async def triage_ticket(
    payload: TriageRequest,
    current_user: User = Depends(get_current_user),
    service: TriageService = Depends(get_triage_service),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedding_provider: EmbeddingProvider = Depends(get_embedding_provider),
    llm_provider: LLMProvider | None = Depends(get_rag_llm_provider),
) -> TriageResponse:
    """Classify a single customer support ticket, detect language, persist it, and optionally ground reply with KB."""
    started_at = datetime.now(timezone.utc)
    requested_lang = None
    if payload.reply_language and payload.reply_language.strip():
        try:
            requested_lang = validate_supported_language(
                payload.reply_language, "reply_language"
            )
        except LanguageValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    detected = await detect_text_language(
        payload.ticket_text,
        llm_provider=llm_provider,
    )
    detected_at = datetime.now(timezone.utc)
    persisted_code = detected.language_code
    persisted_name = detected.language_name

    # Default reply language to the detected supported customer language unless explicitly requested
    effective_reply_code = (
        requested_lang.code
        if requested_lang is not None
        else (persisted_code if detected.supported and not detected.uncertain else None)
    )
    effective_reply_name = (
        requested_lang.name
        if requested_lang is not None
        else (persisted_name if detected.supported and not detected.uncertain else None)
    )

    analysis = await service.triage_ticket(
        payload.ticket_text,
        reply_language_code=effective_reply_code,
        reply_language_name=effective_reply_name,
    )
    knowledge_assist = None
    if payload.use_knowledge_base:
        try:
            knowledge_assist = await generate_knowledge_assisted_reply(
                db,
                ticket_text=payload.ticket_text,
                ticket_topic=analysis.topic.value,
                reply_language=effective_reply_code,
                detected_language_code=persisted_code,
                use_knowledge_base=True,
                settings=settings,
                llm_provider=llm_provider,
                embedding_provider=embedding_provider,
            )
            if knowledge_assist.grounded and not knowledge_assist.insufficient_information:
                analysis = analysis.model_copy(update={"draft_reply": knowledge_assist.answer})
        except EmbeddingProviderError:
            knowledge_assist = None

    try:
        saved = save_triaged_ticket(
            db=db,
            ticket_text=payload.ticket_text,
            analysis=analysis,
            user_id=current_user.id,
            detected_language_code=persisted_code,
            detected_language_name=persisted_name,
            language_detected_at=detected_at,
        )
        from app.services.ai_output_service import create_initial_triage_ai_outputs

        triage_out, reply_out = create_initial_triage_ai_outputs(
            db,
            ticket=saved,
            model_name=(
                settings.llm_model
                if not analysis.used_fallback
                else "deterministic_fallback"
            ),
            reply_sources=(knowledge_assist.sources if knowledge_assist else None),
            reply_grounded=bool(knowledge_assist and knowledge_assist.grounded),
            reply_language_code=(
                (knowledge_assist.reply_language if knowledge_assist else None)
                or effective_reply_code
            ),
            created_by_user_id=current_user.id,
        )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc

    completed_at = datetime.now(timezone.utc)
    from app.schemas.audit import AIGenerationOutputType, AIGenerationStatus
    from app.services.ai_audit_service import (
        classify_safe_provider_error,
        record_completed_ai_generation,
    )

    # Record failed external provider attempt if fallback was triggered by an external error
    if analysis.used_fallback and analysis.fallback_reason:
        err_code = classify_safe_provider_error(analysis.fallback_reason)
        if err_code != "PROVIDER_UNCONFIGURED":
            record_completed_ai_generation(
                db,
                ticket_id=saved.id,
                initiated_by_user_id=current_user.id,
                output_type=AIGenerationOutputType.TRIAGE_ANALYSIS,
                status=AIGenerationStatus.FAILED,
                provider=settings.llm_provider.strip().lower() or "gemini",
                model_name=settings.llm_model,
                template_version="triage-v1",
                input_language=persisted_code,
                output_language=persisted_code,
                translation_applied=False,
                rag_enabled=False,
                used_fallback=False,
                safe_error_code=err_code,
                started_at=started_at,
                completed_at=completed_at,
            )

    triage_model = (
        settings.llm_model
        if not analysis.used_fallback
        else "deterministic_fallback"
    )
    record_completed_ai_generation(
        db,
        ticket_id=saved.id,
        initiated_by_user_id=current_user.id,
        output_type=AIGenerationOutputType.TRIAGE_ANALYSIS,
        status=AIGenerationStatus.SUCCEEDED,
        provider=analysis.provider,
        model_name=triage_model,
        template_version="triage-v1",
        input_language=persisted_code,
        output_language=persisted_code,
        translation_applied=False,
        rag_enabled=False,
        used_fallback=analysis.used_fallback,
        ai_output_id=triage_out.id,
        started_at=started_at,
        completed_at=completed_at,
        evidence_summary=analysis.reason[:300] if analysis.reason else None,
    )

    reply_lang = (
        knowledge_assist.reply_language if knowledge_assist else None
    ) or effective_reply_code or persisted_code
    reply_provider = (
        knowledge_assist.provider if knowledge_assist else analysis.provider
    )
    reply_fallback = (
        knowledge_assist.used_fallback if knowledge_assist else analysis.used_fallback
    )
    reply_model = settings.llm_model if not reply_fallback else "deterministic_fallback"
    reply_prompt_ver = (
        "rag-v1"
        if payload.use_knowledge_base
        else (
            "multilingual-reply-v1"
            if (reply_lang and persisted_code and reply_lang != persisted_code)
            else "triage-v1"
        )
    )
    record_completed_ai_generation(
        db,
        ticket_id=saved.id,
        initiated_by_user_id=current_user.id,
        output_type=AIGenerationOutputType.REPLY_DRAFT,
        status=AIGenerationStatus.SUCCEEDED,
        provider=reply_provider,
        model_name=reply_model,
        template_version=reply_prompt_ver,
        input_language=persisted_code,
        output_language=reply_lang,
        translation_applied=bool(
            reply_lang and persisted_code and reply_lang != persisted_code
        ),
        rag_enabled=bool(payload.use_knowledge_base),
        used_fallback=reply_fallback,
        ai_output_id=reply_out.id,
        started_at=started_at,
        completed_at=completed_at,
        evidence_summary=(
            knowledge_assist.agent_note[:300]
            if knowledge_assist and knowledge_assist.agent_note
            else None
        ),
        sources=(knowledge_assist.sources if knowledge_assist else None),
    )

    if knowledge_assist is not None:
        knowledge_assist = knowledge_assist.model_copy(
            update={"ticket_id": saved.id, "ai_output_id": reply_out.id}
        )

    return TriageResponse(
        ticket_id=saved.id,
        created_at=_ensure_utc(saved.created_at),
        knowledge_assist=knowledge_assist,
        detected_language_code=saved.detected_language_code,
        detected_language_name=saved.detected_language_name,
        language_detected_at=_ensure_utc(detected_at),
        language_uncertain=detected.uncertain,
        triage_output_id=triage_out.id,
        reply_output_id=reply_out.id,
        **analysis.model_dump(),
    )
