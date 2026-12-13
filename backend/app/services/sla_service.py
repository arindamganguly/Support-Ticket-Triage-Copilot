from datetime import datetime, timedelta, timezone
import logging
import math

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.sla_policy import SLAPolicy
from app.models.ticket import Ticket
from app.models.ticket_sla_event import TicketSLAEvent
from app.models.user import User
from app.schemas.auth import UserRole
from app.schemas.sla import (
    AdminSLASummaryResponse,
    RecordFirstResponseResult,
    SLAPoliciesListResponse,
    SLAPolicyItem,
    SLAState,
    SLATargetStatus,
    SLATargetType,
    TicketSLAEventItem,
    TicketSLAOverviewResponse,
    UpdateSLAPolicyRequest,
)
from app.schemas.triage import TicketStatus, TicketUrgency

logger = logging.getLogger("app.security")

# Project defaults by urgency tier (not claimed as universal industry standards).
DEFAULT_SLA_TARGETS: dict[TicketUrgency, tuple[int, int, int]] = {
    TicketUrgency.CRITICAL: (15, 240, 20),
    TicketUrgency.HIGH: (60, 480, 20),
    TicketUrgency.MEDIUM: (240, 1440, 20),
    TicketUrgency.LOW: (480, 4320, 20),
}

URGENCY_SORT_ORDER: dict[str, int] = {
    TicketUrgency.CRITICAL.value: 0,
    TicketUrgency.HIGH.value: 1,
    TicketUrgency.MEDIUM.value: 2,
    TicketUrgency.LOW.value: 3,
}


class SLAPolicyNotFoundError(Exception):
    """Raised when an SLA policy for the given urgency tier does not exist."""


class SLATicketNotFoundError(Exception):
    """Raised when a target ticket ID does not exist."""


