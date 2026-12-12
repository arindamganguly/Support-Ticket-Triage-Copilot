from datetime import datetime, timezone
import logging
import math

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.models.ticket import Ticket
from app.models.ticket_assignment_history import TicketAssignmentHistory
from app.models.user import User
from app.schemas.admin import AdminTicketItem, AdminTicketsListResponse
from app.schemas.assignment import (
    AgentTicketItem,
    AgentTicketsListResponse,
    AgentWorkloadItem,
    AgentWorkloadListResponse,
    AssignTicketResponse,
    AssignmentFilter,
    TicketAssignmentHistoryItem,
    TicketAssignmentHistoryResponse,
)
from app.schemas.auth import UserRole
from app.schemas.ticket import AssignedAgentSummary
from app.schemas.triage import (
    TERMINAL_TICKET_STATUSES,
    TicketStatus,
    TicketTopic,
    TicketUrgency,
)
from app.services.sla_service import evaluate_ticket_sla_snapshot
from app.services.ticket_history_service import (
    _ensure_utc,
    _ensure_utc_optional,
    build_ticket_preview,
)

logger = logging.getLogger("app.security")


class TicketNotFoundError(Exception):
    """Raised when a target ticket ID does not exist."""


class TargetAgentNotFoundError(Exception):
    """Raised when a target user ID for assignment does not exist."""


class InvalidAssignmentTargetError(Exception):
    """Raised when a target user is not an active, verified Agent."""


class AssignmentConflictError(Exception):
    """Raised on concurrent assignment conflict or non-assignable terminal status."""


