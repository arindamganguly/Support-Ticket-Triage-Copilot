from datetime import datetime

from pydantic import BaseModel


class NotificationItem(BaseModel):
    """In-app SLA escalation notification addressed to an authenticated recipient."""

    id: str
    recipient_user_id: str
    ticket_id: str
    event_type: str
    title: str
    message: str
    is_read: bool
    created_at: datetime
    read_at: datetime | None = None


class NotificationListResponse(BaseModel):
    """Paginated notifications list for the signed-in user."""

    items: list[NotificationItem]
    unread_count: int
    total: int
    page: int
    page_size: int
    total_pages: int


class NotificationActionResponse(BaseModel):
    """Response returned after marking a notification as read."""

    message: str
    notification: NotificationItem


class MarkAllReadResponse(BaseModel):
    """Response returned after marking all user notifications as read."""

    message: str
    updated_count: int
