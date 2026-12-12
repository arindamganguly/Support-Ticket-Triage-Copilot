from dataclasses import dataclass
from datetime import datetime, timezone
import logging

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.models.ticket_sla_event import TicketSLAEvent
from app.models.user import User
from app.schemas.auth import UserRole
from app.schemas.sla import SLAState, SLATargetType
from app.schemas.triage import TicketStatus
from app.services.notification_service import create_notification_idempotent
from app.services.sla_service import evaluate_ticket_sla_snapshot

logger = logging.getLogger("app.security")


@dataclass(frozen=True)
class EscalationRunSummary:
    """Summary metrics returned by a single backend SLA checker run."""

    evaluated_tickets: int
    events_created: int
    notifications_created: int
    failed_tickets: int


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _insert_sla_event_idempotent(
    db: Session,
    *,
    ticket_id: str,
    event_type: str,
    target_type: SLATargetType,
    old_state: str | None,
    new_state: SLAState,
    dedupe_key: str,
    occurred_at: datetime,
    details: str,
) -> bool:
    existing = db.scalar(
        select(TicketSLAEvent).where(TicketSLAEvent.dedupe_key == dedupe_key)
    )
    if existing is not None:
        return False

    record = TicketSLAEvent(
        ticket_id=ticket_id,
        event_type=event_type,
        target_type=target_type.value,
        old_state=old_state,
        new_state=new_state.value,
        dedupe_key=dedupe_key,
        occurred_at=occurred_at,
        details=details,
    )
    try:
        with db.begin_nested():
            db.add(record)
            db.flush()
        return True
    except IntegrityError:
        return False


def _recipient_ids_for_ticket(
    db: Session,
    *,
    ticket: Ticket,
    admin_ids: list[str],
) -> list[str]:
    recipients = list(admin_ids)
    if ticket.assigned_to_id:
        assigned_user = db.get(User, ticket.assigned_to_id)
        if (
            assigned_user is not None
            and assigned_user.role == UserRole.AGENT.value
            and assigned_user.is_active
            and assigned_user.is_verified
            and assigned_user.id not in recipients
        ):
            recipients.append(assigned_user.id)
    return recipients


def _process_single_ticket(
    db: Session,
    *,
    ticket: Ticket,
    admin_ids: list[str],
    now: datetime,
) -> tuple[int, int]:
    first_resp_status, resolution_status = evaluate_ticket_sla_snapshot(
        ticket, now=now
    )
    events_created = 0
    notifications_created = 0
    recipients = _recipient_ids_for_ticket(db, ticket=ticket, admin_ids=admin_ids)

    targets_to_check: list[tuple[SLATargetType, SLAState, datetime | None, str, str, str]] = []

    if ticket.first_responded_at is None and first_resp_status.state in {
        SLAState.BREACHED,
        SLAState.AT_RISK,
    }:
        if first_resp_status.state == SLAState.BREACHED:
            targets_to_check.append(
                (
                    SLATargetType.FIRST_RESPONSE,
                    SLAState.BREACHED,
                    first_resp_status.due_at,
                    "FIRST_RESPONSE_BREACHED",
                    f"First-response SLA breached ({ticket.urgency.upper()})",
                    f"Ticket {ticket.id[:8]} missed its first-response deadline.",
                )
            )
        else:
            targets_to_check.append(
                (
                    SLATargetType.FIRST_RESPONSE,
                    SLAState.AT_RISK,
                    first_resp_status.due_at,
                    "SLA_AT_RISK",
                    f"First-response SLA at risk ({ticket.urgency.upper()})",
                    f"Ticket {ticket.id[:8]} first-response deadline is approaching ({first_resp_status.minutes_remaining}m remaining).",
                )
            )

    if ticket.status != TicketStatus.RESOLVED.value and resolution_status.state in {
        SLAState.BREACHED,
        SLAState.AT_RISK,
    }:
        if resolution_status.state == SLAState.BREACHED:
            targets_to_check.append(
                (
                    SLATargetType.RESOLUTION,
                    SLAState.BREACHED,
                    resolution_status.due_at,
                    "RESOLUTION_BREACHED",
                    f"Resolution SLA breached ({ticket.urgency.upper()})",
                    f"Ticket {ticket.id[:8]} missed its resolution deadline.",
                )
            )
        else:
            targets_to_check.append(
                (
                    SLATargetType.RESOLUTION,
                    SLAState.AT_RISK,
                    resolution_status.due_at,
                    "SLA_AT_RISK",
                    f"Resolution SLA at risk ({ticket.urgency.upper()})",
                    f"Ticket {ticket.id[:8]} resolution deadline is approaching ({resolution_status.minutes_remaining}m remaining).",
                )
            )

    for target_type, state_enum, due_at, notif_event_type, title, msg in targets_to_check:
        event_dedupe_key = f"{ticket.id}:{target_type.value}:{state_enum.value.upper()}"
        old_state = (
            SLAState.AT_RISK.value
            if state_enum == SLAState.BREACHED
            else SLAState.ON_TRACK.value
        )
        created_event = _insert_sla_event_idempotent(
            db,
            ticket_id=ticket.id,
            event_type=notif_event_type,
            target_type=target_type,
            old_state=old_state,
            new_state=state_enum,
            dedupe_key=event_dedupe_key,
            occurred_at=now,
            details=(
                f"{title}. Due at {due_at.isoformat() if due_at else 'unknown'}."
                + (" (Unassigned ticket: notified Admins.)" if not ticket.assigned_to_id else "")
            ),
        )
        if created_event:
            events_created += 1

        for recipient_id in recipients:
            notif_dedupe = (
                f"{recipient_id}:{ticket.id}:{target_type.value}:{notif_event_type}"
            )
            created_notif = create_notification_idempotent(
                db,
                recipient_user_id=recipient_id,
                ticket_id=ticket.id,
                event_type=notif_event_type,
                dedupe_key=notif_dedupe,
                title=title,
                message=msg,
                created_at=now,
            )
            if created_notif is not None:
                notifications_created += 1

    return events_created, notifications_created


def evaluate_and_escalate_tickets(
    db: Session,
    *,
    now: datetime | None = None,
) -> EscalationRunSummary:
    """Evaluate active tickets for SLA warning/breach states and notify idempotently."""
    effective_now = now.astimezone(timezone.utc) if now and now.tzinfo else (now.replace(tzinfo=timezone.utc) if now else _utc_now())

    eligible_tickets = db.scalars(
        select(Ticket).where(
            Ticket.status != TicketStatus.CLOSED.value,
            or_(
                Ticket.first_responded_at.is_(None),
                Ticket.status != TicketStatus.RESOLVED.value,
            ),
        )
    ).all()

    admin_ids = list(
        db.scalars(
            select(User.id).where(
                User.role == UserRole.ADMIN.value,
                User.is_active.is_(True),
                User.is_verified.is_(True),
            )
        ).all()
    )

    total_events = 0
    total_notifications = 0
    failed = 0

    for ticket in eligible_tickets:
        try:
            with db.begin_nested():
                ev_count, notif_count = _process_single_ticket(
                    db,
                    ticket=ticket,
                    admin_ids=admin_ids,
                    now=effective_now,
                )
            total_events += ev_count
            total_notifications += notif_count
        except Exception as exc:
            failed += 1
            logger.exception(
                "SLA escalation check failed for ticket_id=%s: %s",
                ticket.id,
                type(exc).__name__,
            )

    db.commit()
    return EscalationRunSummary(
        evaluated_tickets=len(eligible_tickets),
        events_created=total_events,
        notifications_created=total_notifications,
        failed_tickets=failed,
    )