def _escape_like_pattern(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


def _to_assigned_summary(user: User | None) -> AssignedAgentSummary | None:
    if user is None:
        return None
    return AssignedAgentSummary(id=user.id, name=user.name, email=user.email)


def _build_admin_ticket_item(
    ticket: Ticket,
    owner_user: User | None,
    assigned_user: User | None,
) -> AdminTicketItem:
    first_resp_sla, res_sla = evaluate_ticket_sla_snapshot(ticket)
    return AdminTicketItem(
        ticket_id=ticket.id,
        ticket_preview=build_ticket_preview(ticket.ticket_text),
        topic=TicketTopic(ticket.topic),
        urgency=TicketUrgency(ticket.urgency),
        status=TicketStatus(ticket.status),
        priority_score=ticket.priority_score,
        confidence=ticket.confidence,
        human_review_required=ticket.human_review_required,
        provider=ticket.provider,
        used_fallback=ticket.used_fallback,
        created_at=_ensure_utc(ticket.created_at),
        owner_id=ticket.user_id,
        owner_name=owner_user.name if owner_user else None,
        owner_email=owner_user.email if owner_user else None,
        assigned_to_id=ticket.assigned_to_id,
        assigned_agent=_to_assigned_summary(assigned_user),
        assigned_at=_ensure_utc_optional(ticket.assigned_at),
        first_response_due_at=_ensure_utc_optional(ticket.first_response_due_at),
        resolution_due_at=_ensure_utc_optional(ticket.resolution_due_at),
        first_responded_at=_ensure_utc_optional(ticket.first_responded_at),
        first_response_sla_state=first_resp_sla.state,
        resolution_sla_state=res_sla.state,
    )


def list_admin_tickets_filtered(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 10,
    assignment: AssignmentFilter = AssignmentFilter.ALL,
    status: TicketStatus | None = None,
    urgency: TicketUrgency | None = None,
    assigned_to_id: str | None = None,
    search: str | None = None,
) -> AdminTicketsListResponse:
    """Return paginated tickets for Admin oversight with filtering and search."""
    conditions = []

    if assignment == AssignmentFilter.ASSIGNED:
        conditions.append(Ticket.assigned_to_id.is_not(None))
    elif assignment == AssignmentFilter.UNASSIGNED:
        conditions.append(Ticket.assigned_to_id.is_(None))

    if status is not None:
        conditions.append(Ticket.status == status.value)

    if urgency is not None:
        conditions.append(Ticket.urgency == urgency.value)

    if assigned_to_id is not None and assigned_to_id.strip():
        conditions.append(Ticket.assigned_to_id == assigned_to_id.strip())

    if search is not None and search.strip():
        pattern = f"%{_escape_like_pattern(search.strip())}%"
        conditions.append(
            or_(
                Ticket.id.ilike(pattern, escape="\\"),
                Ticket.ticket_text.ilike(pattern, escape="\\"),
            )
        )

    total_stmt = select(func.count()).select_from(Ticket)
    if conditions:
        total_stmt = total_stmt.where(*conditions)
    total = db.scalar(total_stmt) or 0
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    owner_user = aliased(User)
    assigned_user = aliased(User)

    rows_stmt = (
        select(Ticket, owner_user, assigned_user)
        .outerjoin(owner_user, Ticket.user_id == owner_user.id)
        .outerjoin(assigned_user, Ticket.assigned_to_id == assigned_user.id)
    )
    if conditions:
        rows_stmt = rows_stmt.where(*conditions)

    rows = db.execute(
        rows_stmt.order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .offset(offset)
        .limit(page_size)
    ).all()

    items = [
        _build_admin_ticket_item(ticket, owner, assignee)
        for ticket, owner, assignee in rows
    ]

    return AdminTicketsListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def assign_ticket_to_agent(
    db: Session,
    *,
    ticket_id: str,
    agent_id: str,
    acting_admin: User,
    expected_assigned_to_id: str | None = None,
    check_expected: bool = False,
) -> AssignTicketResponse:
    """Atomically assign or reassign an eligible ticket to an active verified Agent."""
    ticket_stmt = select(Ticket).where(Ticket.id == ticket_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        ticket_stmt = ticket_stmt.with_for_update()

    ticket = db.scalar(ticket_stmt)
    if ticket is None:
        raise TicketNotFoundError(f"Ticket '{ticket_id}' was not found.")

    if ticket.status in TERMINAL_TICKET_STATUSES:
        raise AssignmentConflictError(
            f"Tickets in '{ticket.status}' status cannot be assigned or reassigned."
        )

    if check_expected and ticket.assigned_to_id != expected_assigned_to_id:
        raise AssignmentConflictError(
            "This ticket's assignment changed since you loaded it. Refresh and try again."
        )

    target_agent = db.get(User, agent_id)
    if target_agent is None:
        raise TargetAgentNotFoundError(f"Agent '{agent_id}' was not found.")

    if target_agent.role != UserRole.AGENT.value:
        raise InvalidAssignmentTargetError(
            "Tickets can only be assigned to users with the 'agent' role."
        )
    if not target_agent.is_active:
        raise InvalidAssignmentTargetError(
            "Cannot assign a ticket to a disabled user account."
        )
    if not target_agent.is_verified:
        raise InvalidAssignmentTargetError(
            "Cannot assign a ticket to an unverified user account."
        )

    owner_user = db.get(User, ticket.user_id) if ticket.user_id else None

    # Avoid creating duplicate assignment history records on repeated identical clicks
    if ticket.assigned_to_id == target_agent.id:
        return AssignTicketResponse(
            message=f"Ticket is already assigned to {target_agent.name}.",
            changed=False,
            assignment_history_id=None,
            ticket=_build_admin_ticket_item(ticket, owner_user, target_agent),
        )

    now = datetime.now(timezone.utc)
    previous_agent_id = ticket.assigned_to_id

    history_entry = TicketAssignmentHistory(
        ticket_id=ticket.id,
        from_agent_id=previous_agent_id,
        to_agent_id=target_agent.id,
        changed_by_id=acting_admin.id,
        changed_at=now,
    )

    try:
        ticket.assigned_to_id = target_agent.id
        ticket.assigned_by_id = acting_admin.id
        ticket.assigned_at = now
        db.add(history_entry)
        db.flush()
        db.commit()
        db.refresh(ticket)
    except Exception:
        db.rollback()
        raise

    logger.info(
        "Ticket assignment updated: ticket_id=%s actor_id=%s from_agent_id=%s to_agent_id=%s history_id=%s",
        ticket.id,
        acting_admin.id,
        previous_agent_id or "none",
        target_agent.id,
        history_entry.id,
    )

    action_word = "Reassigned" if previous_agent_id else "Assigned"
    return AssignTicketResponse(
        message=f"{action_word} ticket to {target_agent.name}.",
        changed=True,
        assignment_history_id=history_entry.id,
        ticket=_build_admin_ticket_item(ticket, owner_user, target_agent),
    )


def get_ticket_assignment_history(
    db: Session,
    *,
    ticket_id: str,
) -> TicketAssignmentHistoryResponse:
    """Return chronological assignment history entries for one ticket."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise TicketNotFoundError(f"Ticket '{ticket_id}' was not found.")

    from_user = aliased(User)
    to_user = aliased(User)
    actor_user = aliased(User)

    rows = db.execute(
        select(TicketAssignmentHistory, from_user, to_user, actor_user)
        .outerjoin(from_user, TicketAssignmentHistory.from_agent_id == from_user.id)
        .join(to_user, TicketAssignmentHistory.to_agent_id == to_user.id)
        .join(actor_user, TicketAssignmentHistory.changed_by_id == actor_user.id)
        .where(TicketAssignmentHistory.ticket_id == ticket_id)
        .order_by(
            TicketAssignmentHistory.changed_at.desc(),
            TicketAssignmentHistory.id.desc(),
        )
    ).all()

    items = [
        TicketAssignmentHistoryItem(
            id=entry.id,
            ticket_id=entry.ticket_id,
            from_agent=_to_assigned_summary(prev_agent),
            to_agent=AssignedAgentSummary(
                id=next_agent.id,
                name=next_agent.name,
                email=next_agent.email,
            ),
            changed_by=AssignedAgentSummary(
                id=actor.id,
                name=actor.name,
                email=actor.email,
            ),
            changed_at=_ensure_utc(entry.changed_at),
        )
        for entry, prev_agent, next_agent, actor in rows
    ]
    return TicketAssignmentHistoryResponse(items=items)


def _workload_select_columns():
    active_case = func.coalesce(
        func.sum(
            case(
                (
                    and_(
                        Ticket.id.is_not(None),
                        Ticket.status.notin_(TERMINAL_TICKET_STATUSES),
                    ),
                    1,
                ),
                else_=0,
            )
        ),
        0,
    ).label("active_ticket_count")
    open_case = func.coalesce(
        func.sum(case((Ticket.status == TicketStatus.OPEN.value, 1), else_=0)),
        0,
    ).label("open_count")
    in_progress_case = func.coalesce(
        func.sum(case((Ticket.status == TicketStatus.IN_PROGRESS.value, 1), else_=0)),
        0,
    ).label("in_progress_count")
    waiting_case = func.coalesce(
        func.sum(
            case((Ticket.status == TicketStatus.WAITING_FOR_CUSTOMER.value, 1), else_=0)
        ),
        0,
    ).label("waiting_for_customer_count")
    total_case = func.count(Ticket.id).label("total_assigned_count")
    return active_case, open_case, in_progress_case, waiting_case, total_case


def get_all_agents_workload(db: Session) -> AgentWorkloadListResponse:
    """Compute active workload and status breakdowns for all active verified Agents in SQL."""
    active_col, open_col, in_progress_col, waiting_col, total_col = _workload_select_columns()

    rows = db.execute(
        select(
            User.id,
            User.name,
            User.email,
            active_col,
            open_col,
            in_progress_col,
            waiting_col,
            total_col,
        )
        .outerjoin(Ticket, Ticket.assigned_to_id == User.id)
        .where(
            User.role == UserRole.AGENT.value,
            User.is_active.is_(True),
            User.is_verified.is_(True),
        )
        .group_by(User.id, User.name, User.email)
        .order_by(User.name.asc(), User.email.asc())
    ).all()

    items = [
        AgentWorkloadItem(
            agent_id=row.id,
            name=row.name,
            email=row.email,
            active_ticket_count=int(row.active_ticket_count or 0),
            open_count=int(row.open_count or 0),
            in_progress_count=int(row.in_progress_count or 0),
            waiting_for_customer_count=int(row.waiting_for_customer_count or 0),
            total_assigned_count=int(row.total_assigned_count or 0),
        )
        for row in rows
    ]
    return AgentWorkloadListResponse(items=items)


def get_agent_workload(db: Session, *, user_id: str) -> AgentWorkloadItem:
    """Compute active workload and status breakdowns for one authenticated user in SQL."""
    active_col, open_col, in_progress_col, waiting_col, total_col = _workload_select_columns()

    row = db.execute(
        select(
            User.id,
            User.name,
            User.email,
            active_col,
            open_col,
            in_progress_col,
            waiting_col,
            total_col,
        )
        .outerjoin(Ticket, Ticket.assigned_to_id == User.id)
        .where(User.id == user_id)
        .group_by(User.id, User.name, User.email)
    ).one()

    return AgentWorkloadItem(
        agent_id=row.id,
        name=row.name,
        email=row.email,
        active_ticket_count=int(row.active_ticket_count or 0),
        open_count=int(row.open_count or 0),
        in_progress_count=int(row.in_progress_count or 0),
        waiting_for_customer_count=int(row.waiting_for_customer_count or 0),
        total_assigned_count=int(row.total_assigned_count or 0),
    )


def list_agent_assigned_tickets(
    db: Session,
    *,
    user_id: str,
    page: int = 1,
    page_size: int = 10,
    status: TicketStatus | None = None,
    urgency: TicketUrgency | None = None,
    search: str | None = None,
) -> AgentTicketsListResponse:
    """Return paginated tickets strictly assigned to user_id."""
    conditions = [Ticket.assigned_to_id == user_id]

    if status is not None:
        conditions.append(Ticket.status == status.value)

    if urgency is not None:
        conditions.append(Ticket.urgency == urgency.value)

    if search is not None and search.strip():
        pattern = f"%{_escape_like_pattern(search.strip())}%"
        conditions.append(
            or_(
                Ticket.id.ilike(pattern, escape="\\"),
                Ticket.ticket_text.ilike(pattern, escape="\\"),
            )
        )

    total = db.scalar(select(func.count()).select_from(Ticket).where(*conditions)) or 0
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    rows = db.scalars(
        select(Ticket)
        .where(*conditions)
        .order_by(Ticket.assigned_at.desc(), Ticket.created_at.desc(), Ticket.id.desc())
        .offset(offset)
        .limit(page_size)
    ).all()

    items = []
    for row in rows:
        first_resp_sla, res_sla = evaluate_ticket_sla_snapshot(row)
        items.append(
            AgentTicketItem(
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
                assigned_at=_ensure_utc_optional(row.assigned_at),
                first_response_due_at=_ensure_utc_optional(row.first_response_due_at),
                resolution_due_at=_ensure_utc_optional(row.resolution_due_at),
                first_responded_at=_ensure_utc_optional(row.first_responded_at),
                first_response_sla_state=first_resp_sla.state,
                resolution_sla_state=res_sla.state,
            )
        )

    return AgentTicketsListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )
