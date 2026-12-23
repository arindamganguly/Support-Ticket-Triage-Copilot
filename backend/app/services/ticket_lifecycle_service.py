from datetime import datetime, timezone
import logging

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.models.ticket_status_history import TicketStatusHistory
from app.models.user import User
from app.schemas.auth import UserRole
from app.schemas.ticket import (
    StatusHistoryActorSummary,
    TicketStatusCountsResponse,
    TicketStatusHistoryItem,
    TicketStatusHistoryResponse,
    UpdateTicketStatusResponse,
)
from app.schemas.triage import TicketStatus
from app.services.sla_service import handle_ticket_status_sla_transition
from app.services.ticket_history_service import (
    TicketAccessDeniedError,
    _ensure_utc,
)

logger = logging.getLogger("app.security")

ALLOWED_STATUS_TRANSITIONS: dict[TicketStatus, tuple[TicketStatus, ...]] = {
    TicketStatus.OPEN: (
        TicketStatus.IN_PROGRESS,
        TicketStatus.CLOSED,
    ),
    TicketStatus.IN_PROGRESS: (
        TicketStatus.WAITING_FOR_CUSTOMER,
        TicketStatus.RESOLVED,
        TicketStatus.OPEN,
    ),
    TicketStatus.WAITING_FOR_CUSTOMER: (
        TicketStatus.IN_PROGRESS,
        TicketStatus.RESOLVED,
        TicketStatus.OPEN,
    ),
    TicketStatus.RESOLVED: (
        TicketStatus.CLOSED,
        TicketStatus.IN_PROGRESS,
    ),
    TicketStatus.CLOSED: (TicketStatus.OPEN,),
}

STATUS_DISPLAY_LABELS: dict[TicketStatus, str] = {
    TicketStatus.OPEN: "Open",
    TicketStatus.IN_PROGRESS: "In Progress",
    TicketStatus.WAITING_FOR_CUSTOMER: "Waiting for Customer",
    TicketStatus.RESOLVED: "Resolved",
    TicketStatus.CLOSED: "Closed",
}


class LifecycleTicketNotFoundError(Exception):
    """Raised when a target ticket ID does not exist."""


class TicketStatusPermissionError(Exception):
    """Raised when a user lacks permission to update or view a ticket status."""


class InvalidStatusTransitionError(Exception):
    """Raised when a requested transition or required note violates lifecycle rules."""


class StatusConflictError(Exception):
    """Raised when ticket status changed concurrently before update."""


def get_allowed_next_statuses(current_status: TicketStatus | str) -> list[TicketStatus]:
    """Return allowed target statuses for the given ticket status."""
    parsed = (
        current_status
        if isinstance(current_status, TicketStatus)
        else TicketStatus(current_status)
    )
    return list(ALLOWED_STATUS_TRANSITIONS.get(parsed, ()))


def can_user_update_ticket_status(ticket: Ticket, user: User) -> bool:
    """Return True if user is an Admin or the Agent currently assigned to the ticket."""
    if user.role == UserRole.ADMIN.value:
        return True
    return ticket.assigned_to_id is not None and ticket.assigned_to_id == user.id


def can_user_view_ticket(ticket: Ticket, user: User) -> bool:
    """Return True if user may inspect ticket details and status history."""
    if user.role == UserRole.ADMIN.value:
        return True
    if ticket.assigned_to_id is not None:
        return ticket.assigned_to_id == user.id
    return ticket.user_id == user.id


def _to_actor_summary(user: User) -> StatusHistoryActorSummary:
    return StatusHistoryActorSummary(
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
    )


