from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.permissions import require_active_user
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.sla import RecordFirstResponseResult, TicketSLAOverviewResponse
from app.schemas.ticket import (
    SampleTicketsResponse,
    TicketDetailResponse,
    TicketHistoryListResponse,
    TicketStatusCountsResponse,
    TicketStatusHistoryResponse,
    UpdateTicketStatusRequest,
    UpdateTicketStatusResponse,
)
from app.schemas.triage import TicketStatus
from app.services.evaluation_service import load_sample_tickets
from app.services.sla_service import (
    SLATicketAccessDeniedError,
    SLATicketNotFoundError,
    get_ticket_sla_overview,
    record_first_response,
)
from app.services.ticket_history_service import (
    TicketAccessDeniedError,
    get_ticket_detail,
    list_ticket_history,
)
from app.services.ticket_lifecycle_service import (
    InvalidStatusTransitionError,
    LifecycleTicketNotFoundError,
    StatusConflictError,
    TicketStatusPermissionError,
    get_scoped_status_counts,
    get_ticket_status_history,
    update_ticket_status,
)

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.get("/samples", response_model=SampleTicketsResponse)
async def get_sample_tickets(
    current_user: User = Depends(get_current_user),
) -> SampleTicketsResponse:
    """Return synthetic sample tickets and their expected labels."""
    tickets = load_sample_tickets()
    return SampleTicketsResponse(
        total=len(tickets),
        tickets=tickets,
        dataset_note=(
            "Synthetic dataset created for demonstration and MVP evaluation only; "
            "contains no real customer data."
        ),
    )


@router.get("/status-counts", response_model=TicketStatusCountsResponse)
def get_ticket_status_counts(
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> TicketStatusCountsResponse:
    """Return lifecycle status counts scoped by caller permissions (Admin=all, Agent=assigned)."""
    try:
        return get_scoped_status_counts(db=db, current_user=current_user)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.get("", response_model=TicketHistoryListResponse)
def get_ticket_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    status: TicketStatus | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TicketHistoryListResponse:
    """Return a paginated list of saved triaged tickets for the authenticated user."""
    try:
        return list_ticket_history(
            db=db,
            user_id=current_user.id,
            page=page,
            page_size=page_size,
            status=status,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.get("/{ticket_id}", response_model=TicketDetailResponse)
def get_saved_ticket(
    ticket_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TicketDetailResponse:
    """Return a single saved ticket authorized for the authenticated user."""
    try:
        ticket = get_ticket_detail(
            db=db,
            ticket_id=ticket_id,
            user_id=current_user.id,
            user_role=current_user.role,
        )
    except TicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc

    if ticket is None:
        raise HTTPException(
            status_code=404,
            detail=f"Ticket '{ticket_id}' was not found.",
        )
    return ticket


@router.get("/{ticket_id}/status-history", response_model=TicketStatusHistoryResponse)
def get_status_timeline(
    ticket_id: str,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> TicketStatusHistoryResponse:
    """Return chronological lifecycle status history for an authorized ticket."""
    try:
        return get_ticket_status_history(
            db=db,
            ticket_id=ticket_id,
            current_user=current_user,
        )
    except LifecycleTicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.patch("/{ticket_id}/status", response_model=UpdateTicketStatusResponse)
def patch_ticket_status(
    ticket_id: str,
    payload: UpdateTicketStatusRequest,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> UpdateTicketStatusResponse:
    """Validate and update a ticket's lifecycle status atomically."""
    check_expected = "expected_status" in payload.model_fields_set
    try:
        return update_ticket_status(
            db=db,
            ticket_id=ticket_id,
            new_status=payload.new_status,
            acting_user=current_user,
            note=payload.note,
            expected_status=payload.expected_status,
            check_expected=check_expected,
        )
    except LifecycleTicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TicketStatusPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except StatusConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except InvalidStatusTransitionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.get("/{ticket_id}/sla", response_model=TicketSLAOverviewResponse)
def get_ticket_sla(
    ticket_id: str,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> TicketSLAOverviewResponse:
    """Return SLA targets, states, and event history for an authorized ticket."""
    try:
        return get_ticket_sla_overview(
            db=db,
            ticket_id=ticket_id,
            current_user=current_user,
        )
    except SLATicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SLATicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.post("/{ticket_id}/first-response", response_model=RecordFirstResponseResult)
def post_ticket_first_response(
    ticket_id: str,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> RecordFirstResponseResult:
    """Explicitly and idempotently record first response for an authorized ticket."""
    try:
        return record_first_response(
            db=db,
            ticket_id=ticket_id,
            acting_user=current_user,
        )
    except SLATicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SLATicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc
