from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import logging
import secrets
import uuid

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.customer_ticket_feedback import CustomerTicketFeedback
from app.models.ticket import Ticket
from app.models.ticket_audit_event import TicketAuditEvent
from app.models.ticket_feedback_token import TicketFeedbackToken
from app.models.user import User
from app.schemas.auth import UserRole
from app.schemas.feedback import (
    CustomerFeedbackRecord,
    CustomerFeedbackTokenInfo,
    FeedbackLinkStatus,
    GenerateFeedbackLinkResponse,
    PublicFeedbackFormStateResponse,
    RATING_LABELS,
    RevokeFeedbackLinkResponse,
    SubmitPublicFeedbackRequest,
    SubmitPublicFeedbackResponse,
    TicketFeedbackOverviewResponse,
)
from app.schemas.triage import TicketStatus
from app.services.ticket_history_service import (
    TicketAccessDeniedError,
    _ensure_utc,
    _ensure_utc_optional,
)
from app.services.ticket_lifecycle_service import (
    LifecycleTicketNotFoundError,
    can_user_update_ticket_status,
    can_user_view_ticket,
)

logger = logging.getLogger("app.security")

ELIGIBLE_FEEDBACK_STATUSES = {
    TicketStatus.RESOLVED.value,
    TicketStatus.CLOSED.value,
}

GENERIC_PUBLIC_INVALID_MESSAGE = (
    "This feedback link is invalid, expired, revoked, or has already been used."
)


class FeedbackStateError(Exception):
    """Raised when feedback link generation/revocation violates ticket or state rules."""


class FeedbackPermissionError(Exception):
    """Raised when user lacks permission to manage feedback links for a ticket."""


class PublicFeedbackTokenError(Exception):
    """Raised with a generic message on any invalid/expired/used/revoked public token."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def generate_raw_feedback_token() -> str:
    """Generate a high-entropy URL-safe cryptographic feedback token."""
    return secrets.token_urlsafe(32)


def hash_feedback_token(raw_token: str, settings: Settings) -> str:
    """Compute keyed HMAC-SHA256 hex digest of a raw feedback token."""
    secret = settings.get_otp_hash_secret().encode("utf-8")
    payload = f"feedback:{raw_token.strip()}".encode("utf-8")
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def _to_token_info(
    token: TicketFeedbackToken,
    *,
    now: datetime,
) -> CustomerFeedbackTokenInfo:
    if token.used_at is not None:
        status = FeedbackLinkStatus.SUBMITTED
    elif token.revoked_at is not None:
        status = FeedbackLinkStatus.REVOKED
    elif _ensure_utc(token.expires_at) <= now:
        status = FeedbackLinkStatus.EXPIRED
    else:
        status = FeedbackLinkStatus.ACTIVE

    return CustomerFeedbackTokenInfo(
        id=token.id,
        status=status,
        created_at=_ensure_utc(token.created_at),
        expires_at=_ensure_utc(token.expires_at),
        used_at=_ensure_utc_optional(token.used_at),
        revoked_at=_ensure_utc_optional(token.revoked_at),
    )


def _record_audit(
    db: Session,
    *,
    ticket_id: str,
    actor_user_id: str | None,
    event_type: str,
    details: str,
    created_at: datetime,
) -> None:
    db.add(
        TicketAuditEvent(
            id=str(uuid.uuid4()),
            ticket_id=ticket_id,
            actor_user_id=actor_user_id,
            event_type=event_type,
            details=details[:500],
            created_at=created_at,
        )
    )


def _can_manage_feedback_link(ticket: Ticket, user: User) -> bool:
    """Admins can manage links on any ticket; Agents only on tickets assigned to them."""
    return can_user_update_ticket_status(ticket, user)


def invalidate_active_feedback_tokens_on_reopen(
    db: Session,
    *,
    ticket_id: str,
    acting_user_id: str,
    occurred_at: datetime,
) -> int:
    """Invalidate any active unused feedback tokens when a resolved/closed ticket reopens."""
    active_tokens = db.scalars(
        select(TicketFeedbackToken).where(
            TicketFeedbackToken.ticket_id == ticket_id,
            TicketFeedbackToken.used_at.is_(None),
            TicketFeedbackToken.revoked_at.is_(None),
        )
    ).all()
    if not active_tokens:
        return 0

    for tok in active_tokens:
        tok.revoked_at = occurred_at

    _record_audit(
        db,
        ticket_id=ticket_id,
        actor_user_id=acting_user_id,
        event_type="FEEDBACK_LINK_REVOKED",
        details="Active unused customer feedback link invalidated automatically because the ticket was reopened.",
        created_at=occurred_at,
    )
    return len(active_tokens)


def generate_feedback_link(
    db: Session,
    *,
    ticket_id: str,
    acting_user: User,
    settings: Settings,
) -> GenerateFeedbackLinkResponse:
    """Generate or regenerate a secure one-time customer feedback link for a resolved/closed ticket."""
    stmt = select(Ticket).where(Ticket.id == ticket_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    ticket = db.scalar(stmt)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{ticket_id}' was not found.")

    if not _can_manage_feedback_link(ticket, acting_user):
        raise FeedbackPermissionError(
            "Only an Administrator or the assigned Agent can generate a feedback link for this ticket."
        )

    if ticket.status not in ELIGIBLE_FEEDBACK_STATUSES:
        raise FeedbackStateError(
            "Customer feedback links can only be generated once a ticket is Resolved or Closed."
        )

    existing_feedback = db.scalar(
        select(CustomerTicketFeedback).where(CustomerTicketFeedback.ticket_id == ticket.id)
    )
    if existing_feedback is not None:
        raise FeedbackStateError(
            "Customer feedback has already been submitted for this ticket."
        )

    now = _utc_now()
    revoked_count = 0
    prior_active = db.scalars(
        select(TicketFeedbackToken).where(
            TicketFeedbackToken.ticket_id == ticket.id,
            TicketFeedbackToken.used_at.is_(None),
            TicketFeedbackToken.revoked_at.is_(None),
        )
    ).all()
    for prior in prior_active:
        prior.revoked_at = now
        revoked_count += 1

    db.flush()

    raw_token = generate_raw_feedback_token()
    token_hash = hash_feedback_token(raw_token, settings)
    expires_at = now + timedelta(days=settings.feedback_token_expiry_days)

    new_token = TicketFeedbackToken(
        id=str(uuid.uuid4()),
        ticket_id=ticket.id,
        token_hash=token_hash,
        expires_at=expires_at,
        created_by_user_id=acting_user.id,
        created_at=now,
    )
    db.add(new_token)

    event_name = (
        "FEEDBACK_LINK_REGENERATED" if revoked_count > 0 else "FEEDBACK_LINK_GENERATED"
    )
    _record_audit(
        db,
        ticket_id=ticket.id,
        actor_user_id=acting_user.id,
        event_type=event_name,
        details=(
            "Regenerated customer feedback link (prior active link revoked)."
            if revoked_count > 0
            else "Generated customer feedback link."
        ),
        created_at=now,
    )
    db.commit()
    db.refresh(new_token)

    base_url = settings.frontend_url.rstrip("/")
    feedback_url = f"{base_url}/feedback/{raw_token}"

    logger.info(
        "Customer feedback link issued: ticket_id=%s actor_id=%s regenerated=%s token_id=%s",
        ticket.id,
        acting_user.id,
        revoked_count > 0,
        new_token.id,
    )

    return GenerateFeedbackLinkResponse(
        message=(
            "Regenerated feedback link. Any previous unused link is now invalid."
            if revoked_count > 0
            else "Customer feedback link generated. Copy and share it once; the raw link is not stored."
        ),
        ticket_id=ticket.id,
        feedback_url=feedback_url,
        token_info=_to_token_info(new_token, now=now),
    )


def revoke_feedback_link(
    db: Session,
    *,
    ticket_id: str,
    acting_user: User,
) -> RevokeFeedbackLinkResponse:
    """Revoke any active unused customer feedback link for an authorized ticket."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{ticket_id}' was not found.")

    if not _can_manage_feedback_link(ticket, acting_user):
        raise FeedbackPermissionError(
            "Only an Administrator or the assigned Agent can revoke a feedback link for this ticket."
        )

    now = _utc_now()
    active_tokens = db.scalars(
        select(TicketFeedbackToken).where(
            TicketFeedbackToken.ticket_id == ticket.id,
            TicketFeedbackToken.used_at.is_(None),
            TicketFeedbackToken.revoked_at.is_(None),
        )
    ).all()
    if not active_tokens:
        raise FeedbackStateError("There is no active feedback link to revoke.")

    for tok in active_tokens:
        tok.revoked_at = now

    _record_audit(
        db,
        ticket_id=ticket.id,
        actor_user_id=acting_user.id,
        event_type="FEEDBACK_LINK_REVOKED",
        details="Active customer feedback link revoked manually.",
        created_at=now,
    )
    db.commit()

    return RevokeFeedbackLinkResponse(
        message="Active feedback link revoked.",
        ticket_id=ticket.id,
        link_status=FeedbackLinkStatus.REVOKED,
    )