class SLATicketAccessDeniedError(Exception):
    """Raised when a user lacks permission to view or record SLA data on a ticket."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_policy_item(policy: SLAPolicy) -> SLAPolicyItem:
    return SLAPolicyItem(
        id=policy.id,
        urgency=TicketUrgency(policy.urgency),
        first_response_minutes=policy.first_response_minutes,
        resolution_minutes=policy.resolution_minutes,
        warning_threshold_percent=policy.warning_threshold_percent,
        is_active=policy.is_active,
        created_at=_normalize_utc(policy.created_at) or _utc_now(),
        updated_at=_normalize_utc(policy.updated_at) or _utc_now(),
    )


def _to_event_item(event: TicketSLAEvent) -> TicketSLAEventItem:
    return TicketSLAEventItem(
        id=event.id,
        ticket_id=event.ticket_id,
        event_type=event.event_type,
        target_type=SLATargetType(event.target_type),
        old_state=event.old_state,
        new_state=event.new_state,
        occurred_at=_normalize_utc(event.occurred_at) or _utc_now(),
        details=event.details,
    )


def ensure_default_sla_policies(db: Session) -> dict[str, SLAPolicy]:
    """Seed any missing default SLA policy rows idempotently."""
    existing = db.scalars(select(SLAPolicy)).all()
    by_urgency = {row.urgency: row for row in existing}
    created_any = False

    now = _utc_now()
    for urgency_enum, (resp_min, res_min, warn_pct) in DEFAULT_SLA_TARGETS.items():
        if urgency_enum.value not in by_urgency:
            policy = SLAPolicy(
                urgency=urgency_enum.value,
                first_response_minutes=resp_min,
                resolution_minutes=res_min,
                warning_threshold_percent=warn_pct,
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            try:
                with db.begin_nested():
                    db.add(policy)
                    db.flush()
                by_urgency[urgency_enum.value] = policy
                created_any = True
            except IntegrityError:
                refetched = db.scalar(
                    select(SLAPolicy).where(SLAPolicy.urgency == urgency_enum.value)
                )
                if refetched is not None:
                    by_urgency[urgency_enum.value] = refetched

    if created_any:
        db.commit()

    return by_urgency


def list_sla_policies(db: Session) -> SLAPoliciesListResponse:
    """Return all urgency-tier SLA policies sorted Critical -> Low."""
    by_urgency = ensure_default_sla_policies(db)
    ordered = sorted(
        by_urgency.values(),
        key=lambda row: URGENCY_SORT_ORDER.get(row.urgency, 99),
    )
    return SLAPoliciesListResponse(items=[_to_policy_item(p) for p in ordered])


def update_sla_policy(
    db: Session,
    *,
    urgency: TicketUrgency,
    payload: UpdateSLAPolicyRequest,
    acting_admin: User,
) -> SLAPolicyItem:
    """Update SLA target durations for one urgency tier (applies to new tickets only)."""
    ensure_default_sla_policies(db)
    policy = db.scalar(select(SLAPolicy).where(SLAPolicy.urgency == urgency.value))
    if policy is None:
        raise SLAPolicyNotFoundError(
            f"SLA policy for urgency '{urgency.value}' was not found."
        )

    policy.first_response_minutes = payload.first_response_minutes
    policy.resolution_minutes = payload.resolution_minutes
    policy.warning_threshold_percent = payload.warning_threshold_percent
    policy.is_active = payload.is_active
    policy.updated_at = _utc_now()
    db.commit()
    db.refresh(policy)

    logger.info(
        "SLA policy updated: urgency=%s actor_id=%s first_response_min=%s resolution_min=%s warn_pct=%s",
        policy.urgency,
        acting_admin.id,
        policy.first_response_minutes,
        policy.resolution_minutes,
        policy.warning_threshold_percent,
    )
    return _to_policy_item(policy)


def apply_initial_sla_to_ticket(
    db: Session,
    ticket: Ticket,
    *,
    created_at: datetime,
) -> None:
    """Set UTC first-response and resolution deadlines on a newly created ticket."""
    by_urgency = ensure_default_sla_policies(db)
    try:
        urgency_enum = TicketUrgency(ticket.urgency.strip().lower())
    except ValueError:
        urgency_enum = TicketUrgency.MEDIUM

    policy = by_urgency.get(urgency_enum.value)
    if policy is not None and policy.is_active:
        resp_min = policy.first_response_minutes
        res_min = policy.resolution_minutes
        warn_pct = policy.warning_threshold_percent
    else:
        resp_min, res_min, warn_pct = DEFAULT_SLA_TARGETS[urgency_enum]

    utc_created = _normalize_utc(created_at) or _utc_now()
    ticket.first_response_due_at = utc_created + timedelta(minutes=resp_min)
    ticket.resolution_due_at = utc_created + timedelta(minutes=res_min)
    ticket.sla_warning_threshold_percent = warn_pct


def compute_target_sla_state(
    *,
    target_type: SLATargetType,
    started_at: datetime,
    due_at: datetime | None,
    completed_at: datetime | None,
    closed_at: datetime | None,
    ticket_status: TicketStatus,
    warning_threshold_percent: int,
    now: datetime,
) -> SLATargetStatus:
    """Compute SLA state deterministically for either First Response or Resolution."""
    if due_at is None:
        return SLATargetStatus(
            target_type=target_type,
            due_at=None,
            completed_at=completed_at,
            state=SLAState.ON_TRACK,
            minutes_remaining=None,
            warning_threshold_percent=warning_threshold_percent,
            is_active=False,
        )

    if completed_at is not None:
        state = SLAState.MET if completed_at <= due_at else SLAState.BREACHED
        return SLATargetStatus(
            target_type=target_type,
            due_at=due_at,
            completed_at=completed_at,
            state=state,
            minutes_remaining=None,
            warning_threshold_percent=warning_threshold_percent,
            is_active=False,
        )

    if ticket_status == TicketStatus.CLOSED:
        eval_ref = closed_at or now
        state = SLAState.BREACHED if eval_ref > due_at else SLAState.ON_TRACK
        return SLATargetStatus(
            target_type=target_type,
            due_at=due_at,
            completed_at=None,
            state=state,
            minutes_remaining=None,
            warning_threshold_percent=warning_threshold_percent,
            is_active=False,
        )

    remaining_seconds = (due_at - now).total_seconds()
    if remaining_seconds < 0:
        minutes_overdue = math.floor(remaining_seconds / 60)
        return SLATargetStatus(
            target_type=target_type,
            due_at=due_at,
            completed_at=None,
            state=SLAState.BREACHED,
            minutes_remaining=minutes_overdue,
            warning_threshold_percent=warning_threshold_percent,
            is_active=True,
        )

    minutes_remaining = max(0, math.ceil(remaining_seconds / 60))
    total_seconds = max(1.0, (due_at - started_at).total_seconds())
    percent_remaining = (remaining_seconds / total_seconds) * 100.0
    state = (
        SLAState.AT_RISK
        if percent_remaining <= float(warning_threshold_percent)
        else SLAState.ON_TRACK
    )
    return SLATargetStatus(
        target_type=target_type,
        due_at=due_at,
        completed_at=None,
        state=state,
        minutes_remaining=minutes_remaining,
        warning_threshold_percent=warning_threshold_percent,
        is_active=True,
    )


def evaluate_ticket_sla_snapshot(
    ticket: Ticket,
    *,
    now: datetime | None = None,
) -> tuple[SLATargetStatus, SLATargetStatus]:
    """Return live (first_response, resolution) SLA states for a Ticket ORM row."""
    effective_now = _normalize_utc(now) or _utc_now()
    started_at = _normalize_utc(ticket.created_at) or effective_now
    status_enum = TicketStatus(ticket.status)
    warn_pct = ticket.sla_warning_threshold_percent or 20
    closed_at = (
        _normalize_utc(ticket.updated_at)
        if status_enum == TicketStatus.CLOSED
        else None
    )

    first_response_status = compute_target_sla_state(
        target_type=SLATargetType.FIRST_RESPONSE,
        started_at=started_at,
        due_at=_normalize_utc(ticket.first_response_due_at),
        completed_at=_normalize_utc(ticket.first_responded_at),
        closed_at=closed_at,
        ticket_status=status_enum,
        warning_threshold_percent=warn_pct,
        now=effective_now,
    )

    resolution_completed = (
        _normalize_utc(ticket.resolved_at)
        if status_enum in {TicketStatus.RESOLVED, TicketStatus.CLOSED}
        else None
    )
    resolution_status = compute_target_sla_state(
        target_type=SLATargetType.RESOLUTION,
        started_at=started_at,
        due_at=_normalize_utc(ticket.resolution_due_at),
        completed_at=resolution_completed,
        closed_at=closed_at,
        ticket_status=status_enum,
        warning_threshold_percent=warn_pct,
        now=effective_now,
    )
    return first_response_status, resolution_status


def can_view_ticket_sla(ticket: Ticket, user: User) -> bool:
    if user.role == UserRole.ADMIN.value:
        return True
    if ticket.assigned_to_id is not None:
        return ticket.assigned_to_id == user.id
    return ticket.user_id == user.id


def can_record_ticket_first_response(ticket: Ticket, user: User) -> bool:
    if user.role == UserRole.ADMIN.value:
        return True
    return ticket.assigned_to_id is not None and ticket.assigned_to_id == user.id


def record_first_response(
    db: Session,
    *,
    ticket_id: str,
    acting_user: User,
    now: datetime | None = None,
) -> RecordFirstResponseResult:
    """Explicitly and idempotently record that an Agent/Admin handled first response."""
    ticket_stmt = select(Ticket).where(Ticket.id == ticket_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        ticket_stmt = ticket_stmt.with_for_update()

    ticket = db.scalar(ticket_stmt)
    if ticket is None:
        raise SLATicketNotFoundError(f"Ticket '{ticket_id}' was not found.")

    if not can_record_ticket_first_response(ticket, acting_user):
        raise SLATicketAccessDeniedError(
            "Only an administrator or the assigned agent can record first response."
        )

    effective_now = _normalize_utc(now) or _utc_now()

    if ticket.first_responded_at is not None:
        existing_time = _normalize_utc(ticket.first_responded_at) or effective_now
        first_resp_status, _ = evaluate_ticket_sla_snapshot(ticket, now=existing_time)
        return RecordFirstResponseResult(
            message="First response was already recorded for this ticket.",
            recorded=False,
            ticket_id=ticket.id,
            first_responded_at=existing_time,
            first_response_sla_state=first_resp_status.state,
            event=None,
        )

    due_at = _normalize_utc(ticket.first_response_due_at)
    if due_at is None:
        apply_initial_sla_to_ticket(
            db,
            ticket,
            created_at=_normalize_utc(ticket.created_at) or effective_now,
        )
        due_at = _normalize_utc(ticket.first_response_due_at)

    met = due_at is None or effective_now <= due_at
    outcome_state = SLAState.MET if met else SLAState.BREACHED
    event_type = "FIRST_RESPONSE_MET" if met else "FIRST_RESPONSE_BREACHED"
    dedupe_key = f"{ticket.id}:FIRST_RESPONSE:BREACHED" if not met else None

    # Avoid duplicate initial breach event if the scheduled checker already recorded it
    if dedupe_key is not None:
        existing_breach_event = db.scalar(
            select(TicketSLAEvent).where(TicketSLAEvent.dedupe_key == dedupe_key)
        )
        if existing_breach_event is not None:
            dedupe_key = None

    started_at = _normalize_utc(ticket.created_at) or effective_now
    prev_snapshot, _ = evaluate_ticket_sla_snapshot(ticket, now=effective_now)
    sla_event = TicketSLAEvent(
        ticket_id=ticket.id,
        event_type=event_type,
        target_type=SLATargetType.FIRST_RESPONSE.value,
        old_state=prev_snapshot.state.value,
        new_state=outcome_state.value,
        dedupe_key=dedupe_key,
        occurred_at=effective_now,
        details=f"First response recorded by {acting_user.name} ({acting_user.email}) at {effective_now.isoformat()} (started {started_at.isoformat()}).",
    )

    try:
        ticket.first_responded_at = effective_now
        ticket.first_responded_by_id = acting_user.id
        ticket.updated_at = effective_now
        db.add(sla_event)
        db.flush()
        db.commit()
        db.refresh(ticket)
    except Exception:
        db.rollback()
        raise

    logger.info(
        "First response recorded: ticket_id=%s actor_id=%s outcome=%s",
        ticket.id,
        acting_user.id,
        outcome_state.value,
    )
    return RecordFirstResponseResult(
        message="First response recorded.",
        recorded=True,
        ticket_id=ticket.id,
        first_responded_at=effective_now,
        first_response_sla_state=outcome_state,
        event=_to_event_item(sla_event),
    )


def handle_ticket_status_sla_transition(
    db: Session,
    *,
    ticket: Ticket,
    old_status: TicketStatus,
    new_status: TicketStatus,
    acting_user: User,
    occurred_at: datetime,
) -> None:
    """Update resolution timestamp & record SLA event inside the caller's status transaction."""
    effective_now = _normalize_utc(occurred_at) or _utc_now()
    due_at = _normalize_utc(ticket.resolution_due_at)

    if new_status == TicketStatus.RESOLVED:
        ticket.resolved_at = effective_now
        met = due_at is None or effective_now <= due_at
        outcome_state = SLAState.MET if met else SLAState.BREACHED
        event_type = "RESOLUTION_MET" if met else "RESOLUTION_BREACHED"
        dedupe_key = f"{ticket.id}:RESOLUTION:BREACHED" if not met else None
        if dedupe_key is not None:
            existing_event = db.scalar(
                select(TicketSLAEvent).where(TicketSLAEvent.dedupe_key == dedupe_key)
            )
            if existing_event is not None:
                dedupe_key = None

        db.add(
            TicketSLAEvent(
                ticket_id=ticket.id,
                event_type=event_type,
                target_type=SLATargetType.RESOLUTION.value,
                old_state=SLAState.ON_TRACK.value if met else SLAState.BREACHED.value,
                new_state=outcome_state.value,
                dedupe_key=dedupe_key,
                occurred_at=effective_now,
                details=f"Ticket resolved by {acting_user.name} ({acting_user.email}).",
            )
        )
        return

    if old_status == TicketStatus.RESOLVED and new_status in {
        TicketStatus.IN_PROGRESS,
        TicketStatus.OPEN,
    }:
        ticket.resolved_at = None
        next_state = (
            SLAState.BREACHED
            if (due_at is not None and effective_now > due_at)
            else SLAState.ON_TRACK
        )
        db.add(
            TicketSLAEvent(
                ticket_id=ticket.id,
                event_type="RESOLUTION_REOPENED",
                target_type=SLATargetType.RESOLUTION.value,
                old_state=SLAState.MET.value
                if (due_at is None or effective_now <= due_at)
                else SLAState.BREACHED.value,
                new_state=next_state.value,
                dedupe_key=None,
                occurred_at=effective_now,
                details=(
                    f"Ticket reopened from Resolved to {new_status.value} by {acting_user.name}; "
                    "original resolution deadline retained."
                ),
            )
        )


