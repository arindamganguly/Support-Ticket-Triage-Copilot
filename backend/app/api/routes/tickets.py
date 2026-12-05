from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ticket import (
    SampleTicketsResponse,
    TicketDetailResponse,
    TicketHistoryListResponse,
)
from app.services.evaluation_service import load_sample_tickets
from app.services.ticket_history_service import get_ticket_detail, list_ticket_history

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.get("/samples", response_model=SampleTicketsResponse)
async def get_sample_tickets() -> SampleTicketsResponse:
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


@router.get("", response_model=TicketHistoryListResponse)
def get_ticket_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> TicketHistoryListResponse:
    """Return a paginated list of saved triaged tickets ordered newest first."""
    try:
        return list_ticket_history(db=db, page=page, page_size=page_size)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.get("/{ticket_id}", response_model=TicketDetailResponse)
def get_saved_ticket(
    ticket_id: str,
    db: Session = Depends(get_db),
) -> TicketDetailResponse:
    """Return a single saved ticket and its stored triage result."""
    try:
        ticket = get_ticket_detail(db=db, ticket_id=ticket_id)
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