def get_ticket_status_history(
    db: Session,
    *,
    ticket_id: str,
    current_user: User,
) -> TicketStatusHistoryResponse:
    """Return chronological status timeline for an authorized ticket."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{ticket_id}' was not found.")

    if not can_user_view_ticket(ticket, current_user):
        raise TicketAccessDeniedError(
            "You do not have permission to view this ticket's status history."
        )

    rows = db.execute(
        select(TicketStatusHistory, User)
        .join(User, TicketStatusHistory.changed_by_id == User.id)
        .where(TicketStatusHistory.ticket_id == ticket_id)
        .order_by(
            TicketStatusHistory.created_at.asc(),
            TicketStatusHistory.id.asc(),
        )
    ).all()

    current_status = TicketStatus(ticket.status)
    items = [
        TicketStatusHistoryItem(
            id=entry.id,
            ticket_id=entry.ticket_id,
            old_status=TicketStatus(entry.old_status) if entry.old_status else None,
            new_status=TicketStatus(entry.new_status),
            changed_by=_to_actor_summary(actor),
            note=entry.note,
            created_at=_ensure_utc(entry.created_at),
        )
        for entry, actor in rows
    ]

    return TicketStatusHistoryResponse(
        ticket_id=ticket.id,
        current_status=current_status,
        allowed_next_statuses=get_allowed_next_statuses(current_status),
        can_update_status=can_user_update_ticket_status(ticket, current_user),
        items=items,
    )


def update_ticket_status(
    db: Session,
    *,
    ticket_id: str,
    new_status: TicketStatus,
    acting_user: User,
    note: str | None = None,
    expected_status: TicketStatus | None = None,
    check_expected: bool = False,
) -> UpdateTicketStatusResponse:
    """Validate and apply an atomic ticket status transition with mandatory history."""
    ticket_stmt = select(Ticket).where(Ticket.id == ticket_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        ticket_stmt = ticket_stmt.with_for_update()

    ticket = db.scalar(ticket_stmt)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{ticket_id}' was not found.")

    if not can_user_update_ticket_status(ticket, acting_user):
        if ticket.assigned_to_id is None:
            raise TicketStatusPermissionError(
                "Only an administrator can update the status of an unassigned ticket."
            )
        raise TicketStatusPermissionError(
            "Only an administrator or the assigned agent can update this ticket's status."
        )

    current_status = TicketStatus(ticket.status)

    if check_expected and expected_status is not None and current_status != expected_status:
        raise StatusConflictError(
            "Ticket status changed since you opened it. Refresh and try again."
        )

    if new_status == current_status:
        raise InvalidStatusTransitionError(
            f"Ticket is already in '{STATUS_DISPLAY_LABELS[current_status]}' status."
        )

    allowed_targets = ALLOWED_STATUS_TRANSITIONS.get(current_status, ())
    if new_status not in allowed_targets:
        allowed_labels = ", ".join(STATUS_DISPLAY_LABELS[s] for s in allowed_targets)
        raise InvalidStatusTransitionError(
            f"Cannot change status from '{STATUS_DISPLAY_LABELS[current_status]}' "
            f"to '{STATUS_DISPLAY_LABELS[new_status]}'. Allowed transitions: {allowed_labels}."
        )

    cleaned_note = note.strip() if note and note.strip() else None

    if new_status == TicketStatus.WAITING_FOR_CUSTOMER and not cleaned_note:
        raise InvalidStatusTransitionError(
            "A note describing what information is needed from the customer is required."
        )

    if current_status == TicketStatus.CLOSED and new_status == TicketStatus.OPEN and not cleaned_note:
        raise InvalidStatusTransitionError(
            "A reason is required to reopen a closed ticket."
        )

    now = datetime.now(timezone.utc)
    history_entry = TicketStatusHistory(
        ticket_id=ticket.id,
        old_status=current_status.value,
        new_status=new_status.value,
        changed_by_id=acting_user.id,
        note=cleaned_note,
        created_at=now,
    )

    try:
        ticket.status = new_status.value
        ticket.updated_at = now
        handle_ticket_status_sla_transition(
            db,
            ticket=ticket,
            old_status=current_status,
            new_status=new_status,
            acting_user=acting_user,
            occurred_at=now,
        )
        if current_status in {TicketStatus.RESOLVED, TicketStatus.CLOSED} and new_status not in {
            TicketStatus.RESOLVED,
            TicketStatus.CLOSED,
        }:
            from app.services.feedback_service import (
                invalidate_active_feedback_tokens_on_reopen,
            )

            invalidate_active_feedback_tokens_on_reopen(
                db,
                ticket_id=ticket.id,
                acting_user_id=acting_user.id,
                occurred_at=now,
            )
        db.add(history_entry)
        db.flush()
        db.commit()
        db.refresh(ticket)
    except Exception:
        db.rollback()
        raise

    logger.info(
        "Ticket status updated: ticket_id=%s actor_id=%s actor_role=%s old_status=%s new_status=%s history_id=%s",
        ticket.id,
        acting_user.id,
        acting_user.role,
        current_status.value,
        new_status.value,
        history_entry.id,
    )

    return UpdateTicketStatusResponse(
        message=f"Updated ticket status to {STATUS_DISPLAY_LABELS[new_status]}.",
        ticket_id=ticket.id,
        status=new_status,
        updated_at=_ensure_utc(ticket.updated_at),
        allowed_next_statuses=get_allowed_next_statuses(new_status),
        history_entry=TicketStatusHistoryItem(
            id=history_entry.id,
            ticket_id=ticket.id,
            old_status=current_status,
            new_status=new_status,
            changed_by=_to_actor_summary(acting_user),
            note=history_entry.note,
            created_at=_ensure_utc(history_entry.created_at),
        ),
    )


def get_scoped_status_counts(
    db: Session,
    *,
    current_user: User,
) -> TicketStatusCountsResponse:
    """Return SQL-aggregated lifecycle status counts scoped to caller permissions."""
    stmt = select(
        func.coalesce(
            func.sum(case((Ticket.status == TicketStatus.OPEN.value, 1), else_=0)),
            0,
        ).label("open_count"),
        func.coalesce(
            func.sum(case((Ticket.status == TicketStatus.IN_PROGRESS.value, 1), else_=0)),
            0,
        ).label("in_progress_count"),
        func.coalesce(
            func.sum(
                case((Ticket.status == TicketStatus.WAITING_FOR_CUSTOMER.value, 1), else_=0)
            ),
            0,
        ).label("waiting_count"),
        func.coalesce(
            func.sum(case((Ticket.status == TicketStatus.RESOLVED.value, 1), else_=0)),
            0,
        ).label("resolved_count"),
        func.coalesce(
            func.sum(case((Ticket.status == TicketStatus.CLOSED.value, 1), else_=0)),
            0,
        ).label("closed_count"),
        func.count(Ticket.id).label("total_count"),
    ).select_from(Ticket)

    is_admin = current_user.role == UserRole.ADMIN.value
    if not is_admin:
        stmt = stmt.where(Ticket.assigned_to_id == current_user.id)

    row = db.execute(stmt).one()
    return TicketStatusCountsResponse(
        open=int(row.open_count or 0),
        in_progress=int(row.in_progress_count or 0),
        waiting_for_customer=int(row.waiting_count or 0),
        resolved=int(row.resolved_count or 0),
        closed=int(row.closed_count or 0),
        total=int(row.total_count or 0),
        scope="all" if is_admin else "assigned",
    )