def get_ticket_sla_overview(
    db: Session,
    *,
    ticket_id: str,
    current_user: User,
    now: datetime | None = None,
) -> TicketSLAOverviewResponse:
    """Return full SLA status details and audit event timeline for an authorized user."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise SLATicketNotFoundError(f"Ticket '{ticket_id}' was not found.")

    if not can_view_ticket_sla(ticket, current_user):
        raise SLATicketAccessDeniedError(
            "You do not have permission to view SLA details for this ticket."
        )

    first_resp_status, resolution_status = evaluate_ticket_sla_snapshot(ticket, now=now)
    events = db.scalars(
        select(TicketSLAEvent)
        .where(TicketSLAEvent.ticket_id == ticket_id)
        .order_by(TicketSLAEvent.occurred_at.asc(), TicketSLAEvent.id.asc())
    ).all()

    return TicketSLAOverviewResponse(
        ticket_id=ticket.id,
        urgency=TicketUrgency(ticket.urgency),
        ticket_status=TicketStatus(ticket.status),
        can_record_first_response=can_record_ticket_first_response(
            ticket, current_user
        ),
        first_response=first_resp_status,
        resolution=resolution_status,
        events=[_to_event_item(ev) for ev in events],
    )


def get_admin_sla_summary(
    db: Session,
    *,
    now: datetime | None = None,
) -> AdminSLASummaryResponse:
    """Compute real database-backed SLA compliance metrics across stored tickets."""
    effective_now = _normalize_utc(now) or _utc_now()
    tickets = db.scalars(select(Ticket)).all()

    at_risk_tickets = 0
    first_response_breaches = 0
    resolution_breaches = 0
    meeting_both_slas = 0
    active_evaluated_tickets = 0

    for ticket in tickets:
        first_resp, resolution = evaluate_ticket_sla_snapshot(
            ticket, now=effective_now
        )
        if ticket.status != TicketStatus.CLOSED.value:
            active_evaluated_tickets += 1

        if first_resp.state == SLAState.BREACHED:
            first_response_breaches += 1
        if resolution.state == SLAState.BREACHED:
            resolution_breaches += 1

        if ticket.status != TicketStatus.CLOSED.value and (
            first_resp.state == SLAState.AT_RISK
            or resolution.state == SLAState.AT_RISK
        ):
            at_risk_tickets += 1

        if first_resp.state in {SLAState.ON_TRACK, SLAState.MET} and resolution.state in {
            SLAState.ON_TRACK,
            SLAState.MET,
        }:
            meeting_both_slas += 1

    return AdminSLASummaryResponse(
        at_risk_tickets=at_risk_tickets,
        first_response_breaches=first_response_breaches,
        resolution_breaches=resolution_breaches,
        meeting_both_slas=meeting_both_slas,
        active_evaluated_tickets=active_evaluated_tickets,
    )
