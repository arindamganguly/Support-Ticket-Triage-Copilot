from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.permissions import require_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.audit import (
    ActivityCategoryFilter,
    AIGenerationItem,
    AIGenerationOutputType,
    AIGenerationSourcesResponse,
    AIGenerationStatus,
    TicketActivityResponse,
    TicketAIGenerationsResponse,
)
from app.services.ai_audit_service import (
    get_ai_generation_detail,
    get_ai_generation_sources,
    get_ticket_activity_timeline,
    list_ticket_ai_generations,
)
from app.services.ticket_history_service import TicketAccessDeniedError
from app.services.ticket_lifecycle_service import LifecycleTicketNotFoundError

router = APIRouter(tags=["ai-audit-trail"])

_DB_UNAVAILABLE_DETAIL = (
    "Database unavailable. Confirm PostgreSQL is running and migrations are applied."
)


@router.get(
    "/tickets/{ticket_id}/activity",
    response_model=TicketActivityResponse,
)
def get_unified_ticket_activity(
    ticket_id: str,
    category: ActivityCategoryFilter = Query(default=ActivityCategoryFilter.ALL),
    sort: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> TicketActivityResponse:
    """Return a unified, deduplicated, paginated ticket timeline with RBAC enforcement."""
    try:
        return get_ticket_activity_timeline(
            db,
            ticket_id=ticket_id,
            current_user=current_user,
            category=category,
            sort=sort,
            page=page,
            page_size=page_size,
        )
    except LifecycleTicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/tickets/{ticket_id}/ai-generations",
    response_model=TicketAIGenerationsResponse,
)
def list_ticket_generations(
    ticket_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    output_type: AIGenerationOutputType | None = Query(default=None),
    status: AIGenerationStatus | None = Query(default=None),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> TicketAIGenerationsResponse:
    """List paginated AI generation audit records for a permitted ticket."""
    try:
        return list_ticket_ai_generations(
            db,
            ticket_id=ticket_id,
            current_user=current_user,
            page=page,
            page_size=page_size,
            output_type=output_type,
            status=status,
        )
    except LifecycleTicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/ai-generations/{generation_id}",
    response_model=AIGenerationItem,
)
def get_generation_audit_detail(
    generation_id: str,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> AIGenerationItem:
    """Return safe audit metadata for a single AI generation record."""
    try:
        return get_ai_generation_detail(
            db,
            generation_id=generation_id,
            current_user=current_user,
        )
    except LifecycleTicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/ai-generations/{generation_id}/sources",
    response_model=AIGenerationSourcesResponse,
)
def get_generation_sources_detail(
    generation_id: str,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> AIGenerationSourcesResponse:
    """Return permitted Knowledge Base source references linked to one AI generation."""
    try:
        return get_ai_generation_sources(
            db,
            generation_id=generation_id,
            current_user=current_user,
        )
    except LifecycleTicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc
