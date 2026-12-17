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
    """Classify a single customer support ticket, persist it for the current user, and optionally ground reply with KB."""
    analysis = await service.triage_ticket(payload.ticket_text)
    knowledge_assist = None
    if payload.use_knowledge_base:
        try:
            knowledge_assist = await generate_knowledge_assisted_reply(
                db,
                ticket_text=payload.ticket_text,
                ticket_topic=analysis.topic.value,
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
        )
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc

    if knowledge_assist is not None:
        knowledge_assist = knowledge_assist.model_copy(update={"ticket_id": saved.id})

    return TriageResponse(
        ticket_id=saved.id,
        created_at=_ensure_utc(saved.created_at),
        knowledge_assist=knowledge_assist,
        **analysis.model_dump(),
    )