def get_ticket_feedback_overview(
    db: Session,
    *,
    ticket_id: str,
    current_user: User,
) -> TicketFeedbackOverviewResponse:
    """Return authorized customer feedback & token status without exposing any raw token."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{ticket_id}' was not found.")

    if not can_user_view_ticket(ticket, current_user):
        raise TicketAccessDeniedError("You do not have permission to access this ticket.")

    now = _utc_now()
    latest_token = db.scalar(
        select(TicketFeedbackToken)
        .where(TicketFeedbackToken.ticket_id == ticket.id)
        .order_by(TicketFeedbackToken.created_at.desc())
        .limit(1)
    )
    feedback = db.scalar(
        select(CustomerTicketFeedback).where(
            CustomerTicketFeedback.ticket_id == ticket.id
        )
    )

    token_info = _to_token_info(latest_token, now=now) if latest_token else None
    if feedback is not None:
        link_status = FeedbackLinkStatus.SUBMITTED
    elif token_info is not None:
        link_status = token_info.status
    else:
        link_status = FeedbackLinkStatus.NOT_GENERATED

    return TicketFeedbackOverviewResponse(
        ticket_id=ticket.id,
        ticket_status=ticket.status,
        can_manage_link=_can_manage_feedback_link(ticket, current_user)
        or current_user.role == UserRole.ADMIN.value,
        eligible_for_feedback=ticket.status in ELIGIBLE_FEEDBACK_STATUSES
        and feedback is None,
        link_status=link_status,
        token_info=token_info,
        feedback=(
            CustomerFeedbackRecord(
                id=feedback.id,
                ticket_id=feedback.ticket_id,
                rating=feedback.rating,
                comment=feedback.comment,
                submitted_at=_ensure_utc(feedback.submitted_at),
            )
            if feedback is not None
            else None
        ),
    )


def _load_valid_public_token(
    db: Session,
    *,
    raw_token: str,
    settings: Settings,
    for_update: bool = False,
) -> tuple[TicketFeedbackToken, Ticket, datetime]:
    cleaned = raw_token.strip()
    if not cleaned or len(cleaned) < 16 or len(cleaned) > 128:
        raise PublicFeedbackTokenError(GENERIC_PUBLIC_INVALID_MESSAGE)

    token_hash = hash_feedback_token(cleaned, settings)
    stmt = select(TicketFeedbackToken).where(
        TicketFeedbackToken.token_hash == token_hash
    )
    if for_update and db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    token = db.scalar(stmt)
    if token is None:
        raise PublicFeedbackTokenError(GENERIC_PUBLIC_INVALID_MESSAGE)

    now = _utc_now()
    if token.used_at is not None or token.revoked_at is not None:
        raise PublicFeedbackTokenError(GENERIC_PUBLIC_INVALID_MESSAGE)
    if _ensure_utc(token.expires_at) <= now:
        raise PublicFeedbackTokenError(GENERIC_PUBLIC_INVALID_MESSAGE)

    ticket = db.get(Ticket, token.ticket_id)
    if ticket is None or ticket.status not in ELIGIBLE_FEEDBACK_STATUSES:
        raise PublicFeedbackTokenError(GENERIC_PUBLIC_INVALID_MESSAGE)

    existing_feedback = db.scalar(
        select(CustomerTicketFeedback).where(
            CustomerTicketFeedback.ticket_id == ticket.id
        )
    )
    if existing_feedback is not None:
        raise PublicFeedbackTokenError(GENERIC_PUBLIC_INVALID_MESSAGE)

    return token, ticket, now


def validate_public_feedback_token(
    db: Session,
    *,
    raw_token: str,
    settings: Settings,
) -> PublicFeedbackFormStateResponse:
    """Validate public feedback token without exposing any ticket or customer metadata."""
    try:
        _load_valid_public_token(db, raw_token=raw_token, settings=settings)
    except PublicFeedbackTokenError:
        return PublicFeedbackFormStateResponse(
            valid=False,
            status_message=GENERIC_PUBLIC_INVALID_MESSAGE,
            max_comment_length=settings.feedback_comment_max_length,
            rating_labels=RATING_LABELS,
        )

    return PublicFeedbackFormStateResponse(
        valid=True,
        status_message="Ready for feedback submission.",
        max_comment_length=settings.feedback_comment_max_length,
        rating_labels=RATING_LABELS,
    )


def submit_public_feedback(
    db: Session,
    *,
    raw_token: str,
    payload: SubmitPublicFeedbackRequest,
    settings: Settings,
) -> SubmitPublicFeedbackResponse:
    """Atomically consume a valid feedback token and persist the customer satisfaction rating."""
    if payload.comment and len(payload.comment) > settings.feedback_comment_max_length:
        raise FeedbackStateError(
            f"Comment exceeds the maximum length of {settings.feedback_comment_max_length} characters."
        )

    token, ticket, now = _load_valid_public_token(
        db,
        raw_token=raw_token,
        settings=settings,
        for_update=True,
    )

    try:
        # Atomic conditional update ensures concurrent duplicate submits cannot both claim used_at IS NULL
        claim = db.execute(
            update(TicketFeedbackToken)
            .where(
                TicketFeedbackToken.id == token.id,
                TicketFeedbackToken.used_at.is_(None),
                TicketFeedbackToken.revoked_at.is_(None),
            )
            .values(used_at=now)
        )
        if getattr(claim, "rowcount", 0) != 1:
            db.rollback()
            raise PublicFeedbackTokenError(GENERIC_PUBLIC_INVALID_MESSAGE)

        feedback = CustomerTicketFeedback(
            id=str(uuid.uuid4()),
            ticket_id=ticket.id,
            token_id=token.id,
            rating=payload.rating,
            comment=payload.comment,
            submitted_at=now,
        )
        db.add(feedback)

        # Record non-sensitive audit event without copying comment text into audit log
        _record_audit(
            db,
            ticket_id=ticket.id,
            actor_user_id=None,
            event_type="FEEDBACK_SUBMITTED",
            details=f"Customer feedback submitted (rating={payload.rating}/5).",
            created_at=now,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise PublicFeedbackTokenError(GENERIC_PUBLIC_INVALID_MESSAGE) from exc

    return SubmitPublicFeedbackResponse(
        message="Thank you for your feedback. Your response has been recorded.",
        submitted_at=_ensure_utc(now),
    )
