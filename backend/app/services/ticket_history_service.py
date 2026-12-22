from datetime import datetime, timezone
import math

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.models.ticket_status_history import TicketStatusHistory
from app.models.user import User
from app.schemas.auth import UserRole
from app.schemas.ticket import (
    AssignedAgentSummary,
    TicketDetailResponse,
    TicketHistoryItem,
    TicketHistoryListResponse,
)
from app.schemas.triage import (
    TicketStatus,
    TicketTopic,
    TicketUrgency,
    TriageAnalysis,
    get_allowed_next_statuses,
)
from app.services.sla_service import (
    apply_initial_sla_to_ticket,
    can_record_ticket_first_response,
    evaluate_ticket_sla_snapshot,
)


class TicketAccessDeniedError(Exception):
    """Raised when a user attempts to access a ticket they are not permitted to view."""


def build_ticket_preview(ticket_text: str, max_length: int = 140) -> str:
    """Return a single-line truncated preview of the ticket text."""
    collapsed = " ".join(ticket_text.split())
    if len(collapsed) <= max_length:
        return collapsed
    return collapsed[: max_length - 1].rstrip() + "..."


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g., from SQLite in tests) to UTC-aware datetimes."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _ensure_utc_optional(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return _ensure_utc(dt)


def _to_assigned_summary(user: User | None) -> AssignedAgentSummary | None:
    if user is None:
        return None
    return AssignedAgentSummary(id=user.id, name=user.name, email=user.email)


def save_triaged_ticket(
    db: Session,
    ticket_text: str,
    analysis: TriageAnalysis,
    user_id: str,
    detected_language_code: str | None = None,
    detected_language_name: str | None = None,
    language_detected_at: datetime | None = None,
) -> Ticket:
    """Persist a triaged ticket owned by user_id along with its initial OPEN status history."""
    now = datetime.now(timezone.utc)
    record = Ticket(
        user_id=user_id,
        ticket_text=ticket_text,
        topic=analysis.topic.value,
        urgency=analysis.urgency.value,
        status=TicketStatus.OPEN.value,
        priority_score=analysis.priority_score,
        confidence=analysis.confidence,
        reason=analysis.reason,
        suggested_next_step=analysis.suggested_next_step,
        draft_reply=analysis.draft_reply,
        human_review_required=analysis.human_review_required,
        provider=analysis.provider,
        used_fallback=analysis.used_fallback,
        fallback_reason=analysis.fallback_reason,
        detected_language_code=detected_language_code,
        detected_language_name=detected_language_name,
        language_detected_at=language_detected_at,
        created_at=now,
        updated_at=now,
    )
    apply_initial_sla_to_ticket(db, record, created_at=now)
    db.add(record)
    db.flush()

    initial_history = TicketStatusHistory(
        ticket_id=record.id,
        old_status=None,
        new_status=TicketStatus.OPEN.value,
        changed_by_id=user_id,
        note="Ticket created",
        created_at=now,
    )
    db.add(initial_history)
    db.commit()
    db.refresh(record)
    return record


def list_ticket_history(
    db: Session,
    user_id: str,
    page: int = 1,
    page_size: int = 10,
    status: TicketStatus | None = None,
) -> TicketHistoryListResponse:
    """Return a paginated list of saved tickets created by user_id, ordered newest first."""
    conditions = [Ticket.user_id == user_id]
    if status is not None:
        conditions.append(Ticket.status == status.value)

    total = (
        db.scalar(select(func.count()).select_from(Ticket).where(*conditions))
        or 0
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    rows = db.execute(
        select(Ticket, User)
        .outerjoin(User, Ticket.assigned_to_id == User.id)
        .where(*conditions)
        .order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .offset(offset)
        .limit(page_size)
    ).all()

    items = []
    for row, assigned_user in rows:
        first_resp_sla, res_sla = evaluate_ticket_sla_snapshot(row)
        items.append(
            TicketHistoryItem(
                ticket_id=row.id,
                ticket_preview=build_ticket_preview(row.ticket_text),
                topic=TicketTopic(row.topic),
                urgency=TicketUrgency(row.urgency),
                status=TicketStatus(row.status),
                priority_score=row.priority_score,
                confidence=row.confidence,
                human_review_required=row.human_review_required,
                provider=row.provider,
                used_fallback=row.used_fallback,
                created_at=_ensure_utc(row.created_at),
                assigned_agent=_to_assigned_summary(assigned_user),
                assigned_at=_ensure_utc_optional(row.assigned_at),
                first_response_due_at=_ensure_utc_optional(row.first_response_due_at),
                resolution_due_at=_ensure_utc_optional(row.resolution_due_at),
                first_responded_at=_ensure_utc_optional(row.first_responded_at),
                first_response_sla_state=first_resp_sla.state,
                resolution_sla_state=res_sla.state,
                detected_language_code=row.detected_language_code,
                detected_language_name=row.detected_language_name,
            )
        )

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
    """Retrieve a stored ticket if permitted for caller (Admin, assigned Agent, or unassigned creator)."""
    row = db.get(Ticket, ticket_id)
    if row is None:
        return None

    if user_role != UserRole.ADMIN.value:
        if row.assigned_to_id is not None:
            if row.assigned_to_id != user_id:
                raise TicketAccessDeniedError(
                    "You do not have permission to access this ticket."
                )
        elif row.user_id != user_id:
            raise TicketAccessDeniedError(
                "You do not have permission to access this ticket."
            )

    assigned_user = db.get(User, row.assigned_to_id) if row.assigned_to_id else None
    current_status = TicketStatus(row.status)
    can_update = (
        user_role == UserRole.ADMIN.value
        or (row.assigned_to_id is not None and row.assigned_to_id == user_id)
    )
    first_resp_sla, res_sla = evaluate_ticket_sla_snapshot(row)

    return TicketDetailResponse(
        ticket_id=row.id,
        ticket_text=row.ticket_text,
        topic=TicketTopic(row.topic),
        urgency=TicketUrgency(row.urgency),
        status=current_status,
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
        updated_at=_ensure_utc(row.updated_at),
        assigned_agent=_to_assigned_summary(assigned_user),
        assigned_at=_ensure_utc_optional(row.assigned_at),
        can_update_status=can_update,
        allowed_next_statuses=get_allowed_next_statuses(current_status),
        first_response_due_at=_ensure_utc_optional(row.first_response_due_at),
        resolution_due_at=_ensure_utc_optional(row.resolution_due_at),
        first_responded_at=_ensure_utc_optional(row.first_responded_at),
        resolved_at=_ensure_utc_optional(row.resolved_at),
        first_response_sla_state=first_resp_sla.state,
        resolution_sla_state=res_sla.state,
        can_record_first_response=can_update,
        detected_language_code=row.detected_language_code,
        detected_language_name=row.detected_language_name,
        language_detected_at=_ensure_utc_optional(row.language_detected_at),
    )
