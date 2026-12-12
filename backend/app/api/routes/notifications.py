from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.permissions import require_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.notification import (
    MarkAllReadResponse,
    NotificationActionResponse,
    NotificationListResponse,
)
from app.services.notification_service import (
    NotificationAccessDeniedError,
    NotificationNotFoundError,
    list_user_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=NotificationListResponse)
def get_my_notifications(
    unread_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    """List in-app notifications addressed to the authenticated user."""
    try:
        return list_user_notifications(
            db=db,
            user_id=current_user.id,
            unread_only=unread_only,
            page=page,
            page_size=page_size,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.patch("/read-all", response_model=MarkAllReadResponse)
def mark_all_my_notifications_read(
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> MarkAllReadResponse:
    """Mark all unread notifications for the authenticated user as read."""
    try:
        return mark_all_notifications_read(db=db, user_id=current_user.id)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.patch("/{notification_id}/read", response_model=NotificationActionResponse)
def mark_one_notification_read(
    notification_id: str,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> NotificationActionResponse:
    """Mark a single notification as read (enforces strict recipient ownership)."""
    try:
        return mark_notification_read(
            db=db,
            notification_id=notification_id,
            user_id=current_user.id,
        )
    except NotificationNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except NotificationAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc
