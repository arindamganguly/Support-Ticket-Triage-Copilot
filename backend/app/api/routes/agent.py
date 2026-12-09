from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.permissions import require_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.assignment import AgentTicketsListResponse, AgentWorkloadItem
from app.schemas.triage import TicketStatus, TicketUrgency
from app.services.ticket_assignment_service import (
    get_agent_workload,
    list_agent_assigned_tickets,
)

router = APIRouter(prefix="/agent", tags=["agent"])


@router.get("/tickets", response_model=AgentTicketsListResponse)
def get_my_assigned_tickets(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    status: TicketStatus | None = Query(default=None),
    urgency: TicketUrgency | None = Query(default=None),
    search: str | None = Query(default=None, max_length=200),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> AgentTicketsListResponse:
    """Return tickets currently assigned to the authenticated user."""
    try:
        return list_agent_assigned_tickets(
            db=db,
            user_id=current_user.id,
            page=page,
            page_size=page_size,
            status=status,
            urgency=urgency,
            search=search,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.get("/workload", response_model=AgentWorkloadItem)
def get_my_workload(
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> AgentWorkloadItem:
    """Return database-calculated assigned ticket workload for the authenticated user."""
    try:
        return get_agent_workload(db=db, user_id=current_user.id)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc
