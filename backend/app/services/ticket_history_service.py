from datetime import datetime, timezone
import math

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.schemas.auth import UserRole
from app.schemas.ticket import (
    TicketDetailResponse,
    TicketHistoryItem,
    TicketHistoryListResponse,
)
from app.schemas.triage import TicketTopic, TicketUrgency, TriageAnalysis


class TicketAccessDeniedError(Exception):
    """Raised when a user attempts to access a ticket owned by another user."""


def build_ticket_preview(ticket_text: str, max_length: int = 140) -> str:
    """Return a single-line truncated preview of the ticket text."""
    collapsed = " ".join(ticket_text.split())
    if len(collapsed) <= max_length:
        return collapsed
    return collapsed[: max_length - 1].rstrip() + "…"


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g., from SQLite in tests) to UTC-aware datetimes."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def save_triaged_ticket(
    db: Session,
    ticket_text: str,
    analysis: TriageAnalysis,
    user_id: str,
) -> Ticket:
    """Persist a triaged ticket owned by user_id and its validated AI result."""
    record = Ticket(
        user_id=user_id,
        ticket_text=ticket_text,
        topic=analysis.topic.value,
        urgency=analysis.urgency.value,
        priority_score=analysis.priority_score,
        confidence=analysis.confidence,
        reason=analysis.reason,
        suggested_next_step=analysis.suggested_next_step,
        draft_reply=analysis.draft_reply,
        human_review_required=analysis.human_review_required,
        provider=analysis.provider,
        used_fallback=analysis.used_fallback,
        fallback_reason=analysis.fallback_reason,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_ticket_history(
    db: Session,
    user_id: str,
    page: int = 1,
    page_size: int = 10,
) -> TicketHistoryListResponse:
    """Return a paginated list of saved tickets owned by user_id, ordered newest first."""
    total = (
        db.scalar(
            select(func.count()).select_from(Ticket).where(Ticket.user_id == user_id)
        )
        or 0
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    rows = db.scalars(
        select(Ticket)
        .where(Ticket.user_id == user_id)
        .order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .offset(offset)
        .limit(page_size)
    ).all()

    items = [
        TicketHistoryItem(
            ticket_id=row.id,
            ticket_preview=build_ticket_preview(row.ticket_text),
            topic=TicketTopic(row.topic),
            urgency=TicketUrgency(row.urgency),
            priority_score=row.priority_score,
            confidence=row.confidence,
            human_review_required=row.human_review_required,
            provider=row.provider,
            used_fallback=row.used_fallback,
            created_at=_ensure_utc(row.created_at),
        )
        for row in rows
    ]

    return TicketHistoryListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_ticket_detail(
    db: Session,
    ticket_id: str,
    user_id: str,
    user_role: str = UserRole.AGENT.value,
) -> TicketDetailResponse | None:
    """Retrieve a stored ticket if owned by user_id or requested by an Admin."""
    row = db.get(Ticket, ticket_id)
    if row is None:
        return None
    if user_role != UserRole.ADMIN.value and row.user_id != user_id:
        raise TicketAccessDeniedError("You do not have permission to access this ticket.")

    return TicketDetailResponse(
        ticket_id=row.id,
        ticket_text=row.ticket_text,
        topic=TicketTopic(row.topic),
        urgency=TicketUrgency(row.urgency),
        priority_score=row.priority_score,
        confidence=row.confidence,
        reason=row.reason,
        suggested_next_step=row.suggested_next_step,
        draft_reply=row.draft_reply,
        human_review_required=row.human_review_required,
        provider=row.provider,
        used_fallback=row.used_fallback,
        fallback_reason=row.fallback_reason,
        created_at=_ensure_utc(row.created_at),
    )
