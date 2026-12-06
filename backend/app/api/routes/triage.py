from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.triage import TriageRequest, TriageResponse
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
) -> TriageResponse:
    """Classify a single customer support ticket, persist it for the current user, and return it."""
    analysis = await service.triage_ticket(payload.ticket_text)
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

    return TriageResponse(
        ticket_id=saved.id,
        created_at=_ensure_utc(saved.created_at),
        **analysis.model_dump(),
    )
