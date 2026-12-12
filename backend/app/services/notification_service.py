from datetime import datetime, timezone
import math

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.notification import Notification
from app.schemas.notification import (
    MarkAllReadResponse,
    NotificationActionResponse,
    NotificationItem,
    NotificationListResponse,
)


class NotificationNotFoundError(Exception):
    """Raised when a notification ID does not exist."""


class NotificationAccessDeniedError(Exception):
    """Raised when a user tries to access or mutate another user's notification."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_notification_item(row: Notification) -> NotificationItem:
    return NotificationItem(
        id=row.id,
        recipient_user_id=row.recipient_user_id,
        ticket_id=row.ticket_id,
        event_type=row.event_type,
        title=row.title,
        message=row.message,
        is_read=row.is_read,
        created_at=_normalize_utc(row.created_at) or _utc_now(),
        read_at=_normalize_utc(row.read_at),
    )


def create_notification_idempotent(
    db: Session,
    *,
    recipient_user_id: str,
    ticket_id: str,
    event_type: str,
    dedupe_key: str,
    title: str,
    message: str,
    created_at: datetime | None = None,
) -> Notification | None:
    """Insert an in-app notification at most once per unique dedupe_key."""
    existing = db.scalar(
        select(Notification).where(Notification.dedupe_key == dedupe_key)
    )
    if existing is not None:
        return None

    record = Notification(
        recipient_user_id=recipient_user_id,
        ticket_id=ticket_id,
        event_type=event_type,
        dedupe_key=dedupe_key,
        title=title,
        message=message,
        is_read=False,
        created_at=_normalize_utc(created_at) or _utc_now(),
    )
    try:
        with db.begin_nested():
            db.add(record)
            db.flush()
        return record
    except IntegrityError:
        return None


def list_user_notifications(
    db: Session,
    *,
    user_id: str,
    unread_only: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> NotificationListResponse:
    """Return paginated notifications strictly addressed to user_id."""
    unread_count = (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.recipient_user_id == user_id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )

    conditions = [Notification.recipient_user_id == user_id]
    if unread_only:
        conditions.append(Notification.is_read.is_(False))

    total = (
        db.scalar(select(func.count()).select_from(Notification).where(*conditions))
        or 0
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    rows = db.scalars(
        select(Notification)
        .where(*conditions)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset(offset)
        .limit(page_size)
    ).all()

    return NotificationListResponse(
        items=[_to_notification_item(row) for row in rows],
        unread_count=int(unread_count),
        total=int(total),
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def mark_notification_read(
    db: Session,
    *,
    notification_id: str,
    user_id: str,
) -> NotificationActionResponse:
    """Mark one notification as read after enforcing recipient ownership."""
    row = db.get(Notification, notification_id)
    if row is None:
        raise NotificationNotFoundError(
            f"Notification '{notification_id}' was not found."
        )

    if row.recipient_user_id != user_id:
        raise NotificationAccessDeniedError(
            "You do not have permission to update this notification."
        )

    if not row.is_read:
        row.is_read = True
        row.read_at = _utc_now()
        db.commit()
        db.refresh(row)

    return NotificationActionResponse(
        message="Notification marked as read.",
        notification=_to_notification_item(row),
    )


def mark_all_notifications_read(
    db: Session,
    *,
    user_id: str,
) -> MarkAllReadResponse:
    """Mark all unread notifications addressed to user_id as read."""
    unread_rows = db.scalars(
        select(Notification).where(
            Notification.recipient_user_id == user_id,
            Notification.is_read.is_(False),
        )
    ).all()

    now = _utc_now()
    for row in unread_rows:
        row.is_read = True
        row.read_at = now
    if unread_rows:
        db.commit()

    return MarkAllReadResponse(
        message=f"Marked {len(unread_rows)} notification(s) as read.",
        updated_count=len(unread_rows),
    )
